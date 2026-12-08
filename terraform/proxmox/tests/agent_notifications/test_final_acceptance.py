import importlib.util
import pathlib
import sys
import tempfile
import unittest
from uuid import uuid4

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "services/infra-eva-assistant-bot/compose/api"))
from agent_notifications.contract import normalize

spec = importlib.util.spec_from_file_location("agent_intent_final", ROOT / "services/infra-pulpo/agent-notifications/intent.py")
intent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(intent)


def custom_message(summary="Independent custom message"):
    return {
        "notification_id": str(uuid4()), "idempotency_key": uuid4().hex,
        "agent": "cline", "project": "agent-notifications-qa", "event": "CUSTOM_MESSAGE",
        "title": "Custom QA", "summary": summary,
    }


class FinalTargetedAcceptanceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.temp.name) / "plan.md"

    def tearDown(self):
        self.temp.cleanup()

    def write(self, events):
        intent.write_intent(self.path, {
            "requested": True, "task_id": "final-targeted-314", "project": "agent-notifications-qa",
            "events": events, "detail": "summary", "current_agent": "cline", "status": "IN_PROGRESS",
        })

    def test_pr_created_does_not_suppress_completion_obligation(self):
        self.write(["PR_CREATED", "TASK_COMPLETED"])
        intent.record_delivery(self.path, "PR_CREATED", "pr-created-1", "DELIVERED", "2026-12-08T09:00:00+00:00")
        self.assertEqual("PENDING", intent.load_intent(self.path)["notification_status"])
        intent.complete_intent(self.path, "COMPLETED", "2026-12-08T09:01:00+00:00")
        loaded = intent.load_intent(self.path)
        self.assertTrue(intent.should_notify(loaded, "TASK_COMPLETED"))
        intent.record_delivery(self.path, "TASK_COMPLETED", "completed-1", "DELIVERED", "2026-12-08T09:02:00+00:00")
        loaded = intent.load_intent(self.path)
        self.assertEqual("DELIVERED", loaded["notification_status"])
        self.assertFalse(intent.should_notify(loaded, "TASK_COMPLETED"))
        self.assertEqual(2, len(loaded["deliveries"]))

    def test_result_events_follow_actual_terminal_result(self):
        for work_status, expected in (("COMPLETED", "TASK_COMPLETED"), ("FAILED", "TASK_FAILED"), ("BLOCKED", "TASK_BLOCKED")):
            with self.subTest(work_status=work_status):
                self.write(["TASK_COMPLETED", "TASK_FAILED", "TASK_BLOCKED"])
                intent.complete_intent(self.path, work_status, "2026-12-08T09:00:00+00:00")
                loaded = intent.load_intent(self.path)
                for event in ("TASK_COMPLETED", "TASK_FAILED", "TASK_BLOCKED"):
                    self.assertEqual(event == expected, intent.should_notify(loaded, event))
                intent.record_delivery(self.path, expected, f"result-{expected}", "DELIVERED", "2026-12-08T09:01:00+00:00")
                self.assertEqual("DELIVERED", intent.load_intent(self.path)["notification_status"])

    def test_custom_messages_have_independent_default_occurrences(self):
        first_body = custom_message("first")
        first, _ = normalize(first_body)
        second, _ = normalize(custom_message("second"))
        self.assertNotEqual(first["occurrence_key"], second["occurrence_key"])
        repeated, _ = normalize(dict(first_body))
        self.assertEqual(first["occurrence_key"], repeated["occurrence_key"])
        self.assertEqual(first["idempotency_key"], repeated["idempotency_key"])

    def test_independent_plans_do_not_share_default_task_identity(self):
        other = pathlib.Path(self.temp.name) / "other-plan.md"
        for path in (self.path, other):
            intent.write_intent(path, {
                "requested": True, "events": ["TASK_COMPLETED"], "detail": "summary",
                "current_agent": "cline", "status": "IN_PROGRESS",
            })
        first, second = intent.load_intent(self.path), intent.load_intent(other)
        self.assertNotEqual(first["task_id"], second["task_id"])
        self.assertNotEqual(intent.occurrence_key(first, "TASK_COMPLETED"), intent.occurrence_key(second, "TASK_COMPLETED"))

    def test_handoff_recovers_pending_before_post_without_duplicate(self):
        self.write(["TASK_COMPLETED"])
        intent.complete_intent(self.path, "COMPLETED", "2026-12-08T09:00:00+00:00")
        intent.record_delivery(self.path, "TASK_COMPLETED", "pending-before-post", "PENDING", "2026-12-08T09:00:01+00:00")
        intent.handoff_intent(self.path, "kimi", "2026-12-08T09:00:02+00:00")
        recovered = intent.load_intent(self.path)
        pending = intent.pending_notification(recovered, "TASK_COMPLETED")
        self.assertEqual("pending-before-post", pending["notification_id"])
        self.assertFalse(intent.should_notify(recovered, "TASK_COMPLETED"))
        intent.record_delivery(self.path, "TASK_COMPLETED", pending["notification_id"], "DELIVERED", "2026-12-08T09:00:03+00:00")
        self.assertEqual(1, len(intent.load_intent(self.path)["deliveries"]))


if __name__ == "__main__":
    unittest.main()
