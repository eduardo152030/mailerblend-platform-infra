import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("agent_intent", ROOT / "services/infra-pulpo/agent-notifications/intent.py")
intent_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(intent_module)


class PersistentIntentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.temp.name) / "plan.md"
        self.intent = {
            "requested": True, "events": ["TASK_COMPLETED", "TASK_FAILED", "TASK_BLOCKED"],
            "detail": "summary", "current_agent": "cline", "status": "IN_PROGRESS",
            "acceptance_required": True,
            "periodic": {"enabled": True, "interval_seconds": 3600, "next_due_at": "2026-12-07T20:00:00+00:00"},
        }
        intent_module.write_intent(self.path, self.intent)

    def tearDown(self):
        self.temp.cleanup()

    def test_restart_recovers_obligation_from_plan(self):
        loaded = intent_module.load_intent(self.path)
        self.assertTrue(loaded["acceptance_required"])
        self.assertEqual(["TASK_COMPLETED", "TASK_FAILED", "TASK_BLOCKED"], loaded["events"])

    def test_compaction_and_agent_handoff_preserve_intent(self):
        intent_module.compact_plan(self.path)
        intent_module.handoff_intent(self.path, "codex", "2026-12-07T21:00:00+00:00")
        intent_module.compact_plan(self.path)
        loaded = intent_module.load_intent(self.path)
        self.assertEqual("codex", loaded["current_agent"])
        self.assertEqual("cline", loaded["handoffs"][0]["from"])

    def test_result_events_wait_for_actual_terminal_result(self):
        self.assertFalse(intent_module.should_notify(self.intent, "TASK_STARTED"))
        self.assertFalse(intent_module.should_notify(self.intent, "TASK_PROGRESS"))
        for event in ("TASK_COMPLETED", "TASK_FAILED", "TASK_BLOCKED"):
            self.assertFalse(intent_module.should_notify(self.intent, event))
        intent_module.complete_intent(self.path, "COMPLETED", "2026-12-07T21:00:00+00:00")
        loaded = intent_module.load_intent(self.path)
        self.assertTrue(intent_module.should_notify(loaded, "TASK_COMPLETED"))
        self.assertFalse(intent_module.should_notify(loaded, "TASK_FAILED"))
        self.assertFalse(intent_module.should_notify(loaded, "TASK_BLOCKED"))

    def test_delivery_is_recoverable_after_transfer(self):
        intent_module.record_delivery(self.path, "TASK_COMPLETED", "11111111-1111-4111-8111-111111111111", "DELIVERED", "2026-12-07T21:00:00+00:00")
        intent_module.handoff_intent(self.path, "opencode", "2026-12-07T21:01:00+00:00")
        loaded = intent_module.load_intent(self.path)
        self.assertEqual("DELIVERED", loaded["deliveries"][0]["status"])

    def test_periodic_update_and_stop_on_completion(self):
        self.assertTrue(intent_module.should_send_periodic(self.intent, "2026-12-07T20:00:00+00:00"))
        intent_module.mark_periodic_sent(self.path, "2026-12-07T20:00:00+00:00", "periodic-001")
        loaded = intent_module.load_intent(self.path)
        self.assertFalse(intent_module.should_send_periodic(loaded, "2026-12-07T20:30:00+00:00"))
        self.assertTrue(intent_module.should_send_periodic(loaded, "2026-12-07T21:00:00+00:00"))
        intent_module.complete_intent(self.path, "COMPLETED", "2026-12-07T21:01:00+00:00")
        loaded = intent_module.load_intent(self.path)
        self.assertFalse(loaded["periodic"]["enabled"])
        self.assertFalse(intent_module.should_notify(loaded, "TASK_PROGRESS"))


if __name__ == "__main__":
    unittest.main()
