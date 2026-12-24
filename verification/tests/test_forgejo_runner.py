from pathlib import Path
import fnmatch
import ipaddress
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / 'forgejo-runner'


def load(name):
    return yaml.safe_load((APP / name).read_text())


class ForgejoRunnerTests(unittest.TestCase):
    def setUp(self):
        self.pod = load('statefulset.yaml')['spec']['template']['spec']

    def test_pods_are_unprivileged_and_pinned(self):
        self.assertFalse(self.pod['automountServiceAccountToken'])
        self.assertTrue(self.pod['securityContext']['runAsNonRoot'])
        self.assertNotIn('hostNetwork', self.pod)
        self.assertFalse([v for v in self.pod['volumes'] if 'hostPath' in v])
        for c in self.pod['initContainers'] + self.pod['containers']:
            self.assertRegex(c['image'], r':[^@]+@sha256:[a-f0-9]{64}$')
            self.assertFalse(c['securityContext']['allowPrivilegeEscalation'])
            self.assertEqual(c['securityContext']['capabilities'], {'drop': ['ALL']})
            self.assertIn('memory', c['resources']['limits'])

    def test_app_pods_differ_only_where_they_must(self):
        app = load('app-statefulset.yaml')['spec']['template']['spec']
        for key in ('automountServiceAccountToken', 'securityContext', 'nodeSelector', 'tolerations'):
            self.assertEqual(app[key], self.pod[key], key)
        self.assertFalse([v for v in app['volumes'] if 'hostPath' in v])
        for c in app['initContainers'] + app['containers']:
            self.assertRegex(c['image'], r':[^@]+@sha256:[a-f0-9]{64}$')
            self.assertEqual(c['securityContext'], self.pod['containers'][0]['securityContext'])
            self.assertIn('memory', c['resources']['limits'])

    def test_app_loop_is_never_pid_1(self):
        # Its kill of all processes would spare only itself and PID 1.
        app = load('app-statefulset.yaml')['spec']['template']['spec']
        self.assertTrue(app['shareProcessNamespace'])
        self.assertEqual(app['containers'][0]['command'], ['/bin/bash', '/config/loop.sh'])

    def test_pods_match_the_ci_node(self):
        node = yaml.safe_load((ROOT / 'k3s-ansible/host_vars/192.168.0.24.yml').read_text())
        args = node['extra_agent_args']
        taint = self.pod['tolerations'][0]
        self.assertIn(f"--node-taint {taint['key']}={taint['value']}:{taint['effect']}", args)
        tier = self.pod['nodeSelector']['homelab/workload-tier']
        self.assertIn(f'--node-label homelab/workload-tier={tier}', args)

    def test_one_job_per_pod(self):
        for name in ('configmap.yaml', 'app-configmap.yaml'):
            config = yaml.safe_load(load(name)['data']['config.yaml'])
            self.assertEqual(config['runner']['capacity'], 1, name)

    def test_egress_blocks_private_networks(self):
        policy = load('network-policy.yaml')['spec']
        self.assertEqual(policy['podSelector'], {})
        self.assertEqual(policy['policyTypes'], ['Ingress', 'Egress'])
        self.assertEqual(policy['ingress'], [])
        blocks = [to['ipBlock'] for rule in policy['egress'] for to in rule['to'] if 'ipBlock' in to]
        self.assertEqual(len(blocks), 1)
        excluded = [ipaddress.ip_network(n) for n in blocks[0]['except']]
        for address in ('10.42.3.7', '10.43.0.1', '192.168.0.11', '192.168.0.40', '100.100.100.100', '169.254.169.254'):
            self.assertTrue(any(ipaddress.ip_address(address) in n for n in excluded), address)

    def test_application_is_manual_and_covers_the_manifests(self):
        app = yaml.safe_load((ROOT / 'argocd/apps/forgejo-runner.yaml').read_text())
        self.assertNotIn('automated', app['spec']['syncPolicy'])
        names = app['spec']['source']['directory']['include'].strip('{}').split(',')
        for path in APP.glob('*.yaml'):
            self.assertTrue(any(fnmatch.fnmatch(path.name, n) for n in names), path.name)
        self.assertIn('registration-sealed-secret.yaml', names)
        self.assertIn('app-registration-sealed-secret.yaml', names)


if __name__ == '__main__':
    unittest.main()
