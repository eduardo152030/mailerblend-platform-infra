import re,unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]

class AgentMemoryConfigTests(unittest.TestCase):
    def test_config_example_has_required_values(self):
        cfg_path=ROOT/'services/infra-agent-memory/config.toml.example'
        self.assertTrue(cfg_path.is_file())
        text=cfg_path.read_text()
        self.assertIn('embedding_provider = "none"', text)
        self.assertIn('bind = "0.0.0.0:49374"', text)
        self.assertIn('bearer_token_file = "/run/secrets/auth_token"', text)
        self.assertIn('new_projects_restricted = true', text)
        self.assertIn('secure_cookie = true', text)
        self.assertIn('server_url = "https://192.168.1.76:49374"', text)
        # No placeholder tokens allowed in committed example.
        self.assertNotIn('REPLACE_WITH', text)
        # LLM provider must not be configured.
        self.assertNotRegex(text, re.compile(r'^\s*llm_provider\s*=\s*"', re.MULTILINE))

if __name__=='__main__':
    unittest.main()
