import importlib.util,json,subprocess,sys,unittest
from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[2]

def load_script(filename):
    s=importlib.util.spec_from_file_location(filename,ROOT/'scripts'/filename)
    m=importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m

p=load_script('lxc_provisioning.py')

class AgentMemoryProvisioningTests(unittest.TestCase):
    def setUp(self):
        self.data=yaml.safe_load((ROOT/'inventory/services/infra-agent-memory.yml').read_text())
        self.service_dir=ROOT/'services/infra-agent-memory'

    def test_inventory_validates(self):
        p.validate(self.data)

    def test_scripts_have_valid_syntax(self):
        for script in self.service_dir.glob('*.sh'):
            with self.subTest(script=script.name):
                subprocess.run(['sh','-n',str(script)],check=True)

    def test_compose_file_exists(self):
        self.assertTrue((self.service_dir/'compose.yml').is_file())

    def test_compose_config_is_valid(self):
        # Requires a Compose implementation; skip if unavailable or too old.
        compose_cmd = None
        for cmd in (['docker', 'compose'], ['docker-compose']):
            try:
                r = subprocess.run(cmd + ['version'], check=True, capture_output=True, text=True)
                compose_cmd = cmd
                break
            except (subprocess.CalledProcessError, FileNotFoundError):
                continue
        if compose_cmd is None:
            self.skipTest('Docker Compose not available')
        secrets_dir = self.service_dir / 'secrets'
        secrets_dir.mkdir(exist_ok=True)
        (secrets_dir / 'auth_token').write_text(
            '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n'
        )
        tls_dir = secrets_dir / 'tls'
        tls_dir.mkdir(exist_ok=True)
        # Generate a throwaway self-signed certificate so compose config resolves mounts.
        subprocess.run(
            ['openssl', 'req', '-x509', '-nodes', '-newkey', 'rsa:2048', '-days', '1',
             '-keyout', str(tls_dir / 'infra-agent-memory.key'),
             '-out', str(tls_dir / 'infra-agent-memory.crt'),
             '-subj', '/CN=infra-agent-memory-test'],
            check=True, capture_output=True,
        )
        # Bootstrap the live config file expected by the compose mount.
        if not (self.service_dir / 'config.toml').is_file():
            (self.service_dir / 'config.toml').write_text(
                (self.service_dir / 'config.toml.example').read_text()
            )
        env = dict(
            INFRA_AGENT_MEMORY_SECRETS_DIR=str(secrets_dir),
            PATH=str(Path.home() / '.local/bin') + ':' + subprocess.os.environ.get('PATH', ''),
        )
        subprocess.run(
            compose_cmd + ['-f', str(self.service_dir / 'compose.yml'), 'config', '--quiet'],
            check=True, env={**subprocess.os.environ, **env}, capture_output=True,
        )

    def test_config_example_has_required_keys(self):
        cfg_path=self.service_dir/'config.toml.example'
        self.assertTrue(cfg_path.is_file())
        text=cfg_path.read_text()
        self.assertIn('embedding_provider = "none"', text)
        self.assertIn('bind = "0.0.0.0:49374"', text)
        self.assertIn('bearer_token_file', text)
        self.assertNotIn('REPLACE_WITH', text)

    def test_image_pin_matches_upstream(self):
        compose_text=(self.service_dir/'compose.yml').read_text()
        self.assertIn('akitaonrails/ai-memory:3.7.4@sha256:', compose_text)
        # Ensure a digest is present (64 hex chars after sha256:).
        import re
        self.assertRegex(compose_text, r'akitaonrails/ai-memory:3\.7\.4@sha256:[a-f0-9]{64}')

if __name__=='__main__':
    unittest.main()
