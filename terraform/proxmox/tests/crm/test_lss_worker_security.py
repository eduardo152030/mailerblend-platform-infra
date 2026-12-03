import importlib.util
import json
import os
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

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
        self.env = patch.dict(os.environ, {"ENRICHMENT_API_TOKEN": "synthetic-service-token"})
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
