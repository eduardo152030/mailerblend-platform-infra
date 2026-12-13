"""Mocked regression tests for CT640 setup-secrets.sh and setup-auth.sh (#329)."""
import os
import re
import shutil
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVICE = ROOT / "services" / "infra-agent-memory"


class SetupAuthHardeningTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.work = base / "opt"
        self.secrets = base / "secrets"
        self.work.mkdir()
        self.secrets.mkdir(mode=0o700)
        for name in ("setup-secrets.sh", "setup-auth.sh", "preflight.sh", "compose.yml", "config.toml.example"):
            src = SERVICE / name
            if src.exists():
                shutil.copy2(src, self.work / name)
        (self.work / "preflight.sh").write_text("check_secrets() { :; }\n")
        bin_dir = base / "bin"
        bin_dir.mkdir()
        docker = bin_dir / "docker"
        docker.write_text("""#!/usr/bin/env bash
if [[ "$1" == "run" ]]; then
  [[ "${MOCK_DOCKER_RUN_FAIL:-0}" == "1" ]] && exit 1
  echo "root-token-generated"
  exit 0
fi
sub="$*"
case "$sub" in
  *"project access"*) exit 0 ;;
  *"user list"*) echo '[{"username":"admin"},{"username":"agent-codex"},{"username":"agent-kimi"},{"username":"agent-mca"}]' ;;
  *"api-key list"*)
    if [[ -n "${MOCK_EXISTING_SERVER_KEY:-}" ]]; then
      echo "[{\\"username\\":\\"agent-${MOCK_EXISTING_SERVER_KEY}\\",\\"label\\":\\"${MOCK_EXISTING_SERVER_KEY}\\"}]"
    else echo '[]'; fi ;;
  *"api-key add"*)
    [[ "${MOCK_KEY_ADD_FAIL:-}" != "" && "$sub" == *"--username agent-${MOCK_KEY_ADD_FAIL} "* ]] && exit 1
    [[ "${MOCK_EMPTY_KEY:-}" != "" && "$sub" == *"--username agent-${MOCK_EMPTY_KEY} "* ]] && exit 0
    echo "aim_test_secret_key_value" ;;
  *"user grant"*) exit 0 ;;
esac
exit 0
""")
        docker.chmod(0o755)
        jq = bin_dir / "jq"
        jq.write_text("""#!/usr/bin/env python3
import json, sys
args = sys.argv[1:]
pairs = {args[i+1]: args[i+2] for i in range(len(args)-2) if args[i] == "--arg"}
data = json.load(sys.stdin)
match = any(x.get("username") == pairs.get("u") and (not pairs.get("l") or x.get("label") == pairs["l"]) for x in data)
sys.exit(0 if match else 1)
""")
        jq.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{bin_dir}:{os.environ['PATH']}",
            "INFRA_AGENT_MEMORY_SECRETS_DIR": str(self.secrets),
        }

    def run_sh(self, script):
        return subprocess.run(
            ["sh", str(self.work / script)], cwd=self.work, env=self.env,
            capture_output=True, text=True,
        )

    def test_secrets_config_is_0600_and_failed_docker_leaves_no_empty_token(self):
        self.env["MOCK_DOCKER_RUN_FAIL"] = "1"
        failed = self.run_sh("setup-secrets.sh")
        self.assertNotEqual(failed.returncode, 0)
        self.assertFalse((self.secrets / "auth_token").exists())
        cfg = self.work / "config.toml"
        self.assertEqual(stat.S_IMODE(cfg.stat().st_mode), 0o600)
        self.assertIn("token_pepper = \"", cfg.read_text())
        del self.env["MOCK_DOCKER_RUN_FAIL"]
        ok = self.run_sh("setup-secrets.sh")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual((self.secrets / "auth_token").read_text().strip(), "root-token-generated")

    def test_failed_or_empty_key_issuance_leaves_no_empty_file(self):
        self.assertEqual(self.run_sh("setup-secrets.sh").returncode, 0)
        for mode in ("MOCK_KEY_ADD_FAIL", "MOCK_EMPTY_KEY"):
            self.env[mode] = "codex"
            res = self.run_sh("setup-auth.sh")
            self.assertNotEqual(res.returncode, 0)
            self.assertFalse((self.secrets / "agent-codex.key").exists(), mode)
            self.assertFalse(list(self.secrets.glob(".agent-*")), "temp key leaked")
            del self.env[mode]

    def test_remote_existing_key_without_local_file_fails_closed(self):
        self.assertEqual(self.run_sh("setup-secrets.sh").returncode, 0)
        self.env["MOCK_EXISTING_SERVER_KEY"] = "codex"
        res = self.run_sh("setup-auth.sh")
        self.assertEqual(res.returncode, 4, res.stderr)
        self.assertIn("Refusing to skip or silently rotate", res.stderr)
        self.assertFalse((self.secrets / "agent-codex.key").exists())

    def test_happy_path_writes_0600_keys_for_all_agents(self):
        self.assertEqual(self.run_sh("setup-secrets.sh").returncode, 0)
        res = self.run_sh("setup-auth.sh")
        self.assertEqual(res.returncode, 0, res.stderr)
        for agent in ("codex", "kimi", "mca"):
            key = self.secrets / f"agent-{agent}.key"
            self.assertEqual(stat.S_IMODE(key.stat().st_mode), 0o600)
            self.assertTrue(key.read_text().startswith("aim_"))

    def test_deploy_installs_config_toml_with_0600_not_0644(self):
        deploy = (SERVICE / "deploy.sh").read_text()
        # No install of config.toml with world-readable mode.
        self.assertNotRegex(deploy, r"install\s+-m\s+6[0-3]4\s+\S*config\.toml")
        # The bootstrap install must use 0600.
        self.assertRegex(deploy, r"install\s+-m\s+600\s+\./config\.toml\.example\s+\./config\.toml")
        # An existing config.toml is re-tightened to 0600.
        self.assertIn("chmod 600 ./config.toml", deploy)

    def test_secret_scripts_set_umask_077_before_temp_creation(self):
        for name in ("setup-secrets.sh", "setup-auth.sh"):
            text = (SERVICE / name).read_text()
            umask_pos = text.find("umask 077")
            mktemp_pos = text.find("mktemp")
            self.assertGreaterEqual(umask_pos, 0, f"{name}: missing umask 077")
            self.assertGreaterEqual(mktemp_pos, 0, f"{name}: missing mktemp")
            self.assertLess(umask_pos, mktemp_pos, f"{name}: umask must precede mktemp")

    def test_second_run_preserves_existing_secrets(self):
        self.assertEqual(self.run_sh("setup-secrets.sh").returncode, 0)
        self.assertEqual(self.run_sh("setup-auth.sh").returncode, 0)
        pepper_before = (self.secrets / "token_pepper").read_text()
        token_before = (self.secrets / "auth_token").read_text()
        keys_before = {a: (self.secrets / f"agent-{a}.key").read_text() for a in ("codex", "kimi", "mca")}
        cfg_before = (self.work / "config.toml").read_text()

        self.assertEqual(self.run_sh("setup-secrets.sh").returncode, 0)
        self.assertEqual(self.run_sh("setup-auth.sh").returncode, 0)

        self.assertEqual((self.secrets / "token_pepper").read_text(), pepper_before)
        self.assertEqual((self.secrets / "auth_token").read_text(), token_before)
        for a in ("codex", "kimi", "mca"):
            self.assertEqual((self.secrets / f"agent-{a}.key").read_text(), keys_before[a])
        self.assertEqual((self.work / "config.toml").read_text(), cfg_before)


if __name__ == "__main__":
    unittest.main()
