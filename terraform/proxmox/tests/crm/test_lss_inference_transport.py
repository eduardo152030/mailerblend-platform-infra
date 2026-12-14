import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
LSS = ROOT / "services/infra-sistenovo-qa/lss"
SPEC = importlib.util.spec_from_file_location("ct630_relay", LSS / "inference/transport/ct630-relay.py")
relay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(relay)

EVIDENCE = {
    "id": "places-001", "provider": "QA_PLACES_MOCK", "place_id": "synthetic-place-001",
    "signal_hash": "026a080ea29b1872", "company": "Clinica Sintetica Uno", "rating": 4.8,
    "review_count": 42,
}

MOTOR_EVIDENCE = {
    "id": "places-001", "provider": "QA_PLACES_MOCK", "place_id": "synthetic-place-002",
    "signal_hash": "a9dc54886c4540e1", "company": "Taller Sintetico Dos", "rating": 4.8,
    "review_count": 42,
}

FORTALEZA_EVIDENCE = {
    "id": "places-001", "provider": "QA_PLACES_MOCK", "place_id": "synthetic-place-003",
    "signal_hash": "2757088d62cc5009", "company": "Consultora Sintetica Tres", "rating": 4.8,
    "review_count": 42,
}

OUTPUT = {"evidence_ids": ["places-001"], "hypothesis": "REPUTATION_REVIEW",
          "pack": None, "draft": None}


class Response(io.BytesIO):
    def __init__(self, value):
        super().__init__(json.dumps(value).encode())


class TransportTests(unittest.TestCase):
    def request(self, target="/v1/chat/completions", token="synthetic", extra=b"", fixture="synthetic-guardian", evidence=None):
        if evidence is None:
            evidence = EVIDENCE
        body = json.dumps({"fixture": fixture, "evidence": evidence}).encode()
        lines = (f"POST {target} HTTP/1.0\r\nAuthorization: Bearer {token}\r\n"
                 f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\n").encode()
        return io.BytesIO(lines + extra + b"\r\n" + body)

    def test_denies_non_qa_requests_and_accepts_only_expected_fixture(self):
        data = relay.read_request(self.request(), b"synthetic")
        self.assertEqual(relay.validate_evidence(data), EVIDENCE)
        for kwargs, status in (
            ({"target": "/models/unload"}, 404),
            ({"token": "wrong"}, 401),
            ({"extra": b"Transfer-Encoding: chunked\r\n"}, 400),
        ):
            with self.assertRaises(relay.Reject) as result:
                relay.read_request(self.request(**kwargs), b"synthetic")
            self.assertEqual(result.exception.status, status)
        for forged in ({"company": "Untrusted input"}, {"rating": 5},
                       {"review_count": 43}, {"signal_hash": "0000000000000000"}):
            with self.assertRaises(relay.Reject):
                relay.validate_evidence({**data, "evidence": {**EVIDENCE, **forged}})

    def test_accepts_all_three_synthetic_fixtures(self):
        for fixture_name, expected in (
            ("synthetic-guardian", EVIDENCE),
            ("synthetic-motor", MOTOR_EVIDENCE),
            ("synthetic-fortaleza", FORTALEZA_EVIDENCE),
        ):
            with self.subTest(fixture=fixture_name):
                data = relay.read_request(self.request(fixture=fixture_name, evidence=expected), b"synthetic")
                self.assertEqual(relay.validate_evidence(data), expected)

    def test_rejects_cross_fixture_evidence(self):
        for fixture_name, wrong_evidence in (
            ("synthetic-guardian", MOTOR_EVIDENCE),
            ("synthetic-motor", EVIDENCE),
            ("synthetic-motor", FORTALEZA_EVIDENCE),
            ("synthetic-fortaleza", EVIDENCE),
            ("synthetic-fortaleza", MOTOR_EVIDENCE),
        ):
            with self.subTest(fixture=fixture_name):
                body = {"fixture": fixture_name, "evidence": wrong_evidence}
                with self.assertRaises(relay.Reject) as result:
                    relay.validate_evidence(body)
                self.assertEqual(result.exception.status, 422)

    def test_rejects_unknown_fixture(self):
        for unknown in ("synthetic-unknown", "guardian", "", None, 123):
            with self.subTest(fixture=unknown):
                body = {"fixture": unknown, "evidence": EVIDENCE}
                with self.assertRaises(relay.Reject) as result:
                    relay.validate_evidence(body)
                self.assertEqual(result.exception.status, 422)

    def test_rejects_arbitrary_or_tampered_evidence(self):
        for tampered in (
            {"id": "places-002"},
            {"provider": "OTHER_PROVIDER"},
            {"place_id": "wrong-place"},
            {"company": "Wrong Company"},
            {"rating": 5.0},
            {"review_count": 100},
            {"signal_hash": "ffffffffffffffff"},
        ):
            with self.subTest(tampered=tampered):
                body = {"fixture": "synthetic-guardian", "evidence": {**EVIDENCE, **tampered}}
                with self.assertRaises(relay.Reject) as result:
                    relay.validate_evidence(body)
                self.assertEqual(result.exception.status, 422)

    def test_rejects_missing_or_extra_fields(self):
        missing = {k: v for k, v in EVIDENCE.items() if k != "signal_hash"}
        with self.assertRaises(relay.Reject):
            relay.validate_evidence({"fixture": "synthetic-guardian", "evidence": missing})
        extra = {**EVIDENCE, "extra_field": "not_allowed"}
        with self.assertRaises(relay.Reject):
            relay.validate_evidence({"fixture": "synthetic-guardian", "evidence": extra})

    def test_rejects_non_integer_review_count(self):
        for bad_type in (42.0, "42", True, None):
            with self.subTest(review_count=bad_type):
                evidence = {**EVIDENCE, "review_count": bad_type}
                body = {"fixture": "synthetic-guardian", "evidence": evidence}
                with self.assertRaises(relay.Reject) as result:
                    relay.validate_evidence(body)
                self.assertEqual(result.exception.status, 422)

    def test_synthetic_evidence_alias_is_guardian(self):
        self.assertIs(relay.SYNTHETIC_EVIDENCE, relay.SYNTHETIC_GUARDIAN)
        self.assertEqual(relay.SYNTHETIC_EVIDENCE["place_id"], "synthetic-place-001")

    def test_expired_or_unsafe_guarded_window_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            window = Path(temporary) / "guarded-window"
            window.write_text("1000")
            window.chmod(0o644)
            with self.assertRaises(relay.Reject):
                relay.require_guarded_window(window, 1010)
            window.chmod(0o600)
            with patch.object(Path, "lstat", return_value=SimpleNamespace(st_mode=0o100600, st_uid=0)):
                relay.require_guarded_window(window, 1010)
                with self.assertRaises(relay.Reject):
                    relay.require_guarded_window(window, 1901)

    def test_only_warm_gemma_with_accepted_output(self):
        hot = {"data": [{"id": relay.MODEL, "status": {"value": "loaded"}}]}
        cold = {"data": [{"id": relay.MODEL, "status": {"value": "sleeping"}}]}
        with patch.object(relay, "build_opener") as factory:
            open_request = factory.return_value.open
            open_request.side_effect = [Response(cold)]
            with self.assertRaises(relay.Reject) as result:
                relay.infer(EVIDENCE, "synthetic prompt", "synthetic token")
            self.assertEqual(result.exception.status, 503)
            self.assertEqual(open_request.call_count, 1)
            for draft in (None, "unsupported claim"):
                output = {**OUTPUT, "draft": draft}
                open_request.side_effect = [Response(hot), Response({
                    "model": relay.MODEL, "choices": [{"finish_reason": "stop",
                    "message": {"content": json.dumps(output)}}],
                })]
                if draft is None:
                    result = relay.infer(EVIDENCE, "synthetic prompt", "synthetic token")
                    self.assertEqual(result["analysis"], OUTPUT)
                    self.assertEqual(result["signal_hash"], EVIDENCE["signal_hash"])
                else:
                    with self.assertRaises(relay.Reject) as result:
                        relay.infer(EVIDENCE, "synthetic prompt", "synthetic token")
                    self.assertEqual(result.exception.status, 502)
            request = open_request.call_args.args[0]
            self.assertEqual(request.full_url, "http://127.0.0.1:8081/v1/chat/completions?autoload=false")
            self.assertEqual(json.loads(request.data)["model"], relay.MODEL)

    def test_guarded_supervisor_can_wake_only_an_existing_model(self):
        with patch.object(relay, "build_opener") as factory:
            opener = factory.return_value.open
            opener.side_effect = [
                Response({"data": [{"id": relay.MODEL, "status": {"value": "sleeping"}}]}),
                Response({"model": relay.MODEL, "choices": [{"finish_reason": "stop",
                    "message": {"content": json.dumps(OUTPUT)}}]}),
            ]
            self.assertEqual(relay.infer(EVIDENCE, "prompt", "token", allow_sleeping=True)["analysis"], OUTPUT)
            self.assertTrue(opener.call_args.args[0].full_url.endswith("?autoload=false"))
            opener.reset_mock(side_effect=True)
            opener.side_effect = [Response({"data": [{"id": relay.MODEL, "status": {"value": "unloaded"}}]})]
            with self.assertRaises(relay.Reject):
                relay.infer(EVIDENCE, "prompt", "token", allow_sleeping=True)
            self.assertEqual(opener.call_count, 1)

    def test_router_socket_mount_avoids_the_runtime_tmpfs(self):
        transport = LSS / "inference/transport"
        overlay = (transport / "compose.yml").read_text()
        proxy = (transport / "router.conf").read_text()
        destination = "/etc/nginx/lss-inference"
        self.assertIn(f":{destination}:ro", overlay)
        self.assertIn(f"unix:{destination}/llama.sock:", proxy)
        self.assertNotIn("ports:", overlay)

    def test_extended_workflow_retains_the_original_graph_and_private_upstream(self):
        workflows = LSS / "workflows"
        original = json.loads((workflows / "commercial-discovery-qa.json").read_text())
        extended = json.loads((workflows / "commercial-discovery-ai-qa.json").read_text())
        self.assertEqual(extended["id"], "LssCommercialQa1")
        self.assertFalse(extended["active"])
        self.assertEqual(extended["nodes"][:6], original["nodes"])
        inference, validator = extended["nodes"][-2:]
        self.assertEqual(inference["parameters"]["url"], "http://router:8090/v1/chat/completions")
        self.assertNotIn("credentials", inference)
        self.assertEqual(validator["name"], "Validate CT630 Analysis")
