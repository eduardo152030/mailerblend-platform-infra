import importlib.util
import json
from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
CANDIDATE = ROOT / 'services/edge-router/nginx/ct614-decommission/edge.nucleotecnologico.es.conf'


class CT614DecommissionTests(unittest.TestCase):
    def test_router_retires_only_ct614_and_preserves_ct617(self):
        text = CANDIDATE.read_text()
        self.assertNotIn('192.168.1.114', text)
        self.assertEqual(text.count('proxy_pass http://192.168.1.117:18088/healthz;'), 1)
        self.assertEqual(text.count('proxy_pass http://192.168.1.117:18088/ingest;'), 1)
        self.assertEqual(text.count('return 410;'), 3)
        self.assertIn('ssl_certificate     /etc/letsencrypt/live/edge.nucleotecnologico.es/fullchain.pem;', text)

    def test_active_registries_retire_ct614_without_erasing_evidence(self):
        migration = yaml.safe_load((ROOT / 'services/common/exporter-migration.yml').read_text())
        for key in ('prometheus_integrated', 'telegram_chain_verified'):
            self.assertNotIn(614, migration[key])
        for key in ('exporters_validated', 'cpu_contract_verified'):
            self.assertNotIn('614', migration[key])
        self.assertEqual(migration['retired']['614']['service'], 'infra-nucleoedge')
        self.assertTrue((ROOT / migration['retired']['614']['evidence']).is_file())
        queue = yaml.safe_load((ROOT / 'services/common/phase4-recovery-queue.yml').read_text())
        self.assertEqual(queue['retired'][0]['ct'], 614)
        self.assertFalse(queue['items'])

    def test_monitoring_has_no_active_ct614_contract(self):
        for name in ('node-exporter.json', 'cadvisor.json', 'blackbox.json'):
            rows = json.loads((ROOT / f'services/infra-prom/config/targets/{name}').read_text())
            self.assertNotIn('192.168.1.114', json.dumps(rows))
            self.assertNotIn('nucleo', json.dumps(rows).lower())
        rules = (ROOT / 'services/infra-prom/config/rules/infra-containers.yml').read_text()
        self.assertNotIn('infra-nucleoedge', rules)
        self.assertIn('infra-mailerblend-edge', rules)
        availability = (ROOT / 'services/infra-prom/config/rules/container-availability.yml').read_text()
        self.assertNotIn('infra-nucleoedge', availability)

    def test_generated_dashboards_have_no_retired_alias_or_inventory_link(self):
        for name in ('proxmox-lxc-fleet.json', 'proxmox-lxc-details.json'):
            text = (ROOT / f'services/infra-grafana/config/provisioning/fleet-assets/{name}').read_text()
            self.assertNotIn('infra-nucleoedge', text)
            self.assertNotIn('edge-nucleotecnologico-collect', text)
        details = (ROOT / 'services/infra-grafana/config/provisioning/fleet-assets/proxmox-lxc-details.json').read_text()
        self.assertNotIn('vmid=~\\"610|611|614|', details)

    def test_backup_and_router_scripts_are_explicitly_scoped(self):
        backup = (ROOT / 'scripts/backup-ct614-decommission.sh').read_text()
        self.assertIn('--snapshot-614', backup)
        self.assertIn('vzdump "$vmid" --mode snapshot', backup)
        self.assertNotIn('pct destroy', backup)
        rehearsal = (ROOT / 'scripts/rehearse-ct614-restore.sh').read_text()
        self.assertIn('--approved-rehearsal', rehearsal)
        self.assertIn('link_down=1', rehearsal)
        self.assertIn('pct restore "$vmid"', rehearsal)
        self.assertNotIn('pct start', rehearsal)
        self.assertIn("^rootfs: local-lvm:vm-90614-disk-0,", rehearsal)
        self.assertLess(rehearsal.index('trap cleanup EXIT'), rehearsal.index('mount_output=$(pct mount'))
        self.assertIn('pct restore "$vmid" "$archive" --storage local-lvm --force 1', rehearsal)
        apply = (ROOT / 'services/edge-router/nginx/ct614-decommission/apply.sh').read_text()
        self.assertIn('--approved-reload', apply)
        self.assertIn('expected_active_sha=31d6ed2b00e0bb7a746ad7e53e1a33f6c013ebe506cb50097e83796def8db3ac', apply)


if __name__ == '__main__':
    unittest.main()
