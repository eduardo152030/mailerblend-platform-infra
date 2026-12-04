import contextlib
import datetime
import io
import importlib.util
import json
import runpy
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[2] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import lxc_operator_ssh as gate

AUDIT = runpy.run_path(str(SCRIPTS / 'audit-lxc-ssh.py'))
CT_IP = '192.0.2.10'
ALIAS = 'infra-fixture'


class OperatorSSHTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = self.root / 'config'
        self.managed = self.root / 'managed'
        self.identity = self.root / 'alternate'
        subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '',
                        '-f', str(self.identity)], check=True)
        self.key = self.identity.with_suffix('.pub').read_text()
        self.pins = gate.pin_text(CT_IP, [self.key]).encode()
        self.personal = (f'Include {self.managed}/*.conf\n\n'
                         'Host personal\n    HostName personal.invalid\n')
        self.config.write_text(self.personal)

    def install(self, **kwargs):
        return gate.install_alias(ALIAS, CT_IP, self.identity, self.config,
                                  self.managed, self.pins, **kwargs)

    def test_create_idempotence_and_rollback(self):
        self.assertEqual(self.install(dry_run=True), 'ALIAS_PLANNED')
        self.assertFalse(self.managed.exists())
        with patch.object(gate, 'connect') as verify:
            first = self.install()
            self.assertTrue(first['changed'])
            fragment = self.managed / (ALIAS + '.conf')
            stamp = fragment.stat().st_mtime_ns
            self.assertFalse(self.install()['changed'])
            self.assertEqual(fragment.stat().st_mtime_ns, stamp)
            self.assertEqual(self.install(dry_run=True), 'ALIAS_PRESENT')
            self.assertEqual(verify.call_args.args[0], ALIAS)
            gate.rollback_alias(Path(first['backup']))
            gate.rollback_alias(Path(first['backup']))
        self.assertFalse(fragment.exists())
        self.assertEqual(self.personal, self.config.read_text())

    def personal_include(self):
        pin = self.root / 'personal.hosts'
        with patch.object(gate, 'connect'):
            first = self.install()
        fragment = self.managed / (ALIAS + '.conf')
        personal_alias = self.root / 'personal.conf'
        personal_alias.write_text(fragment.read_text().replace(
            str(self.managed / (ALIAS + '.hosts')), str(pin)))
        gate.rollback_alias(Path(first['backup']))
        self.config.write_text(f'Include {personal_alias}\n' + self.personal)
        return pin

    def test_personal_include_alias_preserved(self):
        pin = self.personal_include()
        pin.write_bytes(self.pins)
        before = self.config.read_bytes()
        real_command = gate.command
        calls = []

        def command(args, **kwargs):
            if '-vvG' in args:
                return real_command(args, **kwargs)
            calls.append(args)
            return SimpleNamespace(returncode=0, stderr='Authenticated to fixture using "publickey".')

        with patch.object(gate, 'command', side_effect=command):
            self.assertFalse(self.install()['changed'])
        self.assertEqual(len(calls), 1)
        self.assertFalse(any('KnownHosts' in item or 'HostKeyDNS' in item for item in calls[0]))
        self.assertEqual(before, self.config.read_bytes())
        self.assertEqual(self.pins, pin.read_bytes())

    def test_personal_alias_missing_or_wrong_persistent_pin(self):
        pin = self.personal_include()
        with patch.object(gate, 'connect') as connect:
            with self.assertRaisesRegex(gate.GateError, 'HOST_KEY_MISSING'):
                self.install()
            pin.write_bytes(b'wrong key')
            with self.assertRaisesRegex(gate.GateError, 'HOST_KEY_MISMATCH'):
                self.install()
            connect.assert_not_called()

    def test_trusted_pve_excludes_other_host_key_sources(self):
        self.config.write_bytes(self.pins)
        with patch.object(gate, 'command', return_value=SimpleNamespace(
                returncode=0, stdout='{}')) as command:
            gate.pve('pve', ['true'], self.config)
        args = command.call_args.args[0]
        self.assertIn('-oGlobalKnownHostsFile=none', args)
        self.assertIn('-oKnownHostsCommand=none', args)
        self.assertIn('-oVerifyHostKeyDNS=no', args)
        self.assertIn('-oUserKnownHostsFile=' + str(self.config), args)

    def test_conflicts_and_wrong_ip(self):
        self.config.write_text(self.personal + f'\nHost {ALIAS}\n    HostName 192.0.2.11\n')
        with self.assertRaisesRegex(gate.GateError, 'ALIAS_MISMATCH'):
            self.install()
        with self.config.open('a') as handle:
            handle.write(f'Host {ALIAS}\n    User root\n')
        with self.assertRaisesRegex(gate.GateError, 'ALIAS_CONFLICT'):
            self.install()

    def test_failed_connection_rolls_back(self):
        with patch.object(gate, 'connect', side_effect=gate.GateError('AUTH_FAILED')):
            with self.assertRaisesRegex(gate.GateError, 'AUTH_FAILED'):
                self.install()
        self.assertEqual(list(self.managed.glob('*.conf')), [])
        self.assertEqual(list(self.managed.glob('*.hosts')), [])
        self.assertEqual(self.config.read_text(), self.personal)

    def test_changed_pin_blocks_retry(self):
        with patch.object(gate, 'connect'):
            self.install()
        pin_file = self.managed / (ALIAS + '.hosts')
        pin_file.write_bytes(b'other pin\n')
        with self.assertRaisesRegex(gate.GateError, 'HOST_KEY_MISMATCH'):
            self.install()
        self.assertEqual(pin_file.read_bytes(), b'other pin\n')

    def test_guest_observation_checks_pve_interface_and_key(self):
        key = gate.public_key(self.key)[0]
        guest = dict(hostname=ALIAS, addresses=[CT_IP], active=True, key=False)
        with patch.object(gate, 'pve', side_effect=[
            dict(hostname=ALIAS, net0=f'name=ens18,ip={CT_IP}/24'),
            dict(status='running', vmid=9001), guest,
        ]) as pve, patch.object(gate.socket, 'socket') as route:
            route.return_value.__enter__.return_value.getsockname.return_value = ('192.0.2.5', 0)
            self.assertEqual(gate.observe('pve', 'pve', 9001, key, self.root, CT_IP),
                             (CT_IP, {**guest, 'interface': 'ens18'}))
            payload = json.loads(pve.call_args.args[-1])
            self.assertEqual(payload[:2], [key, 'ens18'])
        with self.assertRaisesRegex(gate.GateError, 'KEY_MISSING'):
            gate.guest_status(guest, hardened=True)

    def test_stopped_never_probes_guest(self):
        with patch.object(gate, 'pve', side_effect=[{}, {'status': 'stopped'}]) as pve:
            with self.assertRaisesRegex(gate.GateError, 'STOPPED'):
                gate.observe('pve', 'pve', 9001, self.key, self.root)
            self.assertEqual(pve.call_count, 2)

    def test_conflict_blocks_gate(self):
        with patch.object(gate, 'pve', return_value=['MANAGEMENT_IP_CONFLICT']):
            with self.assertRaisesRegex(gate.GateError, 'MANAGEMENT_IP_CONFLICT'):
                gate.check_conflicts('pve', self.root, 9001, ALIAS, CT_IP)

    def test_audit_reports_stopped_unmanaged_vm_and_orphans(self):
        args = SimpleNamespace(managed_dir=self.managed, node='pve', pve_host='pve',
                               pve_known_hosts=self.root, ssh_config=self.config)
        self.managed.mkdir()
        (self.managed / 'gone.conf').touch()
        resources = [dict(vmid=1, name='fixture-qa', type='lxc', node='pve', status='stopped'),
                     dict(vmid=2, name='rehearsal-x', type='lxc', node='other', status='running'),
                     dict(vmid=3, name='vm', type='qemu', node='pve', status='running')]
        result = AUDIT['audit']({}, resources, args, self.key, self.identity)
        self.assertEqual([row['result'] for row in result['results']],
                         ['STOPPED', 'NOT_VERIFIED', 'NOT_LXC'])
        self.assertEqual(result['results'][1]['findings'], ['NOT_MANAGED'])
        self.assertEqual(result['orphan_aliases'], ['gone'])

    def test_gate_failure_prevents_activation_artifacts(self):
        spec = importlib.util.spec_from_file_location('verifier', SCRIPTS / 'verify-new-lxc.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        (self.root / 'manifest.json').write_text(json.dumps({
            'fixture': False, 'files': {}, 'operator_station': 'operator',
            'declared': {'service': {'vmid': 9001, 'name': ALIAS}},
        }))
        with patch.object(sys, 'argv', [str(spec.origin), '--bundle', str(self.root),
                                       '--node', 'pve', '--operator-station', 'operator']):
            with patch.object(module, 'operator_gate', side_effect=gate.GateError('KEY_MISSING')):
                with self.assertRaises(SystemExit) as failure:
                    module.main()
        self.assertEqual(failure.exception.code, 1)
        self.assertFalse((self.root / 'verification.json').exists())
        self.assertFalse((self.root / 'activation').exists())

    def test_ens18_pass_then_failure_revokes_both_consumers(self):
        def load(name):
            spec = importlib.util.spec_from_file_location(name, SCRIPTS / f'{name}.py')
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            return module

        verifier, activator, provision = map(load, ('verify-new-lxc', 'activate-lxc-monitoring', 'new-lxc'))
        for folder in ('ssh', 'monitoring'):
            (self.root / folder).mkdir()
        for name in ('cadvisor.json', 'blackbox.json', 'expected-inventory.yml'):
            (self.root / 'monitoring' / name).write_text('[]')
        (self.root / 'monitoring/node-exporter.json').write_text('[{"labels": {}}]')
        service = dict(vmid=9001, name=ALIAS, ip=CT_IP+'/24')
        manifest = dict(fixture=False, files={}, operator_station='operator',
                        declared=dict(service=service, network={'dhcp': True},
                                      resources=dict(cpu=2, memory=512),
                                      monitoring=dict(docker=False)))
        (self.root / 'manifest.json').write_text(json.dumps(manifest))
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        ssh = dict(result='PASS', ct_id=9001, hostname=ALIAS, station='operator',
                   ip=CT_IP, interface='ens18', direct_public_key='PASS', alias_public_key='PASS',
                   key_fingerprint='fixture', host_pins_sha256='fixture', observed_at_utc=now)
        actual = dict(hostname=ALIAS, cores=2, memory=512, net0='ip=dhcp,name=ens18',
                      status='running', uptime=100, cpu_seconds=5,
                      guest_addresses=[{'addr_info': [{'local': CT_IP}]}])
        metrics = (f'lxc_cpu_capacity_cores{{ct_id="9001"}} 2\n'
                   f'lxc_cpu_collector_timestamp_seconds {time.time()}\n'
                   'lxc_cpu_collector_success 1\nlxc_cpu_usage_seconds_total 5\n'
                   'node_memory_MemTotal_bytes 536870912\n').encode()
        receipt_path = self.root / 'verification.json'
        argv = ['verify', '--bundle', str(self.root), '--node', 'pve', '--operator-station', 'operator']
        with patch.object(sys, 'argv', argv), patch.object(verifier, 'operator_gate', return_value=ssh):
            with patch.object(verifier, 'pve', return_value=actual) as pve:
                with patch.object(verifier.urllib.request, 'urlopen', return_value=io.BytesIO(metrics)):
                    verifier.main()
                    self.assertEqual(pve.call_args.args[1][-1], 'ens18')
                    self.assertIn("'dev',interface", pve.call_args.args[1][2])
        original = receipt_path.read_bytes()
        with patch.object(gate.socket, 'gethostname', return_value='operator'):
            gate.current_receipt(self.root, receipt_path)
            with patch.object(gate, 'RECEIPT_MAX_AGE', -1):
                with self.assertRaisesRegex(gate.GateError, 'VERIFICATION_EXPIRED'):
                    gate.current_receipt(self.root, receipt_path)
            peer = (
                "import json, sys; print('a' * 64, flush=True); "
                "print(json.dumps(json.load(sys.stdin)))"
            )
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                activator.activate_over_ssh([sys.executable, '-c', peer], receipt_path, 9001)
            request = json.loads(output.getvalue())
            self.assertEqual(request['receipt'], json.loads(original))
            self.assertEqual(request['challenge'], 'a' * 64)
            self.assertEqual(set(request['targets']), {
                'node-exporter.json', 'cadvisor.json', 'blackbox.json',
            })
        with patch.object(gate.socket, 'gethostname', return_value='other-workstation'):
            with self.assertRaisesRegex(gate.GateError, 'VERIFICATION_BUNDLE_MISMATCH'):
                gate.current_receipt(self.root, receipt_path)
        with patch.object(sys, 'argv', argv):
            with patch.object(verifier, 'operator_gate', side_effect=gate.GateError('HOST_KEY_MISMATCH')):
                with self.assertRaises(SystemExit):
                    verifier.main()
        for path in ('verification.json', 'ssh/operator-verified.json', 'activation'):
            self.assertFalse((self.root / path).exists(), path)
        receipt_path.write_bytes(original)
        with patch.object(activator.subprocess, 'Popen') as remote:
            with self.assertRaisesRegex(gate.GateError, 'VERIFICATION_NOT_CURRENT'):
                activator.activate_over_ssh(['fixture'], receipt_path, 9001)
            remote.assert_not_called()
        with patch.object(sys, 'stdin', io.StringIO(original.decode())), patch.object(
                Path, 'read_text', return_value='infra-prom'):
            with patch.object(activator, 'activate') as transaction:
                with self.assertRaisesRegex(gate.GateError, 'INVALID_PROM_SESSION'):
                    activator.receive(SimpleNamespace())
                transaction.assert_not_called()
        with self.assertRaisesRegex(gate.GateError, 'VERIFICATION_NOT_CURRENT'):
            provision.refresh_docs(self.root, receipt_path)

    def test_connection_must_authenticate_via_public_key(self):
        with patch.object(gate, 'command', return_value=SimpleNamespace(
                returncode=0, stderr='Authenticated to fixture using "none".')):
            with self.assertRaisesRegex(gate.GateError, 'AUTH_FAILED'):
                gate.connect(CT_IP, self.config, self.identity)
        with patch.object(gate, 'command', return_value=SimpleNamespace(
                returncode=0, stderr='Authenticated to fixture using "publickey".')):
            gate.connect(CT_IP, self.config, self.identity)

    def test_receipt_requires_complete_gate(self):
        receipt = dict(ct_id=9001, service=ALIAS, result='PASS')
        with self.assertRaisesRegex(gate.GateError, 'OPERATOR_SSH_NOT_VERIFIED'):
            gate.require_receipt(receipt)
        receipt['ssh_operator_access'] = {
            'result': 'PASS', 'ct_id': 9001, 'hostname': ALIAS, 'ip': CT_IP,
            'direct_public_key': 'PASS', 'alias_public_key': 'PASS',
            'station': 'operator', 'key_fingerprint': 'fixture',
            'host_pins_sha256': 'fixture', 'observed_at_utc': 'fixture',
        }
        gate.require_receipt(receipt)
        receipt['ssh_operator_access']['result'] = 'DRY_RUN'
        with self.assertRaises(gate.GateError):
            gate.require_receipt(receipt)


if __name__ == '__main__':
    unittest.main()
