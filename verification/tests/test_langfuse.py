"""Retirement boundaries and offline witnesses for historical recovery helpers."""
from pathlib import Path
import os
import importlib.util
import json
import subprocess
import tempfile
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def load(path):
    return yaml.safe_load((ROOT / path).read_text())


class LangfuseTests(unittest.TestCase):
    def test_cluster_deployment_is_retired(self):
        self.assertFalse((ROOT / 'argocd/apps/langfuse.yaml').exists())
        self.assertEqual(load('argocd/apps.yaml')['spec']['source']['directory']['exclude'],
                         '{honcho.yaml,flannel-ipam-cleanup.yaml,langfuse.yaml}')
        for path in (ROOT / 'argocd/apps').glob('*.yaml'):
            self.assertNotIn('langfuse', path.read_text())
        # No normally discoverable deployment inputs, including ciphertext.
        self.assertEqual(list((ROOT / 'langfuse').glob('*.yaml')), [])

    def test_verifier_discovers_no_langfuse_sources_or_resources(self):
        spec = importlib.util.spec_from_file_location('retirement_verify', ROOT / 'scripts/verify.py')
        verifier = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(verifier)
        apps, _, raw, charts = verifier.read_repo(ROOT, json.loads(verifier.CONFIG.read_text()))
        self.assertNotIn('langfuse', {a['metadata']['name'] for a in apps})
        self.assertFalse(any(entry[1].get('chart') == 'langfuse' for entry in charts))
        for entry in raw:
            resource = entry['resource']
            self.assertNotEqual(resource.get('metadata', {}).get('namespace'), 'langfuse')
            self.assertFalse(resource.get('kind') == 'Namespace' and
                             resource['metadata']['name'] == 'langfuse')
        # Archive suffixes must remain outside normal Argo directory selection.
        source = {'path': 'langfuse/archive', 'directory': {}}
        self.assertEqual(verifier.selected(ROOT, source), [])

    def test_stable_secrets_and_private_single_node_stores(self):
        values = load('langfuse/archive/values.yaml.retired')
        app = values['langfuse']
        for item in (app['salt'], app['encryptionKey'], app['nextauth']['secret']):
            self.assertEqual(item['secretKeyRef']['name'], 'langfuse-app-credentials')
            self.assertNotIn('value', item)
        self.assertTrue(app['features']['signUpDisabled'])
        self.assertFalse(app['features']['telemetryEnabled'])
        self.assertFalse(app['gateway']['enabled'])
        self.assertFalse(app['ingress']['enabled'])
        self.assertTrue(app['nextauth']['url'].startswith('https://langfuse.'))
        self.assertFalse(values['clickhouse']['deploy'])
        self.assertFalse(values['clickhouse']['cluster']['enabled'])
        self.assertEqual(values['postgresql']['auth']['existingSecret'], 'langfuse-postgresql-auth')
        self.assertEqual(values['redis']['auth']['existingSecret'], 'langfuse-redis-auth')
        self.assertIn('noeviction', values['redis']['valkeyConfig'])
        self.assertTrue(values['redis']['dataStorage']['keepPvc'])
        self.assertFalse(values['s3']['mediaUpload']['enabled'])
        self.assertFalse(values['s3']['batchExport']['enabled'])
        self.assertFalse(values['s3']['deploy'])
        self.assertEqual(values['s3']['endpoint'], 'http://langfuse-s3:8333')
        self.assertEqual(values['s3']['mediaUpload']['maxContentLength'], '1000000000')
        self.assertEqual(values['redis']['deploymentStrategy'], 'Recreate')

    def test_objectstore_has_no_cluster_permissions_or_generated_credentials(self):
        docs = list(yaml.safe_load_all((ROOT / 'langfuse/archive/objectstore.yaml.retired').read_text()))
        self.assertEqual({d['kind'] for d in docs},
                         {'ConfigMap', 'PersistentVolumeClaim', 'Service', 'Deployment', 'Job'})
        deployment = next(d for d in docs if d['kind'] == 'Deployment')
        self.assertEqual(deployment['spec']['strategy']['type'], 'Recreate')
        pod = deployment['spec']['template']['spec']
        self.assertFalse(pod['automountServiceAccountToken'])
        self.assertTrue(pod['securityContext']['runAsNonRoot'])
        container = pod['containers'][0]
        self.assertIn('-s3.config=/etc/sw/s3/seaweedfs_s3_config', container['args'])
        self.assertFalse(any('sftp' in arg for arg in container['args']))
        self.assertEqual(container['securityContext']['capabilities']['drop'], ['ALL'])
        job = next(d for d in docs if d['kind'] == 'Job')
        self.assertEqual(job['metadata']['annotations']['argocd.argoproj.io/hook'], 'Sync')
        self.assertFalse(job['spec']['template']['spec']['automountServiceAccountToken'])

    def test_clickhouse_volume_and_sandbox(self):
        docs = list(yaml.safe_load_all((ROOT / 'langfuse/archive/clickhouse.yaml.retired').read_text()))
        claim = next(d for d in docs if d['kind'] == 'PersistentVolumeClaim')
        self.assertEqual(claim['metadata']['name'], 'langfuse-clickhouse-data')
        self.assertEqual(claim['spec']['storageClassName'], 'longhorn')
        self.assertEqual(claim['metadata']['annotations']['argocd.argoproj.io/sync-options'],
                         'Prune=false,Delete=false')
        sts = next(d for d in docs if d['kind'] == 'StatefulSet')
        pod = sts['spec']['template']['spec']
        self.assertFalse(pod['automountServiceAccountToken'])
        # The Xeon VM lacks x86-64-v3; the verified Pi 5 worker has ARMv8.2 + LRCPC.
        self.assertEqual(pod['nodeSelector'], {
            'kubernetes.io/arch': 'arm64',
            'kubernetes.io/hostname': 'k3s-04',
        })
        self.assertEqual(pod['containers'][0]['securityContext']['capabilities']['drop'], ['ALL'])

    def test_bucket_hook_is_idempotent_and_checks_creation(self):
        docs = list(yaml.safe_load_all((ROOT / 'langfuse/archive/objectstore.yaml.retired').read_text()))
        job = next(d for d in docs if d['kind'] == 'Job')
        script = job['spec']['template']['spec']['containers'][0]['args'][0]
        subprocess.run(['/bin/bash', '-n'], input=script, text=True, check=True)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            weed = root / 'weed'
            weed.write_text(
                '#!/bin/sh\nread -r command\n'
                'case "$command" in\n'
                '  "s3.bucket.list") if [ -f "$STATE" ]; then printf "langfuse\\n"; fi;;\n'
                '  "s3.bucket.create --name langfuse") '
                'printf "create\\n" >> "$CALLS"; '
                'if [ "$FAIL_CREATE" = 0 ]; then : > "$STATE"; fi;;\n'
                '  *) exit 1;;\nesac\n')
            wget = root / 'wget'
            wget.write_text('#!/bin/sh\nexit 0\n')
            weed.chmod(0o700)
            wget.chmod(0o700)
            environment = dict(os.environ, PATH=f'{root}:/usr/bin:/bin',
                               STATE=str(root / 'state'), CALLS=str(root / 'calls'), FAIL_CREATE='0')
            script = script.replace('/usr/bin/weed', str(weed))
            for _ in range(2):
                result = subprocess.run(['/bin/bash', '-ec', script], env=environment,
                                        capture_output=True, text=True, timeout=5)
                self.assertEqual(result.returncode, 0)
                self.assertIn('Langfuse bucket verified', result.stdout)
            self.assertEqual((root / 'calls').read_text().splitlines(), ['create'])
            (root / 'state').unlink()
            environment['FAIL_CREATE'] = '1'
            result = subprocess.run(['/bin/bash', '-ec', script], env=environment,
                                    capture_output=True, text=True, timeout=5)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Bucket creation not verified', result.stdout)

    def test_hermes_cluster_wiring_is_absent(self):
        for name in ('deployment.yaml', 'network-policy.yaml', 'configmap.yaml'):
            self.assertNotIn('langfuse', (ROOT / 'hermes/profiles/house-manager' / name).read_text().lower())
        self.assertNotIn('langfuse', (ROOT / 'argocd/apps/hermes.yaml').read_text())
        self.assertFalse((ROOT / 'hermes/profiles/house-manager/langfuse-sealed-secret.yaml').exists())
        self.assertFalse((ROOT / 'hermes/profiles/house-manager/langfuse-key-source.yaml').exists())


if __name__ == '__main__':
    unittest.main()
