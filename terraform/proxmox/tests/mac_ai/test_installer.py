import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'scripts/mac-ai'


class InstallerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.prefix = self.home / '.local/lib/mac-ai'
        self.bin = self.home / '.local/bin'
        self.key = self.home / '.config/mac-coding-agent/api-key'
        self.key.parent.mkdir(parents=True)
        self.key.write_text('synthetic-install-secret\n')
        self.key.chmod(0o600)
        (self.home / '.bashrc').write_text('# original synthetic shell configuration\n')
        fake = self.prefix / 'runtime/node_modules/.bin/opencode'
        fake.parent.mkdir(parents=True)
        fake.write_text('#!/bin/sh\necho 1.19.6\n')
        fake.chmod(0o700)
        self.bin.mkdir(parents=True)
        (self.bin / 'mac-ai').write_text('previous synthetic launcher\n')
        self.env = os.environ.copy()
        self.env.update({'HOME': str(self.home), 'SHELL': '/bin/bash'})
        self.env['PATH'] = os.pathsep.join(
            item for item in self.env['PATH'].split(os.pathsep)
            if item != str(self.bin)
        )

    def run_script(self, name, *args):
        return subprocess.run(
            ['bash', str(SOURCE / name), *args],
            env=self.env, text=True, capture_output=True, timeout=60,
        )

    def test_install_reinstall_new_shell_and_rollback(self):
        first = self.run_script('install.sh')
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertNotIn('synthetic-install-secret', first.stdout + first.stderr)
        launcher = self.bin / 'mac-ai'
        self.assertTrue(launcher.is_symlink())
        launcher_backups = list(self.bin.glob('mac-ai.pre-mac-ai-*'))
        self.assertEqual(len(launcher_backups), 1)
        self.assertEqual(launcher_backups[0].read_text(), 'previous synthetic launcher\n')
        version = subprocess.run(
            [str(launcher), '--version'], env=self.env,
            text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(version.stdout.strip(), 'mac-ai 1.0.0')
        config_path = self.home / '.config/mac-ai/config.json'
        config = json.loads(config_path.read_text())
        self.assertEqual(config['key_file'], str(self.key))
        self.assertEqual(config['model'], 'qwen4-35b-a3b-ud-iq4_xs')
        self.assertEqual(stat.S_IMODE(config_path.stat().st_mode), 0o600)
        opencode = self.home / '.config/mac-ai/opencode.jsonc'
        self.assertNotIn('synthetic-install-secret', opencode.read_text())
        self.assertIn('{file:', opencode.read_text())
        self.assertTrue((self.home / 'como hablar con mac.md').is_file())

        rc = self.home / '.bashrc'
        self.assertEqual(rc.read_text().count('# mac-ai managed PATH'), 1)
        backups = list(self.home.glob('.bashrc.mac-ai-backup-*'))
        self.assertEqual(len(backups), 1)
        second = self.run_script('install.sh')
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(rc.read_text().count('# mac-ai managed PATH'), 1)
        self.assertEqual(len(list(self.home.glob('.bashrc.mac-ai-backup-*'))), 1)
        self.assertEqual(len(list(self.bin.glob('mac-ai.pre-mac-ai-*'))), 1)

        shell = subprocess.run(
            ['bash', '--noprofile', '--norc', '-c', 'source "$HOME/.bashrc"; mac-ai --version'],
            env=self.env, text=True, capture_output=True, timeout=10,
        )
        self.assertEqual(shell.returncode, 0, shell.stderr)
        self.assertEqual(shell.stdout.strip(), 'mac-ai 1.0.0')

        removed = self.run_script('uninstall.sh')
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertFalse(launcher.exists())
        self.assertTrue(config_path.exists())
        self.assertTrue(self.key.exists())
        self.assertNotIn('# mac-ai managed PATH', rc.read_text())

    def test_install_migrates_only_the_previous_active_ornith_default(self):
        config_dir = self.home / '.config/mac-ai'
        config_dir.mkdir(parents=True)
        config_path = config_dir / 'config.json'
        config_path.write_text(json.dumps({
            'model': 'ornith-1-5-35b-a3b-ad-q4_k-iq4_xs',
            'base_url': 'http://192.168.1.61:8080/v1',
        }))
        result = self.run_script('install.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        config = json.loads(config_path.read_text())
        self.assertEqual(config['model'], 'qwen4-35b-a3b-ud-iq4_xs')
        self.assertEqual(config['base_url'], 'http://192.168.1.61:8080/v1')

    def test_bootstrap_requires_full_commit_without_network(self):
        result = self.run_script('bootstrap.sh', 'main')
        self.assertEqual(result.returncode, 2)
        self.assertIn('commit-sha', result.stderr)


if __name__ == '__main__':
    unittest.main()
