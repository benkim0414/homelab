"""Retired IPC source witness and preserved Hermes storage/mount boundaries."""
from pathlib import Path
import importlib.util
import unittest
import yaml

ROOT = Path(__file__).resolve().parents[2]


class LangfuseProfileMountTests(unittest.TestCase):
    def test_approved_storage_growth_preserves_claim_contract(self):
        claim = yaml.safe_load((ROOT / 'hermes/profiles/house-manager/storage.yaml').read_text())
        self.assertEqual(claim['metadata']['name'], 'hermes-data')
        self.assertEqual(claim['metadata']['namespace'], 'hermes')
        self.assertEqual(claim['metadata']['annotations']['argocd.argoproj.io/sync-options'],
                         'Prune=false,Delete=false')
        self.assertEqual(claim['spec']['storageClassName'], 'longhorn')
        self.assertEqual(claim['spec']['accessModes'], ['ReadWriteOnce'])
        self.assertEqual(claim['spec']['resources']['requests']['storage'], '20Gi')

    def test_constructor_settings_are_scoped_not_ambient_only(self):
        spec = importlib.util.spec_from_file_location('scoped_source', ROOT / 'hermes/profiles/house-manager/langfuse-key-source.py')
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.SCOPED_SETTINGS, {
            'HERMES_LANGFUSE_BASE_URL': 'http://langfuse-web.langfuse.svc.cluster.local:3000',
            'HERMES_LANGFUSE_CAPTURE': 'metadata',
            'HERMES_LANGFUSE_ENV': 'homelab-cluster',
            'HERMES_LANGFUSE_SAMPLE_RATE': '1',
        })

    def test_retired_mounts_preserve_existing_storage(self):
        docs = list(yaml.safe_load_all((ROOT / 'hermes/profiles/house-manager/deployment.yaml').read_text()))
        deployment = next(d for d in docs if d['kind'] == 'Deployment')
        pod = deployment['spec']['template']['spec']
        volumes = {v['name']: v for v in pod['volumes']}
        self.assertFalse(any(name.startswith('langfuse-') for name in volumes))
        self.assertEqual(volumes['data']['persistentVolumeClaim']['claimName'], 'hermes-data')
        container = next(c for c in pod['containers'] if c['name'] == 'hermes')
        mounts = {m['name']: m for m in container['volumeMounts']}
        self.assertFalse(any(name.startswith('langfuse-') for name in mounts))
        for container in pod.get('initContainers', []):
            self.assertFalse(any(m['name'].startswith('langfuse-')
                                 for m in container.get('volumeMounts', [])))
        self.assertEqual(deployment['spec']['strategy']['type'], 'Recreate')
        self.assertFalse(pod['automountServiceAccountToken'])



if __name__ == '__main__':
    unittest.main()
