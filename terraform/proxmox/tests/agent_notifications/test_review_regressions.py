import pathlib
import sys
import unittest

API = pathlib.Path(__file__).resolve().parents[2] / "services/infra-eva-assistant-bot/compose/api"
sys.path.insert(0, str(API))
from agent_notifications.contract import ContractError, normalize
from agent_notifications.render import split_message, unsplit_message
from integrations import telegram_client as telegram
from test_artifacts import FakeResponse


def valid():
    return {
        "notification_id": "11111111-1111-4111-8111-111111111111",
        "idempotency_key": "review-key-01", "agent": "codex", "project": "review",
        "task_id": "review-1", "event": "TASK_COMPLETED", "title": "Review",
        "summary": "Synthetic", "timestamp": "2026-12-07T20:00:00+00:00",
    }


class AmbiguousResponseTests(unittest.TestCase):
    def test_invalid_502_503_504_are_unknown(self):
        for status in (502, 503, 504):
            for body in ({}, {"ok": False}, {"description": "proxy HTML"}):
                result = telegram._response_result(FakeResponse(status, body))
                self.assertTrue(result["unknown_result"])
                self.assertFalse(result["retryable"])

    def test_valid_server_rejection_can_retry_but_invalid_200_is_unknown(self):
        result = telegram._response_result(FakeResponse(502, {"ok": False, "error_code": 502, "description": "Bad gateway"}))
        self.assertTrue(result["retryable"])
        self.assertFalse(result["unknown_result"])
        invalid = telegram._response_result(FakeResponse(200, {"unexpected": True}))
        self.assertTrue(invalid["unknown_result"])
        self.assertFalse(invalid["retryable"])


class ExpandedRedactionTests(unittest.TestCase):
    def test_json_headers_signed_urls_connections_and_cloud_tokens(self):
        data = valid()
        secrets = {
            "json": '"password":"json-secret", "access_token": "json-token"',
            "authorization": "Authorization: Bearer synthetic-bearer-value",
            "cookie": "Cookie: session=synthetic-cookie; token=synthetic-token",
            "aws": "https://s3.test/file?X-Amz-Credential=synthetic-credential&X-Amz-Signature=synthetic-signature",
            "database": "postgresql+psycopg://user:synthetic-password@db.internal/eva",
            "aws_key": "AKIAABCDEFGHIJKLMNOP",
            "google": "AIzaSySyntheticSyntheticSynthetic12",
            "openai": "sk-syntheticSyntheticSynthetic12",
            "slack": "xoxb-synthetic-token",
        }
        data["summary"] = "\n".join(secrets.values())
        data["report"] = {"name": "token=synthetic-filename-secret.md", "content": data["summary"]}
        normalized, count = normalize(data)
        serialized = str(normalized)
        for value in ("json-secret", "json-token", "synthetic-bearer-value", "synthetic-cookie",
                      "synthetic-credential", "synthetic-signature", "synthetic-password",
                      "AKIAABCDEFGHIJKLMNOP", "AIzaSySyntheticSyntheticSynthetic12",
                      "sk-syntheticSyntheticSynthetic12", "xoxb-synthetic-token",
                      "synthetic-filename-secret"):
            self.assertNotIn(value, serialized)
        self.assertGreaterEqual(count, len(secrets))


class StrictContractAndFormatTests(unittest.TestCase):
    def test_invalid_types_and_uuid_raise_contract_errors(self):
        for key, value in (("event", []), ("severity", {}), ("notification_id", "not-a-uuid")):
            data = valid(); data[key] = value
            with self.assertRaises(ContractError): normalize(data)

    def test_auto_document_and_explicit_text(self):
        data = valid(); data["full_result"] = "x" * 12001
        automatic, _ = normalize(data)
        self.assertIsNotNone(automatic["report"])
        data["delivery_format"] = "TEXT"
        explicit, _ = normalize(data)
        self.assertIsNone(explicit["report"])

    def test_lossless_fragmentation_unicode_code_and_no_separators(self):
        samples = [
            "  indent\n\tcode()  \n🙂 emoji 🚀\n" * 200,
            "x" * 10000,
            "line with spaces   and trailing  \n\n" * 500,
            "[Part 1/1]\noriginal marker\n" * 300,
        ]
        for text in samples:
            chunks = split_message(text, limit=600)
            self.assertTrue(all(len(chunk) <= 4096 for chunk in chunks))
            self.assertEqual(text, unsplit_message(chunks))


if __name__ == "__main__":
    unittest.main()
