import importlib.util
import json
import logging
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
API = ROOT / "services/infra-eva-assistant-bot/compose/api"
sys.path.insert(0, str(API))
from integrations import telegram_client as telegram


class FakeResponse:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body

    def json(self):
        return self._body


class TelegramResultTests(unittest.TestCase):
    def test_http_client_request_urls_are_not_info_logged(self):
        self.assertGreaterEqual(logging.getLogger("httpx").level, logging.WARNING)
        self.assertGreaterEqual(logging.getLogger("httpcore").level, logging.WARNING)

    def test_success_and_message_id(self):
        result = telegram._response_result(FakeResponse(200, {"ok": True, "result": {"message_id": 42}}))
        self.assertTrue(result["ok"])
        self.assertEqual(42, result["result"]["message_id"])

    def test_rate_limit_is_retryable_and_honors_retry_after(self):
        result = telegram._response_result(FakeResponse(429, {
            "ok": False, "description": "Too Many Requests", "parameters": {"retry_after": 7},
        }))
        self.assertTrue(result["retryable"])
        self.assertEqual(7, result["retry_after"])
        self.assertFalse(result["unknown_result"])

    def test_server_error_valid_envelope_retryable_but_empty_is_ambiguous(self):
        valid = telegram._response_result(FakeResponse(503, {"ok": False, "error_code": 503, "description": "Unavailable"}))
        self.assertTrue(valid["retryable"])
        self.assertFalse(valid["unknown_result"])
        empty = telegram._response_result(FakeResponse(503, {}))
        self.assertFalse(empty["retryable"])
        self.assertTrue(empty["unknown_result"])
        self.assertFalse(telegram._response_result(FakeResponse(400, {"description": "bad"}))["retryable"])

    def test_transport_outcome_is_unknown_not_blindly_retried(self):
        result = telegram._exception_result(TimeoutError())
        self.assertFalse(result["ok"])
        self.assertFalse(result["retryable"])
        self.assertTrue(result["unknown_result"])
        self.assertNotIn("chat_id", result)


class ArtifactTests(unittest.TestCase):
    def test_workflow_is_inactive_and_has_no_embedded_secrets(self):
        path = ROOT / "services/infra-pulpo/workflows/AI Agent Notifications - EVA Telegram.json"
        raw = path.read_text()
        workflow = json.loads(raw)
        self.assertFalse(workflow["active"])
        self.assertEqual(2, raw.count("__EVA_GATEWAY_CREDENTIAL_ID__"))
        self.assertNotIn("AGENT_NOTIFICATIONS_GATEWAY_TOKEN", raw)
        names = {node["name"] for node in workflow["nodes"]}
        self.assertIn("Agent notification request", names)
        self.assertIn("Agent status request", names)

    def test_schema_forbids_arbitrary_destinations(self):
        schema = json.loads((ROOT / "services/infra-eva-assistant-bot/agent-notifications/contract.schema.json").read_text())
        self.assertFalse(schema["additionalProperties"])
        self.assertIn("chat_id", json.dumps(schema["not"]))
        self.assertEqual("uuid", schema["properties"]["notification_id"]["format"])

    def test_workflow_propagates_status_and_monitoring_is_gated(self):
        raw = (ROOT / "services/infra-pulpo/workflows/AI Agent Notifications - EVA Telegram.json").read_text()
        self.assertEqual(2, raw.count('"fullResponse": true'))
        self.assertEqual(2, raw.count('"responseCode": "={{ $json.statusCode }}"'))
        self.assertEqual(2, raw.count('"options": {"responseCode": "={{ $json.statusCode }}"'))
        compose = (ROOT / "services/infra-eva-assistant-bot/compose/docker-compose.yml").read_text()
        self.assertEqual(4, compose.count("${EVA_BACKEND_IMAGE:-eva-backend:latest}"))
        metrics = (ROOT / "services/infra-prom/config/scrapes/agent-notifications.yml").read_text()
        self.assertIn("credentials_file: /etc/prometheus/secrets/eva-agent-notifications-monitoring", metrics)


if __name__ == "__main__":
    unittest.main()
