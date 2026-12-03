import importlib.util
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKER = ROOT / "services/infra-excraper/compose/signals/signals_worker.py"
POLICY = ROOT / "scripts/check-lss-manual-only.py"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class WorkerSecurityTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = load(WORKER, "lss_signals_worker")
        cls.policy = load(POLICY, "lss_manual_policy")
        cls.worker.app.config.update(TESTING=True)
        cls.client = cls.worker.app.test_client()

    def setUp(self):
        self.env = patch.dict(os.environ, {
            "ENRICHMENT_API_TOKEN": "synthetic-service-token",
            "LSS_PROVIDER_MODE": "production",
        }, clear=True)
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_health_is_public_and_minimal(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.get_json()), {"status", "service", "version"})

    def test_missing_or_wrong_token_fails_before_provider(self):
        with patch.object(self.worker, "search_place_by_company") as provider:
            for path in ("/enrich", "/enrich/places", "/enrich/batch"):
                for headers in ({}, {"X-Enrichment-Token": "wrong"}):
                    response = self.client.post(path, json={"company": "Synthetic"}, headers=headers)
                    self.assertEqual(response.status_code, 401)
                    self.assertEqual(response.get_json(), {"error": "unauthorized"})
            provider.assert_not_called()

    def test_unconfigured_token_fails_closed(self):
        with patch.dict(os.environ, {"ENRICHMENT_API_TOKEN": ""}):
            response = self.client.post("/enrich", json={"company": "Synthetic"}, headers={"X-Enrichment-Token": "synthetic-service-token"})
        self.assertEqual(response.status_code, 401)

    def test_authorized_enrichment_uses_mock_and_preserves_contract(self):
        headers = {"X-Enrichment-Token": "synthetic-service-token"}
        with patch.object(self.worker, "GOOGLE_PLACES_API_KEY", "configured"), patch.object(self.worker, "GOOGLE_PAGESPEED_API_KEY", ""), patch.object(self.worker, "search_place_by_company", return_value=None) as provider:
            response = self.client.post("/enrich", json={"company": "Synthetic", "pack": "GUARDIAN"}, headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertIn("signals", response.get_json())
        provider.assert_called_once()

    def test_provider_exception_is_not_reflected(self):
        with patch.object(self.worker.requests, "get", side_effect=RuntimeError("private-provider-url")):
            result = self.worker.get_web_signals("https://example.test")
        self.assertNotIn("private-provider-url", json.dumps(result))

    def test_production_provider_defaults_and_qa_override_separation(self):
        with patch.dict(os.environ, {"LSS_PROVIDER_MODE": "production"}, clear=True):
            self.assertEqual(self.worker.provider_url("places", "textsearch/json"),
                "https://maps.googleapis.com/maps/api/place/textsearch/json")
            self.assertEqual(self.worker.provider_url("pagespeed"),
                "https://www.googleapis.com/pagespeedonline/v5/runPagespeed")
        with patch.dict(os.environ, {
            "ENRICHMENT_API_TOKEN": "synthetic-service-token", "LSS_PROVIDER_MODE": "production",
            "LSS_QA_GOOGLE_PLACES_BASE_URL": "http://mock-providers:8080/v1/google-places",
        }, clear=True), patch.object(self.worker.requests, "get") as provider:
            response = self.client.post("/enrich", json={"company": "Synthetic"},
                                        headers={"X-Enrichment-Token": "synthetic-service-token"})
        self.assertEqual(response.status_code, 503)
        provider.assert_not_called()

    def test_qa_missing_invalid_or_mixed_configuration_fails_closed(self):
        invalid_urls = (None, "", "https://localhost/mock", "http://user:pass@localhost/mock",
                        "http://169.254.169.254/mock", "http://maps.googleapis.com/mock",
                        "http://127.0.0.2/mock", "http://localhost:bad/mock")
        for invalid in invalid_urls:
            environment = {
                "ENRICHMENT_API_TOKEN": "synthetic-service-token",
                "LSS_PROVIDER_MODE": "qa", "LSS_QA_PROVIDER_KEY": "synthetic-qa-key",
                "LSS_QA_PAGESPEED_URL": "http://localhost/v1/pagespeed",
            }
            if invalid is not None:
                environment["LSS_QA_GOOGLE_PLACES_BASE_URL"] = invalid
            with self.subTest(invalid=invalid), patch.dict(os.environ, environment, clear=True), \
                    patch.object(self.worker.requests, "get") as provider:
                response = self.client.post("/enrich", json={"company": "Synthetic"},
                                            headers={"X-Enrichment-Token": "synthetic-service-token"})
                self.assertEqual(response.status_code, 503)
                provider.assert_not_called()
        with patch.dict(os.environ, {
            "ENRICHMENT_API_TOKEN": "synthetic-service-token", "LSS_PROVIDER_MODE": "qa",
            "LSS_QA_PROVIDER_KEY": "synthetic-qa-key", "GOOGLE_PLACES_KEY": "must-not-be-forwarded",
            "LSS_QA_GOOGLE_PLACES_BASE_URL": "http://localhost/v1/google-places",
            "LSS_QA_PAGESPEED_URL": "http://localhost/v1/pagespeed",
        }, clear=True), patch.object(self.worker.requests, "get") as provider:
            response = self.client.post("/enrich", json={"company": "Synthetic"},
                                        headers={"X-Enrichment-Token": "synthetic-service-token"})
            self.assertEqual(response.status_code, 503)
            provider.assert_not_called()
            unauthenticated = self.client.post("/enrich", json={"company": "Synthetic"})
            self.assertEqual(unauthenticated.status_code, 401)

    def test_qa_web_signals_reject_external_ssrf_without_a_request(self):
        with patch.dict(os.environ, {"LSS_PROVIDER_MODE": "qa"}, clear=True), \
                patch.object(self.worker.requests, "get") as provider:
            for url in ("https://example.test", "http://192.168.1.74:18443",
                        "http://169.254.169.254/latest/meta-data", "http://user@localhost/private"):
                result = self.worker.get_web_signals(url)
                self.assertEqual(result, {"reachable": False, "error": "Provider enrichment unavailable"})
            provider.assert_not_called()

    def test_qa_uses_only_local_synthetic_providers_and_dedicated_key(self):
        class SyntheticProvider(BaseHTTPRequestHandler):
            def do_GET(self):
                parsed = urlparse(self.path)
                self.server.observed.append((parsed.path, parse_qs(parsed.query)))
                if parsed.path == "/v1/google-places/textsearch/json":
                    body = {"status": "OK", "results": [{"place_id": "synthetic-place"}]}
                elif parsed.path == "/v1/google-places/details/json":
                    body = {"status": "OK", "result": {
                        "place_id": "synthetic-place", "name": "Synthetic QA", "rating": 4.8,
                        "user_ratings_total": 42, "photos": [{}], "business_status": "OPERATIONAL"}}
                elif parsed.path == "/v1/pagespeed":
                    body = {"lighthouseResult": {"categories": {"performance": {"score": 0.91}},
                            "audits": {"largest-contentful-paint": {"numericValue": 1200}}}}
                elif parsed.path == "/synthetic-site":
                    body = "<html><title>Synthetic</title></html>"
                else:
                    body = {"error": "not found"}
                content = body.encode() if isinstance(body, str) else json.dumps(body).encode()
                self.send_response(200 if body != {"error": "not found"} else 404)
                self.send_header("Content-Type", "text/html" if isinstance(body, str) else "application/json")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)

            def log_message(self, *args):
                return None

        server = ThreadingHTTPServer(("127.0.0.1", 0), SyntheticProvider)
        server.observed = []
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            environment = {
                "ENRICHMENT_API_TOKEN": "synthetic-service-token", "LSS_PROVIDER_MODE": "qa",
                "LSS_QA_PROVIDER_KEY": "synthetic-qa-key",
                "LSS_QA_GOOGLE_PLACES_BASE_URL": base + "/v1/google-places",
                "LSS_QA_PAGESPEED_URL": base + "/v1/pagespeed",
            }
            with patch.dict(os.environ, environment, clear=True), \
                    patch.object(self.worker, "GOOGLE_PLACES_API_KEY", "synthetic-qa-key"), \
                    patch.object(self.worker, "GOOGLE_PAGESPEED_API_KEY", "synthetic-qa-key"), \
                    patch.object(self.worker.requests, "get", wraps=self.worker.requests.get) as provider:
                response = self.client.post("/enrich", json={
                    "company": "Synthetic QA", "website": base + "/synthetic-site",
                    "provider_url": "https://maps.googleapis.com/must-not-be-used",
                }, headers={"X-Enrichment-Token": "synthetic-service-token"})
            self.assertEqual(response.status_code, 200)
            result = response.get_json()
            self.assertEqual(result["signals"]["pagespeed"]["performance_score"], 91.0)
            self.assertTrue(result["signals"]["web"]["reachable"])
            self.assertEqual([call[0][0] for call in provider.call_args_list], [
                base + "/v1/google-places/textsearch/json", base + "/v1/google-places/details/json",
                base + "/v1/pagespeed", base + "/synthetic-site"])
            for call in provider.call_args_list:
                self.assertFalse(call[1]["allow_redirects"])
            for path, query in server.observed:
                if path.startswith("/v1/"):
                    self.assertEqual(query["key"], ["synthetic-qa-key"])
                    self.assertNotIn("must-not-be-forwarded", json.dumps(query))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_compose_defaults_and_candidate_firewall(self):
        compose = yaml.safe_load((ROOT / "services/infra-excraper/compose/docker-compose.yml").read_text())
        browser = compose["services"]["linkedin-worker"]
        signals = compose["services"]["signals-worker"]
        self.assertEqual(browser["profiles"], ["legacy-linkedin"])
        self.assertEqual(browser["ports"], ["127.0.0.1:3000:3000"])
        self.assertEqual(signals["ports"], ["192.168.1.120:3001:3001"])
        self.assertIn("ENRICHMENT_API_TOKEN", signals["environment"])
        firewall = (ROOT / "services/infra-excraper/security/enrichment.nft").read_text()
        self.assertIn("ip saddr 192.168.1.119 tcp dport 3001 accept", firewall)
        self.assertIn("flush table inet lss_enrichment", firewall)
        self.assertIn("type filter hook forward", firewall)
        self.assertIn("tcp dport 3000 drop", firewall)

    def test_workflow_policy_rejects_browser_and_outreach(self):
        for url in ("http://ct620:3000/job/invite", "http://ct620:3000/search/people", "https://www.linkedin.com/messaging/"):
            payload = {"nodes": [{"parameters": {"url": url}}]}
            self.assertTrue(self.policy.violations(payload))
        safe = {"nodes": [{"parameters": {"url": "http://ct620:3001/enrich/places"}}]}
        self.assertEqual(self.policy.violations(safe), [])


if __name__ == "__main__":
    main()
