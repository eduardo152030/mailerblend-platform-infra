import importlib.util
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
REAL_READ = os.read

spec = importlib.util.spec_from_file_location(
    "agent_env", ROOT / "scripts/knowledge-platform/agent_env.py",
)
agent_env = importlib.util.module_from_spec(spec)
spec.loader.exec_module(agent_env)


class AgentEnvTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.directory = self.root / "knowledge-platform"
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

    def test_reject_world_writable_directory(self):
        self.directory.chmod(0o777)
        with self.assertRaisesRegex(ValueError, "0700"):
            agent_env.load_secure_env(self.file)

    def test_reject_directory_owned_by_another_user(self):
        original = os.lstat(self.directory)
        foreign = mock.Mock()
        foreign.st_mode = original.st_mode
        foreign.st_uid = original.st_uid + 1
        with mock.patch.object(agent_env.os, "fstat", return_value=foreign):
            with self.assertRaisesRegex(ValueError, "not owned by the current user"):
                agent_env.load_secure_env(self.file)

    def test_reject_symlinked_custody_directory(self):
        real = self.root / "real-custody"
        real.mkdir(mode=0o700)
        moved = real / "agent.env"
        os.replace(self.file, moved)
        moved.chmod(0o600)
        os.rmdir(self.directory)
        link = self.root / "knowledge-platform"
        link.symlink_to(real, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            agent_env.load_secure_env(link / "agent.env")

    def test_reject_symlink(self):
        link = self.directory / "link.env"
        link.symlink_to(self.file)
        with self.assertRaisesRegex(ValueError, "symlink"):
            agent_env.load_secure_env(link)

    def test_reject_file_replaced_by_symlink_after_open_start(self):
        original = os.lstat(self.file)
        replaced = mock.Mock()
        replaced.st_mode = stat.S_IFLNK | 0o777
        replaced.st_uid = original.st_uid
        directory_info = self.directory.stat()
        with mock.patch.object(agent_env.os, "fstat", side_effect=[directory_info, replaced]):
            with self.assertRaisesRegex(ValueError, "not a regular file"):
                agent_env.load_secure_env(self.file)

    def test_reads_from_the_verified_descriptor_with_nofollow(self):
        seen = {}
        real_open = os.open
        real_fstat = os.fstat

        def spy_open(path, flags, *args, **kwargs):
            seen.setdefault("flags", []).append(flags)
            seen.setdefault("dir_fds", []).append(kwargs.get("dir_fd"))
            return real_open(path, flags, *args, **kwargs)

        def spy_fstat(fd):
            seen.setdefault("checked_fds", []).append(fd)
            return real_fstat(fd)

        def spy_read(fd, size):
            seen.setdefault("reads", []).append(fd)
            return REAL_READ(fd, size)

        with mock.patch.object(agent_env.os, "open", side_effect=spy_open), \
                mock.patch.object(agent_env.os, "fstat", side_effect=spy_fstat), \
                mock.patch.object(agent_env.os, "read", side_effect=spy_read):
            values = agent_env.load_secure_env(self.file)

        self.assertEqual(values["OUTLINE_API_TOKEN"], "test-secret-token")
        self.assertEqual(seen["dir_fds"], [None, seen["checked_fds"][0]])
        self.assertTrue(all(flags & getattr(os, "O_NOFOLLOW", 0) for flags in seen["flags"]))
        self.assertTrue(seen["reads"])
        self.assertTrue(all(fd == seen["checked_fds"][1] for fd in seen["reads"]))

    def test_directory_replacement_keeps_verified_descriptor(self):
        old_directory = self.root / "original-custody"
        real_open = os.open

        def replace_before_file_open(path, flags, *args, **kwargs):
            if kwargs.get("dir_fd") is not None:
                self.directory.rename(old_directory)
                self.directory.mkdir(mode=0o700)
                self.write_valid()
                self.file.write_text(
                    "OUTLINE_URL=https://example.test\nOUTLINE_API_TOKEN=replacement\n",
                    encoding="utf-8",
                )
            return real_open(path, flags, *args, **kwargs)

        with mock.patch.object(agent_env.os, "open", side_effect=replace_before_file_open):
            values = agent_env.load_secure_env(self.file)
        self.assertEqual(values["OUTLINE_API_TOKEN"], "test-secret-token")

    def test_reject_non_https_or_embedded_credentials(self):
        for bad in ("http://infra-doc.mailerblend.com", "ftp://infra-doc.mailerblend.com"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "https"):
                agent_env.validate_url(bad)

    def test_reject_embedded_credentials_without_echoing_them(self):
        for bad in ("https://user:pass@infra-doc.mailerblend.com", "https://u@infra-doc.mailerblend.com"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "credentials"):
                agent_env.validate_url(bad)

    def test_malformed_url_is_redacted_in_cli(self):
        sentinel = "synthetic-credential-sentinel"
        self.file.write_text(
            f"OUTLINE_URL=https://user:{sentinel}@example.test\uff20invalid\n"
            "OUTLINE_API_TOKEN=synthetic-test-token\n",
            encoding="utf-8",
        )
        result = subprocess.run(
            [sys.executable, str(agent_env.__file__), "check", "--file", str(self.file)],
            capture_output=True, text=True, check=False,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(sentinel, result.stdout + result.stderr)
        self.assertIn("valid HTTPS origin", result.stderr)

    def test_reject_url_path_query_and_fragment(self):
        for bad in ("https://infra-doc.mailerblend.com/home",
                    "https://infra-doc.mailerblend.com/a/b",
                    "https://infra-doc.mailerblend.com?x=1",
                    "https://infra-doc.mailerblend.com#frag"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                agent_env.validate_url(bad)

    def test_reject_invalid_ports(self):
        for bad in ("https://infra-doc.mailerblend.com:0",
                    "https://infra-doc.mailerblend.com:99999",
                    "https://infra-doc.mailerblend.com:abc"):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "port"):
                agent_env.validate_url(bad)

    def test_reject_invalid_hostnames(self):
        for bad in ("https://", "https://bad_host.example.com", "https://exa mple.com",
                    "https://-broken.example.com"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                agent_env.validate_url(bad)

    def test_normalize_origin_without_trailing_slash(self):
        self.assertEqual(agent_env.validate_url("https://infra-doc.mailerblend.com/"),
                         "https://infra-doc.mailerblend.com")
        self.assertEqual(agent_env.validate_url("https://192.168.1.76:8443/"),
                         "https://192.168.1.76:8443")

    def test_error_messages_never_echo_credentials(self):
        with self.assertRaises(ValueError) as caught:
            agent_env.validate_url("https://user:supersecret@infra-doc.mailerblend.com/home")
        self.assertNotIn("supersecret", str(caught.exception))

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