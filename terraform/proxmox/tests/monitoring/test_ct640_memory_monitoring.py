import json
import stat
import yaml
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class TestCT640MemoryMonitoring(unittest.TestCase):
    def setUp(self):
        self.blackbox_yml_path = ROOT / 'services/infra-blackbox/config/blackbox.yml'
        self.compose_path = ROOT / 'services/infra-blackbox/compose/docker-compose.yml'
        self.cert_path = ROOT / 'services/infra-blackbox/config/certs/infra-agent-memory.crt'
        self.blackbox_json_path = ROOT / 'services/infra-prom/config/targets/blackbox.json'
        self.ct640_alerts_path = ROOT / 'services/infra-prom/config/rules/ct640-alerts.yml'

    def test_blackbox_module_has_ca_file_and_insecure_skip_verify_false(self):
        with open(self.blackbox_yml_path) as f:
            config = yaml.safe_load(f)

        module = config['modules'].get('http_2xx_infra_agent_memory')
        self.assertIsNotNone(module, 'Module http_2xx_infra_agent_memory not found')

        http_config = module.get('http', {})
        tls_config = http_config.get('tls_config', {})

        self.assertEqual(tls_config.get('ca_file'), '/etc/blackbox/certs/infra-agent-memory.crt')
        self.assertIs(tls_config.get('insecure_skip_verify'), False)
        self.assertEqual(http_config.get('valid_status_codes'), [200])
        self.assertIn(
            '"status"\\s*:\\s*"ok"',
            http_config.get('fail_if_body_not_matches_regexp', []),
        )

    def test_public_certificate_is_pem_and_readable_by_container(self):
        self.assertTrue(self.cert_path.is_file(), 'Pinned certificate missing')
        mode = stat.S_IMODE(self.cert_path.stat().st_mode)
        self.assertEqual(mode, 0o644, 'Public certificate must be readable inside container')
        self.assertIn('-----BEGIN CERTIFICATE-----', self.cert_path.read_text())

    def test_compose_mounts_certificate(self):
        with open(self.compose_path) as f:
            compose = yaml.safe_load(f)
        
        volumes = compose['services']['blackbox-exporter']['volumes']
        cert_mount_found = any(
            'infra-agent-memory.crt' in vol and ':ro' in vol 
            for vol in volumes
        )
        self.assertTrue(cert_mount_found, 'Certificate mount not found in docker-compose.yml')

    def test_ct640_entry_in_blackbox_json(self):
        with open(self.blackbox_json_path) as f:
            catalog = json.load(f)
        
        ct640_entries = [
            entry for entry in catalog 
            if entry.get('labels', {}).get('service') == 'infra-agent-memory'
        ]
        
        self.assertEqual(len(ct640_entries), 1, 'CT640 entry not found or multiple entries')
        
        entry = ct640_entries[0]
        labels = entry['labels']
        
        self.assertEqual(labels.get('module'), 'http_2xx_infra_agent_memory')
        self.assertEqual(labels.get('vmid'), '640')
        self.assertIn('https://192.168.1.76:49374/healthz', entry['targets'])

    def test_ct640_alerts_expression(self):
        with open(self.ct640_alerts_path) as f:
            alerts = yaml.safe_load(f)

        self.assertEqual(alerts['groups'][0]['name'], 'infra_agent_memory')
        rules = alerts['groups'][0]['rules']
        by_name = {rule['alert']: rule for rule in rules}
        self.assertEqual(
            set(by_name),
            {'AgentMemoryDown', 'AgentMemoryContainerAbsent', 'AgentMemoryDataDirFilling'},
            'Deployed CT640 alerts must be preserved without dropping rules',
        )
        expr = by_name['AgentMemoryDown']['expr']
        self.assertIn('probe_success', expr)
        self.assertIn('job="blackbox"', expr)
        self.assertIn('service="infra-agent-memory"', expr)


if __name__ == '__main__':
    unittest.main()