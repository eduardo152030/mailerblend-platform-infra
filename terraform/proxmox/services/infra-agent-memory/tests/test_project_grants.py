"""Unit tests for declarative CT640 ai-memory project grants."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "lib"))

import ai_memory_grants as grants  # noqa: E402


def load_cli_module():
    path = ROOT / "bin" / "memory-grants"
    loader = importlib.machinery.SourceFileLoader("memory_grants_cli", str(path))
    spec = importlib.util.spec_from_loader("memory_grants_cli", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


cli = load_cli_module()


def valid_manifest() -> dict:
    return {
        "version": 1,
        "projects": [
            {
                "workspace": "mailerblend",
                "project": "linkedin-sourcing",
                "grants": {"codex": "write", "kimi": "write"},
            }
        ],
    }


class TestManifestValidation(unittest.TestCase):
    def test_repo_manifest_is_valid_and_grants_codex_linkedin_write(self):
        specs = grants.load_manifest(ROOT / "project-grants.json")
        by_scope = {s.scope: s for s in specs}
        self.assertEqual(by_scope["mailerblend/linkedin-sourcing"].grants["codex"], "write")
        self.assertEqual(by_scope["mailerblend/linkedin-sourcing"].grants["kimi"], "write")
        self.assertEqual(by_scope["mailerblend/linkedin-sourcing"].grants["mca"], "write")
        self.assertGreaterEqual(len(specs), 8)

    def test_agent_prefix_and_reserved_names(self):
        self.assertEqual(grants.normalize_agent("agent-codex"), "codex")
        with self.assertRaises(grants.ManifestError):
            grants.normalize_agent("root")
        with self.assertRaises(grants.ManifestError):
            grants.normalize_agent("agent-admin")

    def test_rejects_shell_injection_and_bad_levels(self):
        bad = valid_manifest()
        bad["projects"][0]["project"] = "linkedin; rm -rf /"
        with self.assertRaises(grants.ManifestError):
            grants.parse_manifest(bad)

        bad_level = valid_manifest()
        bad_level["projects"][0]["grants"]["codex"] = "admin"
        with self.assertRaises(grants.ManifestError):
            grants.parse_manifest(bad_level)

        bad_version = valid_manifest()
        bad_version["version"] = 2
        with self.assertRaises(grants.ManifestError):
            grants.parse_manifest(bad_version)

    def test_rejects_duplicate_scopes(self):
        dup = valid_manifest()
        dup["projects"].append(dup["projects"][0])
        with self.assertRaises(grants.ManifestError):
            grants.parse_manifest(dup)

    def test_filter_specs_by_project_and_agent(self):
        specs = grants.parse_manifest(valid_manifest())
        filtered = grants.filter_specs(specs, projects=["mailerblend/linkedin-sourcing"], agents=["codex"])
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].grants, {"codex": "write"})
        with self.assertRaises(grants.ManifestError):
            grants.filter_specs(specs, projects=["missing"])


class TestPlanComputation(unittest.TestCase):
    def test_detects_codex_grant_drift_then_converges(self):
        specs = grants.parse_manifest(valid_manifest())
        users = {"admin", "agent-kimi"}
        state = {("mailerblend", "linkedin-sourcing"): {"agent-kimi": "write"}}
        plan = grants.compute_plan(specs, users, state)
        self.assertFalse(plan.converged)
        rendered = [a.render() for a in plan.actions]
        self.assertIn(
            "+ user grant --user agent-codex --workspace mailerblend --project linkedin-sourcing --level write",
            rendered,
        )
        state[("mailerblend", "linkedin-sourcing")]["agent-codex"] = "write"
        converged = grants.compute_plan(specs, users | {"agent-codex"}, state)
        self.assertTrue(converged.converged)

    def test_missing_project_and_user_are_planned_once(self):
        specs = grants.parse_manifest(valid_manifest())
        plan = grants.compute_plan(specs, {"admin"}, {("mailerblend", "linkedin-sourcing"): None})
        kinds = [a.kind for a in plan.actions]
        self.assertEqual(kinds.count("ensure_project"), 1)
        self.assertEqual(kinds.count("create_user"), 2)
        self.assertEqual(kinds.count("grant"), 2)

    def test_write_grant_is_never_downgraded_to_read(self):
        specs = grants.parse_manifest(valid_manifest())
        state = {("mailerblend", "linkedin-sourcing"): {"agent-codex": "write", "agent-kimi": "read"}}
        # codex wants write (satisfied); kimi wants write but currently has read -> upgrade
        plan = grants.compute_plan(specs, {"agent-codex", "agent-kimi"}, state, {("mailerblend", "linkedin-sourcing"): "restricted"})
        self.assertEqual([a.agent for a in plan.actions], ["kimi"])

        # When manifest only requires read, an existing write grant must NOT be downgraded.
        specs_read = [grants.ProjectGrantSpec("mailerblend", "linkedin-sourcing", {"codex": "read"})]
        plan_no_downgrade = grants.compute_plan(
            specs_read, {"agent-codex"}, {("mailerblend", "linkedin-sourcing"): {"agent-codex": "write"}},
            {("mailerblend", "linkedin-sourcing"): "restricted"},
        )
        self.assertTrue(plan_no_downgrade.converged)

    def test_open_project_and_partial_creation_are_restricted(self):
        specs = [grants.ProjectGrantSpec("mailerblend", "linkedin-sourcing", {"codex": "read"})]
        key = ("mailerblend", "linkedin-sourcing")
        plan = grants.compute_plan(
            specs, {"agent-codex"}, {key: {"agent-codex": "read"}}, {key: "open"}
        )
        self.assertEqual([a.kind for a in plan.actions], ["restrict_project"])
        converged = grants.compute_plan(
            specs, {"agent-codex"}, {key: {"agent-codex": "read"}}, {key: "restricted"}
        )
        self.assertTrue(converged.converged)

    def test_unlisted_existing_grants_are_never_revoked(self):
        specs = grants.parse_manifest(valid_manifest())
        state = {
            ("mailerblend", "linkedin-sourcing"): {
                "agent-codex": "write",
                "agent-kimi": "write",
                "agent-legacy": "write",
            }
        }
        plan = grants.compute_plan(specs, {"agent-codex", "agent-kimi", "agent-legacy"}, state)
        self.assertTrue(plan.converged)

    def test_parse_project_grants_handles_empty_and_rows(self):
        self.assertEqual(grants.parse_project_grants(""), {})
        raw = json.dumps([{"username": "agent-codex", "level": "write"}])
        self.assertEqual(grants.parse_project_grants(raw), {"agent-codex": "write"})


class TestRunnerAndCli(unittest.TestCase):
    def test_strict_ssh_command_and_secret_sanitization(self):
        runner = cli.AiMemoryRunner(ssh_host="infra-agent-memory")
        proc = subprocess.CompletedProcess(args=[], returncode=0, stdout="[]", stderr="")
        with mock.patch.object(cli.subprocess, "run", return_value=proc) as run_mock:
            runner.run(["user", "list", "--json"])
        cmd = run_mock.call_args.args[0]
        self.assertEqual(cmd[0], "ssh")
        self.assertIn("StrictHostKeyChecking=yes", cmd)
        self.assertIn("BatchMode=yes", cmd)
        self.assertTrue(any("UserKnownHostsFile=" in part for part in cmd))
        self.assertEqual(cli.sanitize("bad aim_abcdef123"), "bad aim_[REDACTED]")

    def test_remote_script_passes_token_by_env_name_never_in_argv(self):
        runner = cli.AiMemoryRunner(ssh_host="infra-agent-memory")
        script = runner._remote_shell_script()
        self.assertIn("export AI_MEMORY_AUTH_TOKEN=", script)
        self.assertIn("-e AI_MEMORY_AUTH_TOKEN ", script)
        self.assertNotIn("AI_MEMORY_AUTH_TOKEN=$TOKEN", script)
        self.assertNotIn("AI_MEMORY_AUTH_TOKEN=aim_", script)
        proc = subprocess.CompletedProcess(args=[], returncode=0, stdout="[]", stderr="")
        with mock.patch.object(cli.subprocess, "run", return_value=proc) as run_mock:
            runner.run(["user", "list", "--json"])
        remote_cmd = run_mock.call_args.args[0][-1]
        self.assertNotIn("aim_", remote_cmd)

    def test_volume_name_argument_propagated_to_runner(self):
        captured: list[str] = []

        def fake_run(cmd, **kwargs):
            captured.append(cmd[-1] if isinstance(cmd, list) else str(cmd))
            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="[]", stderr="")

        with mock.patch.object(cli.subprocess, "run", side_effect=fake_run):
            runner = cli.AiMemoryRunner(ssh_host="infra-agent-memory", volume_name="custom-mem-vol")
            runner.fetch_project_access_modes()
        self.assertIn("docker volume inspect custom-mem-vol", captured[0])
        self.assertIn("mode=ro", captured[0])

    def test_partial_project_creation_failure_recovers_with_restrict(self):
        spec = grants.ProjectGrantSpec("mailerblend", "new-proj", {"codex": "read"})
        key = ("mailerblend", "new-proj")
        users = {"agent-codex"}
        grants_state = {key: None}
        modes_state = {key: None}

        def flaky_apply(self, action):
            if action.kind == "ensure_project":
                # Marker page created the project as open, then restriction failed.
                grants_state[key] = {}
                modes_state[key] = "open"
                raise RuntimeError("simulated interruption before restrict")

        with mock.patch.object(cli.AiMemoryRunner, "apply_action", flaky_apply):
            with self.assertRaises(RuntimeError):
                cli.AiMemoryRunner().apply_action(grants.Action(kind="ensure_project", workspace="mailerblend", project="new-proj"))
        recovery = grants.compute_plan([spec], users, grants_state, modes_state)
        self.assertEqual([a.kind for a in recovery.actions], ["restrict_project", "grant"])

    def test_cli_check_exit_codes_and_json_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "grants.json"
            manifest.write_text(json.dumps(valid_manifest()), encoding="utf-8")
            with mock.patch.object(cli.AiMemoryRunner, "fetch_users", return_value={"admin", "agent-kimi"}), \
                 mock.patch.object(cli.AiMemoryRunner, "fetch_project_grants", return_value={"agent-kimi": "write"}), \
                 mock.patch.object(cli.AiMemoryRunner, "fetch_project_access_modes", return_value={("mailerblend", "linkedin-sourcing"): "restricted"}):
                self.assertEqual(cli.main(["--manifest", str(manifest), "--check"]), 1)

            with mock.patch.object(cli.AiMemoryRunner, "fetch_users", return_value={"admin", "agent-kimi", "agent-codex"}), \
                 mock.patch.object(cli.AiMemoryRunner, "fetch_project_grants", return_value={"agent-kimi": "write", "agent-codex": "write"}), \
                 mock.patch.object(cli.AiMemoryRunner, "fetch_project_access_modes", return_value={("mailerblend", "linkedin-sourcing"): "restricted"}):
                self.assertEqual(cli.main(["--manifest", str(manifest), "--check", "--json"]), 0)

    def test_cli_apply_is_idempotent_and_creates_new_agent(self):
        with tempfile.TemporaryDirectory() as tmp:
            manifest = Path(tmp) / "grants.json"
            manifest.write_text(json.dumps(valid_manifest()), encoding="utf-8")
            users = {"admin", "agent-kimi"}
            scopes = {("mailerblend", "linkedin-sourcing"): {"agent-kimi": "write"}}
            applied: list[str] = []

            def fake_apply(self, action):
                applied.append(action.render())
                if action.kind == "create_user":
                    users.add(f"agent-{action.agent}")
                elif action.kind == "grant":
                    scopes[(action.workspace, action.project)][f"agent-{action.agent}"] = action.level

            with mock.patch.object(cli.AiMemoryRunner, "fetch_users", side_effect=lambda: set(users)), \
                 mock.patch.object(cli.AiMemoryRunner, "fetch_project_grants", side_effect=lambda ws, p: dict(scopes[(ws, p)])), \
                 mock.patch.object(cli.AiMemoryRunner, "fetch_project_access_modes", return_value={("mailerblend", "linkedin-sourcing"): "restricted"}), \
                 mock.patch.object(cli.AiMemoryRunner, "apply_action", fake_apply):
                self.assertEqual(cli.main(["--manifest", str(manifest), "--apply"]), 0)
                self.assertEqual(len(applied), 2)
                applied.clear()
                self.assertEqual(cli.main(["--manifest", str(manifest), "--apply"]), 0)
                self.assertEqual(applied, [])


if __name__ == "__main__":
    unittest.main()
