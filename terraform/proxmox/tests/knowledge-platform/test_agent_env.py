import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

spec = importlib.util.spec_from_file_location(
    "agent_env", ROOT / "scripts/knowledge-platform/agent_env.py",
)
agent_env = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent_env)


class AgentEnvTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name) / "knowledge-platform"
        self.directory.mkdir(mode=0o700)
        self.file = self.directory / "agent.env"
        self.write_valid()

    def write_valid(self):
        self.file.write_text(
            "# private store\nOUTLINE_URL=https://infra-doc.mailerblend.com/\n"
            "OUTLINE_API_TOKEN=test-secret-token\n",
            encoding="utf-8",
        )
        self.file.chmod(0o600)

    def test_load_valid_env_and_strip_trailing_slash(self):
        values = agent_env.load_secure_env(self.file)
        self.assertEqual(values["OUTLINE_URL"], "https://infra-doc.mailerblend.com")
        self.assertEqual(values["OUTLINE_API_TOKEN"], "test-secret-token")

    def test_reject_world_or_group_readable_file(self):
        self.file.chmod(0o640)
        with self.assertRaisesRegex(ValueError, "0600"):
            agent_env.load_secure_env(self.file)

    def test_reject_group_accessible_directory(self):
        self.directory.chmod(0o750)
        with self.assertRaisesRegex(ValueError, "directory"):
            agent_env.load_secure_env(self.file)

    def test_reject_symlink(self):
        link = self.directory / "link.env"
        link.symlink_to(self.file)
        with self.assertRaisesRegex(ValueError, "symlink"):
            agent_env.load_secure_env(link)

    def test_reject_non_https_or_embedded_credentials(self):
        for bad in ("http://infra-doc.mailerblend.com", "https://user:pass@infra-doc.mailerblend.com"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "HTTPS"):
                agent_env.validate_url(bad)

    def test_missing_required_key_fails_closed(self):
        self.file.write_text("OUTLINE_URL=https://infra-doc.mailerblend.com\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "OUTLINE_API_TOKEN"):
            agent_env.load_secure_env(self.file)

    def test_run_injects_token_without_printing_it(self):
        env = os.environ.copy()
        env.pop("OUTLINE_API_TOKEN", None)
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/knowledge-platform/agent_env.py"),
             "run", "--file", str(self.file), "--",
             sys.executable, "-c",
             "import os; print('URL=' + os.environ['OUTLINE_URL'] + ' HAS_TOKEN=' + str(bool(os.environ['OUTLINE_API_TOKEN'])))"],
            capture_output=True, text=True, env=env, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("HAS_TOKEN=True", result.stdout)
        self.assertNotIn("test-secret-token", result.stdout)
        self.assertNotIn("test-secret-token", result.stderr)

    def test_check_output_redacts_token(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "scripts/knowledge-platform/agent_env.py"),
             "check", "--file", str(self.file)],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('"status": "OK"', result.stdout)
        self.assertNotIn("test-secret-token", result.stdout)


if __name__ == "__main__":
    unittest.main()
