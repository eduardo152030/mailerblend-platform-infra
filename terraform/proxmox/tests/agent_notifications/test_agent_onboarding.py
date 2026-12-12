import importlib.machinery
import importlib.util
import io
import json
import os
import pathlib
import stat
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[2]
CLI_PATH = ROOT / "services/infra-pulpo/agent-notifications/agent-notify"
PROVISION_PATH = (
    ROOT / "services/infra-eva-assistant-bot/agent-notifications/provision-agent-key.py"
)


def load_module(name: str, path: pathlib.Path):
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


cli = load_module("agent_notify_cli", CLI_PATH)
provisioner = load_module("provision_agent_key", PROVISION_PATH)

URL = "https://infra-pulpo.example.test/webhook/agent-notifications/v1"
ENV_KEYS = {"AGENT_NOTIFY_URL", "AGENT_NOTIFY_TOKEN", "AGENT_NOTIFY_CONFIG_DIR"}


class AgentConfigResolutionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.config_dir = pathlib.Path(self.tmp.name)
        self._saved = {k: os.environ.get(k) for k in ENV_KEYS}
        self.addCleanup(self._restore_env)
        for key in ENV_KEYS:
            os.environ.pop(key, None)

    def _restore_env(self):
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value

    def write(self, name: str, content: str):
        (self.config_dir / name).write_text(content, encoding="utf-8")

    def test_per_agent_config_wins_over_mca_default(self):
        self.write("config.env", f"AGENT_NOTIFY_URL={URL}\nAGENT_NOTIFY_TOKEN=mca-token\n")
        self.write(
            "config.codex.env",
            f"# codex\nexport AGENT_NOTIFY_URL='{URL}'\nAGENT_NOTIFY_TOKEN=\"codex-token\"\n",
        )
        cfg = cli.load_agent_config("codex", self.config_dir)
        self.assertEqual("codex-token", cfg["AGENT_NOTIFY_TOKEN"])

    def test_unbound_mca_default_is_never_borrowed_by_codex(self):
        self.write("config.env", f"AGENT_NOTIFY_URL={URL}\nAGENT_NOTIFY_TOKEN=mca-token\n")
        self.assertEqual({}, cli.load_agent_config("codex", self.config_dir))
        self.assertEqual("mca-token", cli.load_agent_config("mac-ai", self.config_dir)["AGENT_NOTIFY_TOKEN"])

    def test_explicit_agent_binding_on_config_env(self):
        self.write(
            "config.env",
            f"AGENT_NOTIFY_URL={URL}\nAGENT_NOTIFY_TOKEN=codex-token\nAGENT_NOTIFY_AGENT=codex\n",
        )
        self.assertEqual("codex-token", cli.load_agent_config("codex", self.config_dir)["AGENT_NOTIFY_TOKEN"])
        self.assertEqual({}, cli.load_agent_config("kimi", self.config_dir))

    def test_mismatched_binding_and_invalid_ids_fail_closed(self):
        self.write("config.codex.env", "AGENT_NOTIFY_TOKEN=kimi-token\nAGENT_NOTIFY_AGENT=kimi\n")
        with self.assertRaises(ValueError):
            cli.load_agent_config("codex", self.config_dir)
        for bad in ("../codex", "Codex", "a", "codex/evil"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                cli.load_agent_config(bad, self.config_dir)

    def test_main_uses_per_agent_file_and_env_overrides_it(self):
        self.write("config.env", f"AGENT_NOTIFY_URL={URL}\nAGENT_NOTIFY_TOKEN=mca-token\n")
        self.write(
            "config.codex.env",
            f"AGENT_NOTIFY_URL={URL}\nAGENT_NOTIFY_TOKEN=codex-token\nAGENT_NOTIFY_AGENT=codex\n",
        )
        argv = [
            "agent-notify", "--agent", "codex", "--config-dir", str(self.config_dir),
            "--status-id", "11111111-1111-4111-8111-111111111111",
        ]
        with patch.object(sys, "argv", argv), patch.object(cli, "post_retry", return_value={"ok": True}) as mocked, redirect_stdout(io.StringIO()):
            self.assertEqual(0, cli.main())
            self.assertEqual("codex-token", mocked.call_args.args[1])
        os.environ["AGENT_NOTIFY_TOKEN"] = "explicit-env-token"
        with patch.object(sys, "argv", argv), patch.object(cli, "post_retry", return_value={"ok": True}) as mocked, redirect_stdout(io.StringIO()):
            self.assertEqual(0, cli.main())
            self.assertEqual("explicit-env-token", mocked.call_args.args[1])

    def test_main_without_codex_config_fails_instead_of_using_mca(self):
        self.write("config.env", f"AGENT_NOTIFY_URL={URL}\nAGENT_NOTIFY_TOKEN=mca-token\n")
        argv = ["agent-notify", "--agent", "codex", "--config-dir", str(self.config_dir), "--status-id", "x"]
        with patch.object(sys, "argv", argv), patch.object(cli, "post_retry") as mocked, redirect_stdout(io.StringIO()):
            self.assertEqual(2, cli.main())
            mocked.assert_not_called()

    def test_explicit_env_overrides_bypass_malformed_config_file(self):
        self.write("config.codex.env", "not-a-valid-dotenv-line\nAGENT_NOTIFY_AGENT=kimi\n")
        os.environ["AGENT_NOTIFY_URL"] = URL
        os.environ["AGENT_NOTIFY_TOKEN"] = "ci-token"
        argv = ["agent-notify", "--agent", "codex", "--config-dir", str(self.config_dir), "--status-id", "x"]
        with patch.object(sys, "argv", argv), patch.object(cli, "post_retry", return_value={"ok": True}) as mocked, redirect_stdout(io.StringIO()):
            self.assertEqual(0, cli.main())
            self.assertEqual("ci-token", mocked.call_args.args[1])
        with patch.object(sys, "argv", ["agent-notify", "--agent", "../evil", "--status-id", "x"]), redirect_stdout(io.StringIO()):
            self.assertEqual(2, cli.main())



class ProvisionAgentKeyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = pathlib.Path(self.tmp.name)
        self.env = self.dir / ".env"
        self.secrets = self.dir / ".agent-notifications.secrets"
        self.original_keys = {"cline": "legacy-secret", "kimi": "kimi-secret", "mac-ai": "mca-secret"}
        self.original_env = (
            "# EVA production config\nPOSTGRES_DB=eva\n"
            f"AGENT_NOTIFICATIONS_AGENT_KEYS={json.dumps(self.original_keys)}\n"
            "AGENT_NOTIFICATIONS_ENABLED=true\n"
        )
        self.env.write_text(self.original_env, encoding="utf-8")
        os.chmod(self.env, 0o644)
        self.secrets.write_text("AGENT_NOTIFICATIONS_KIMI_KEY=kimi-secret\n", encoding="utf-8")

    def read_keys(self):
        values = provisioner.parse_env_lines(self.env.read_text(encoding="utf-8"))
        return json.loads(values["AGENT_NOTIFICATIONS_AGENT_KEYS"])

    def test_dry_run_does_not_touch_env(self):
        results, issued = provisioner.provision(self.env, ["codex"], apply=False)
        self.assertEqual("would_create", results[0]["status"])
        self.assertEqual({}, issued)
        self.assertEqual(self.original_env, self.env.read_text(encoding="utf-8"))
        self.assertEqual([], list(self.dir.glob(".env.bak.*")))
        self.assertFalse((self.dir / ".env.agent-keys.lock").exists(), "dry-run must not create lock files")

    def test_apply_preserves_existing_keys_and_syncs_secrets_atomically(self):
        results, issued = provisioner.provision(
            self.env, ["codex"], apply=True, secrets_path=self.secrets
        )
        self.assertEqual("created", results[0]["status"])
        self.assertEqual(0o600, stat.S_IMODE(self.env.stat().st_mode))
        self.assertEqual(0o600, stat.S_IMODE(self.secrets.stat().st_mode))
        backup = pathlib.Path(results[0]["backup"])
        self.assertTrue(backup.is_file())
        self.assertEqual(0o600, stat.S_IMODE(backup.stat().st_mode))
        self.assertEqual(self.original_env, backup.read_text(encoding="utf-8"))
        keys = self.read_keys()
        for agent, token in self.original_keys.items():
            self.assertEqual(token, keys[agent])
        self.assertIn("AGENT_NOTIFICATIONS_CODEX_KEY=" + keys["codex"], self.secrets.read_text())
        self.assertNotIn(keys["codex"], json.dumps(results))

    def test_second_apply_is_idempotent_and_rotate_only_changes_codex(self):
        first, _ = provisioner.provision(self.env, ["codex"], apply=True)
        backups = list(self.dir.glob(".env.bak.*"))
        second, issued_again = provisioner.provision(self.env, ["codex"], apply=True)
        self.assertEqual("existing", second[0]["status"])
        self.assertEqual(first[0]["key_sha256_16"], second[0]["key_sha256_16"])
        self.assertEqual(self.read_keys()["codex"], issued_again["codex"])
        self.assertEqual(backups, list(self.dir.glob(".env.bak.*")))
        rotated, _ = provisioner.provision(self.env, ["codex"], apply=True, rotate=True)
        self.assertEqual("rotated", rotated[0]["status"])
        self.assertNotEqual(first[0]["key_sha256_16"], rotated[0]["key_sha256_16"])
        updated = self.env.read_text(encoding="utf-8")
        self.assertIn("# EVA production config\n", updated)
        self.assertIn("POSTGRES_DB=eva\n", updated)
        self.assertEqual("kimi-secret", self.read_keys()["kimi"])

    def test_cli_emit_client_config_separates_stdout_payload_and_stderr_summary(self):
        out, err = io.StringIO(), io.StringIO()
        argv = [
            "provision-agent-key.py", "--agent", "codex", "--env-file", str(self.env),
            "--apply", "--emit-client-config", "codex",
        ]
        with patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(0, provisioner.main())
        payload = out.getvalue()
        summary = json.loads(err.getvalue())
        token = self.read_keys()["codex"]
        self.assertIn(f"AGENT_NOTIFY_TOKEN={token}\n", payload)
        self.assertIn("AGENT_NOTIFY_AGENT=codex\n", payload)
        self.assertNotIn(token, json.dumps(summary))
        self.assertNotIn("AGENT_NOTIFY_TOKEN", err.getvalue())

    def test_cli_rejects_emit_with_multiple_agents(self):
        argv = [
            "provision-agent-key.py", "--agent", "codex", "--agent", "kimi",
            "--env-file", str(self.env), "--apply", "--emit-client-config", "codex",
        ]
        with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()):
            self.assertEqual(2, provisioner.main())

    def test_write_client_config_requires_apply_before_touching_disk(self):
        target = self.dir / "client.env"
        argv = ["provision-agent-key.py", "--agent", "kimi", "--env-file", str(self.env), "--write-client-config", str(target)]
        with patch.object(sys, "argv", argv), redirect_stdout(io.StringIO()):
            self.assertEqual(2, provisioner.main())
        self.assertFalse(target.exists())

    def test_retry_resyncs_stale_secrets_file_and_rejects_ambiguous_names(self):
        provisioner.provision(self.env, ["codex"], apply=True)
        self.secrets.write_text("AGENT_NOTIFICATIONS_CODEX_KEY=stale\n", encoding="utf-8")
        results, _ = provisioner.provision(self.env, ["codex"], apply=True, secrets_path=self.secrets)
        self.assertEqual("true", results[0]["secrets_synced"])
        expected = self.read_keys()["codex"]
        self.assertIn(f"AGENT_NOTIFICATIONS_CODEX_KEY={expected}\n", self.secrets.read_text())
        self.assertEqual("AGENT_NOTIFICATIONS_QA_BOT_KEY", provisioner.secret_var_name("qa-bot"))
        for ambiguous in ("qa.bot", "qa_bot"):
            with self.subTest(ambiguous=ambiguous), self.assertRaises(ValueError):
                provisioner.secret_var_name(ambiguous)

    def test_concurrent_provisioning_preserves_all_agents(self):
        from concurrent.futures import ThreadPoolExecutor
        agents = [f"agent-{i}" for i in range(8)]
        with ThreadPoolExecutor(max_workers=8) as pool:
            outcomes = list(pool.map(lambda a: provisioner.provision(self.env, [a], apply=True), agents))
        self.assertTrue(all(out[0][0]["status"] == "created" for out in outcomes))
        keys = self.read_keys()
        for agent, token in self.original_keys.items():
            self.assertEqual(token, keys[agent])
        for agent in agents:
            self.assertIn(agent, keys)
        lock = self.dir / ".env.agent-keys.lock"
        self.assertEqual(0o600, stat.S_IMODE(lock.stat().st_mode))

    def test_surgical_rollback_preserves_other_agents_and_cleans_secrets(self):
        first, _ = provisioner.provision(self.env, ["codex", "kimi"], apply=True, rotate=True, secrets_path=self.secrets)
        backup = pathlib.Path(first[0]["backup"])
        provisioner.provision(self.env, ["codex", "opencode"], apply=True, secrets_path=self.secrets)
        rotated_kimi, _ = provisioner.provision(self.env, ["kimi"], apply=True, rotate=True, secrets_path=self.secrets)
        provisioner.provision(self.env, ["codex"], apply=True, restore_backup=backup, secrets_path=self.secrets)
        keys = self.read_keys()
        self.assertNotIn("codex", keys)
        self.assertIn("opencode", keys)
        self.assertNotEqual(self.original_keys["kimi"], keys["kimi"])
        self.assertNotIn("AGENT_NOTIFICATIONS_CODEX_KEY=", self.secrets.read_text())
        restored, _ = provisioner.provision(self.env, ["kimi"], apply=True, restore_backup=backup, secrets_path=self.secrets)
        self.assertEqual("restored", restored[0]["status"])
        self.assertEqual(rotated_kimi[0]["key_sha256_16"] != restored[0]["key_sha256_16"], True)
        self.assertIn("opencode", self.read_keys())

    def test_summary_file_matches_emitted_client_token(self):
        summary = self.dir / "summary.json"
        out, err = io.StringIO(), io.StringIO()
        argv = [
            "provision-agent-key.py", "--agent", "codex", "--env-file", str(self.env),
            "--summary-file", str(summary), "--apply", "--emit-client-config", "codex",
        ]
        with patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(0, provisioner.main())
        payload = out.getvalue()
        token = dict(l.split("=", 1) for l in payload.splitlines() if "=" in l)["AGENT_NOTIFY_TOKEN"]
        saved = json.loads(summary.read_text())
        self.assertEqual(provisioner.fingerprint(token), saved["agents"][0]["key_sha256_16"])
        self.assertNotIn(token, summary.read_text())
        self.assertNotIn("AGENT_NOTIFY_TOKEN", err.getvalue())


if __name__ == "__main__":
    unittest.main()
