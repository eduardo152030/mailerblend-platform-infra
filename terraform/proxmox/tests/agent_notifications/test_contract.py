import importlib.util
import pathlib
import sys
import unittest

API = pathlib.Path(__file__).resolve().parents[2] / "services/infra-eva-assistant-bot/compose/api"
sys.path.insert(0, str(API))
from agent_notifications.contract import ContractError, normalize, request_hash
from agent_notifications.render import render, split_message
from agent_notifications.security import AuthError, Settings, authenticate


def valid():
    return {
        "notification_id": "11111111-1111-4111-8111-111111111111",
        "idempotency_key": "test-key-0001", "agent": "codex", "project": "qa",
        "task_id": "task-1", "event": "TASK_COMPLETED", "severity": "SUCCESS",
        "title": "Synthetic QA", "summary": "All checks passed",
        "task_status": "PASS", "timestamp": "2026-12-07T20:00:00+00:00",
        "pull_request_url": "https://github.com/example/repo/pull/1",
        "evidence_links": ["https://example.test/evidence"],
    }


class ContractTests(unittest.TestCase):
    def test_all_events_and_optional_fields(self):
        for event in ("TASK_STARTED", "TASK_PROGRESS", "TASK_COMPLETED", "TASK_FAILED",
                      "TASK_BLOCKED", "APPROVAL_REQUIRED", "PR_CREATED", "PR_MERGED",
                      "TEST_COMPLETED", "CUSTOM_MESSAGE"):
            data = valid()
            data["event"] = event
            if event == "CUSTOM_MESSAGE":
                data.pop("task_id")
            normalized, count = normalize(data)
            self.assertEqual(event, normalized["event"])
            self.assertEqual(0, count)

    def test_rejects_agent_selected_destination_and_unknown_fields(self):
        for field in ("chat_id", "recipient", "destination", "telegram_chat_id"):
            data = valid(); data[field] = 123
            with self.assertRaises(ContractError): normalize(data)
        data = valid(); data["unexpected"] = True
        with self.assertRaises(ContractError): normalize(data)

    def test_rejects_bad_idempotency_time_and_url(self):
        for key, value in (("idempotency_key", "short"), ("timestamp", "no-timezone"),
                           ("pull_request_url", "file:///etc/passwd")):
            data = valid(); data[key] = value
            with self.assertRaises(ContractError): normalize(data)

    def test_redacts_secrets_before_persistence(self):
        data = valid()
        data["summary"] = "token=supersecret password: hidden Bearer abcdefghijklmnopqr"
        data["report"] = {"name": "report.md", "content": "# Full\n-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----\nDone"}
        normalized, count = normalize(data)
        self.assertGreaterEqual(count, 4)
        serialized = str(normalized)
        self.assertNotIn("supersecret", serialized)
        self.assertNotIn("hidden", serialized)
        self.assertNotIn("BEGIN PRIVATE KEY", serialized)
        self.assertIn("Done", normalized["report"]["content"])

    def test_hash_ignores_generated_identity_but_not_content(self):
        first, _ = normalize(valid())
        second_data = valid(); second_data["notification_id"] = "22222222-2222-4222-8222-222222222222"; second_data["timestamp"] = "2027-01-01T00:00:00+00:00"
        second, _ = normalize(second_data)
        self.assertEqual(request_hash(first), request_hash(second))
        second["summary"] = "changed"
        self.assertNotEqual(request_hash(first), request_hash(second))

    def test_long_message_is_fragmented_below_telegram_limit(self):
        data = valid(); data["full_result"] = "\n\n".join(f"Section {i}: " + "x" * 300 for i in range(50))
        data["delivery_format"] = "TEXT"
        normalized, _ = normalize(data)
        chunks = split_message(render(normalized))
        self.assertGreater(len(chunks), 2)
        self.assertTrue(all(len(chunk) <= 4096 for chunk in chunks))
        self.assertIn("Section 0", chunks[0])
        self.assertIn("Section 49", chunks[-1])


class AuthTests(unittest.TestCase):
    def settings(self):
        return Settings(True, "gateway-secret", "monitoring-secret", {"codex": "agent-secret"}, "owner")

    def test_auth_success_and_rejection(self):
        authenticate(self.settings(), "gateway-secret", "codex", "Bearer agent-secret")
        for gateway, agent, auth in (("bad", "codex", "Bearer agent-secret"),
                                     ("gateway-secret", "other", "Bearer agent-secret"),
                                     ("gateway-secret", "codex", "Bearer bad")):
            with self.assertRaises(AuthError): authenticate(self.settings(), gateway, agent, auth)


if __name__ == "__main__":
    unittest.main()
