import importlib.util
import pathlib
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("agent_intent", ROOT / "services/infra-pulpo/agent-notifications/intent.py")
intent = importlib.util.module_from_spec(spec)
spec.loader.exec_module(intent)


class DurableObligationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = pathlib.Path(self.temp.name) / "plan.md"
        intent.write_intent(self.path, {
            "requested": True, "task_id": "task-314", "project": "agent-notifications-qa",
            "events": ["TASK_COMPLETED", "TASK_PROGRESS"], "detail": "summary",
            "current_agent": "cline", "status": "IN_PROGRESS",
            "periodic": {"enabled": True, "interval_seconds": 3600, "next_due_at": "2026-12-08T00:00:00+00:00"},
        })

    def tearDown(self):
        self.temp.cleanup()

    def test_pending_receipt_and_interruption_resume(self):
        intent.record_delivery(self.path, "TASK_COMPLETED", "notif-1", "PENDING", "2026-12-08T00:00:00+00:00")
        loaded = intent.load_intent(self.path)
        self.assertEqual("PENDING", loaded["notification_status"])
        self.assertFalse(intent.should_notify(loaded, "TASK_COMPLETED"))
        pending = intent.pending_notification(loaded, "TASK_COMPLETED")
        self.assertEqual("notif-1", pending["notification_id"])
        intent.record_delivery(self.path, "TASK_COMPLETED", "notif-1", "DELIVERED", "2026-12-08T00:01:00+00:00")
        self.assertFalse(intent.should_notify(intent.load_intent(self.path), "TASK_COMPLETED"))

    def test_completion_does_not_suppress_required_notification(self):
        intent.complete_intent(self.path, "COMPLETED", "2026-12-08T00:00:00+00:00")
        loaded = intent.load_intent(self.path)
        self.assertEqual("COMPLETED", loaded["work_status"])
        self.assertTrue(intent.should_notify(loaded, "TASK_COMPLETED"))
        intent.record_delivery(self.path, "TASK_COMPLETED", "notif-completion", "DELIVERED", "2026-12-08T00:01:00+00:00")
        self.assertFalse(intent.should_notify(intent.load_intent(self.path), "TASK_COMPLETED"))

    def test_handoff_deduplicates_same_occurrence(self):
        intent.record_delivery(self.path, "TASK_COMPLETED", "notif-shared", "DELIVERED", "2026-12-08T00:00:00+00:00")
        intent.handoff_intent(self.path, "codex", "2026-12-08T00:01:00+00:00")
        self.assertFalse(intent.should_notify(intent.load_intent(self.path), "TASK_COMPLETED"))
        receipt = intent.record_delivery(self.path, "TASK_COMPLETED", "notif-shared", "DELIVERED", "2026-12-08T00:02:00+00:00")
        self.assertEqual("notif-shared", receipt["notification_id"])
        self.assertEqual(1, len(intent.load_intent(self.path)["deliveries"]))

    def test_unknown_requires_reconciliation_not_blind_retry(self):
        intent.record_delivery(self.path, "TASK_COMPLETED", "notif-unknown", "DELIVERY_UNKNOWN", "2026-12-08T00:00:00+00:00")
        loaded = intent.load_intent(self.path)
        self.assertTrue(intent.should_reconcile(loaded, "TASK_COMPLETED"))
        self.assertIsNone(intent.pending_notification(loaded, "TASK_COMPLETED"))
        self.assertFalse(intent.should_notify(loaded, "TASK_COMPLETED"))
        with self.assertRaises(ValueError):
            intent.record_delivery(self.path, "TASK_COMPLETED", "notif-unknown", "DELIVERED", "2026-12-08T00:01:00+00:00")
        intent.record_delivery(self.path, "TASK_COMPLETED", "notif-unknown", "DELIVERED", "2026-12-08T00:02:00+00:00", reconciled=True)
        self.assertFalse(intent.should_reconcile(intent.load_intent(self.path), "TASK_COMPLETED"))

    def test_periodic_unknown_stays_due_for_reconciliation(self):
        before = intent.load_intent(self.path)["periodic"]["next_due_at"]
        intent.mark_periodic_sent(self.path, before, "periodic-unknown", status="DELIVERY_UNKNOWN")
        loaded = intent.load_intent(self.path)
        self.assertEqual(before, loaded["periodic"]["next_due_at"])
        self.assertTrue(intent.should_reconcile(loaded, "TASK_PROGRESS"))
        self.assertFalse(intent.should_send_periodic(loaded, "2026-12-08T02:00:00+00:00"))

    def test_periodic_occurrences_are_distinct_and_stop(self):
        self.assertTrue(intent.should_send_periodic(intent.load_intent(self.path), "2026-12-08T00:00:00+00:00"))
        intent.mark_periodic_sent(self.path, "2026-12-08T00:00:00+00:00", "periodic-001")
        loaded = intent.load_intent(self.path)
        self.assertFalse(intent.should_send_periodic(loaded, "2026-12-08T00:30:00+00:00"))
        self.assertTrue(intent.should_send_periodic(loaded, "2026-12-08T01:00:00+00:00"))
        intent.complete_intent(self.path, "COMPLETED", "2026-12-08T01:00:00+00:00")
        self.assertFalse(intent.should_send_periodic(intent.load_intent(self.path), "2026-12-08T02:00:00+00:00"))


if __name__ == "__main__":
    unittest.main()
