import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
AGENT_NOTIFY_DIR = ROOT / "services/infra-pulpo/agent-notifications"


def load_module(name, filename):
    spec = importlib.util.spec_from_file_location(name, AGENT_NOTIFY_DIR / filename)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


handoff_pack = load_module("handoff_pack", "handoff-pack.py")
intent_module = load_module("agent_intent_for_handoff", "intent.py")


class DeterministicHandoffPackTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.repo = pathlib.Path(self.temp.name) / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "Test")
        (self.repo / "tracked.txt").write_text("base\n")
        self.git("add", "tracked.txt")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD")
        (self.repo / "tracked.txt").write_text("updated\n")
        self.git("commit", "-qam", "update tracked")
        self.head = self.git("rev-parse", "HEAD")
        self.plan = pathlib.Path(self.temp.name) / "plan.md"
        intent_module.write_intent(self.plan, {
            "requested": True,
            "events": ["PR_CREATED", "TASK_COMPLETED", "TASK_BLOCKED"],
            "detail": "summary",
            "current_agent": "kimi",
            "status": "IN_PROGRESS",
            "project": "mailerblend-platform-infra",
            "task_id": "issue-364",
        })

    def git(self, *args):
        return subprocess.run(
            ["git", "-C", str(self.repo), *args],
            check=True, capture_output=True, text=True,
        ).stdout.strip()

    def test_pack_is_deterministic_in_size_and_uses_zero_commercial_calls(self):
        pack = handoff_pack.build_pack(self.repo, self.base, self.head, self.plan, max_lines=30)
        self.assertEqual(pack["head_sha"], self.head)
        self.assertEqual(pack["base_sha"], self.base)
        self.assertEqual(pack["commits"], [f"{self.head[:7]} update tracked"])
        self.assertEqual(pack["notification_intent"]["task_id"], "issue-364")
        self.assertEqual(pack["notification_intent"]["pending_events"], ["PR_CREATED"])
        intent_module.complete_intent(self.plan, "COMPLETED", "2026-12-13T16:00:00+00:00")
        completed = handoff_pack.build_pack(self.repo, self.base, self.head, self.plan, max_lines=30)
        self.assertEqual(completed["notification_intent"]["pending_events"], ["PR_CREATED", "TASK_COMPLETED"])
        self.assertEqual(pack["metrics"]["commercial_llm_calls"], 0)
        self.assertIsNone(pack["metrics"]["provider_billing_tokens"])
        self.assertLess(pack["metrics"]["pack_bytes"], 16_384)
        self.assertGreater(pack["metrics"]["estimated_tokens_bytes_div_4"], 0)

    def test_context_reduction_vs_full_transcript_is_measured_without_billing_claims(self):
        pack = handoff_pack.build_pack(self.repo, self.base, self.head, self.plan, max_lines=30)
        # Representative verbose agent transcript (200 tool/read lines) vs structured pack.
        transcript = "\n".join(f"tool_read output line {i}: " + "x" * 200 for i in range(500))
        pack_bytes = pack["metrics"]["pack_bytes"]
        reduction_pct = round((1 - pack_bytes / len(transcript.encode("utf-8"))) * 100, 2)
        self.assertLess(pack_bytes, len(transcript.encode("utf-8")) * 0.05)
        self.assertGreater(reduction_pct, 95.0)

    def test_pack_enforces_16kib_cap_with_long_commit_and_path_lines(self):
        for i in range(60):
            long_name = f"dir_{i}/" + "a" * 180 + f"_{i}.txt"
            (self.repo / long_name).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / long_name).write_text("x" * 50)
            self.git("add", long_name)
            self.git("commit", "-qm", f"commit {i} " + "M" * 500)
        pack = handoff_pack.build_pack(self.repo, self.base, "HEAD", self.plan, max_lines=50)
        self.assertTrue(pack["truncated"])
        self.assertLessEqual(pack["metrics"]["pack_bytes"], 16_384)
        self.assertLessEqual(len(json.dumps(pack).encode("utf-8")), 16_384)

    def test_cli_output_is_valid_json(self):
        proc = subprocess.run(
            ["python3", str(AGENT_NOTIFY_DIR / "handoff-pack.py"),
             "--repo", str(self.repo), "--base", self.base, "--plan", str(self.plan)],
            check=True, capture_output=True, text=True,
        )
        data = json.loads(proc.stdout)
        self.assertEqual(data["metrics"]["commercial_llm_calls"], 0)


if __name__ == "__main__":
    unittest.main()
