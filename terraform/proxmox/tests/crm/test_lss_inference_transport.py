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
OUTPUT = {"evidence_ids": ["places-001"], "hypothesis": "REPUTATION_REVIEW",
          "pack": None, "draft": None}


class Response(io.BytesIO):
    def __init__(self, value):
        super().__init__(json.dumps(value).encode())


class TransportTests(unittest.TestCase):
    def request(self, target="/v1/chat/completions", token="synthetic", extra=b""):
        body = json.dumps({"fixture": "synthetic-guardian", "evidence": EVIDENCE}).encode()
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
            self.assertEqual(request.full_url, "http://127.0.0.1:8080/v1/chat/completions?autoload=false")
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
