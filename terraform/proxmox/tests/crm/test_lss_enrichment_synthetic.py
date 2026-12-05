import importlib.util
import json
import os
from datetime import datetime
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

import requests

ROOT = Path(__file__).resolve().parents[2]
WORKER = ROOT / "services/infra-excraper/compose/signals/signals_worker.py"
FIXTURE = ROOT / "tests/crm/fixtures/lss-enrichment-providers-v1.json"


def load_worker():
    spec = importlib.util.spec_from_file_location("lss_synthetic_worker", WORKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError("synthetic provider status")

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class SyntheticEnrichmentTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worker = load_worker()
        cls.fixture = json.loads(FIXTURE.read_text())
        cls.worker.app.config.update(TESTING=True)
        cls.client = cls.worker.app.test_client()

    def setUp(self):
        self.environment = patch.dict(os.environ, {
            "ENRICHMENT_API_TOKEN": "synthetic-service-token",
            "LSS_PROVIDER_MODE": "qa",
            "LSS_QA_PROVIDER_KEY": "synthetic-provider-key",
            "LSS_QA_GOOGLE_PLACES_BASE_URL": "http://mock-providers:8080/v1/google-places",
            "LSS_QA_PAGESPEED_URL": "http://mock-providers:8080/v1/pagespeed",
        }, clear=True)
        self.environment.start()
        self.headers = {"X-Enrichment-Token": "synthetic-service-token"}

    def tearDown(self):
        self.environment.stop()

    def test_multilingual_normalization_and_batch_failure_have_no_network(self):
        company = self.fixture["company"]
        with patch.object(self.worker.requests, "get") as provider:
            value, error = self.worker.normalized_request("/enrich", {
                "company": company["input"], "location": company["location"], "pack": "motor",
            })
            self.assertIsNone(error)
            self.assertEqual(value["company"], company["normalized"])
            self.assertEqual(value["location"], "Málaga, España")
            self.assertEqual(value["pack"], "MOTOR")
            response = self.client.post("/enrich/batch", headers=self.headers, json={"companies": [
                {"company": company["normalized"]}, {"company": "   "},
            ]})
            self.assertEqual(response.status_code, 400)
            provider.assert_not_called()

    def test_places_quota_errors_and_malformed_results_stop_after_one_call(self):
        for name in ("zero_results", "quota", "denied", "missing_identity", "malformed_results"):
            with self.subTest(case=name), patch.object(self.worker, "GOOGLE_PLACES_API_KEY", "synthetic"):
                with patch.object(self.worker.requests, "get",
                                  return_value=FakeResponse(self.fixture["places"][name])) as provider:
                    self.assertIsNone(self.worker.search_place_by_company("Synthetic", "Madrid"))
                    provider.assert_called_once()
                    self.assertEqual(provider.call_args.kwargs["timeout"], 10)
                    self.assertFalse(provider.call_args.kwargs["allow_redirects"])

    def test_details_reject_missing_identity_without_provider_io(self):
        with patch.object(self.worker, "GOOGLE_PLACES_API_KEY", "synthetic"):
            with patch.object(self.worker.requests, "get") as provider:
                for place_id in (None, "", "   ", 42):
                    self.assertIsNone(self.worker.get_place_details(place_id))
                provider.assert_not_called()

    def test_partial_provider_data_preserves_response_provenance(self):
        with patch.object(self.worker, "GOOGLE_PLACES_API_KEY", "synthetic"), \
                patch.object(self.worker, "GOOGLE_PAGESPEED_API_KEY", "synthetic"), \
                patch.object(self.worker, "search_place_by_company",
                             return_value=self.fixture["places"]["minimal_ok"]["results"][0]), \
                patch.object(self.worker, "get_place_details",
                             return_value=self.fixture["place_details"]) as details, \
                patch.object(self.worker, "get_pagespeed_insights",
                             return_value=self.fixture["pagespeed_partial"]), \
                patch.object(self.worker, "get_web_signals",
                             return_value=self.fixture["web_partial"]):
            response = self.client.post("/enrich", headers=self.headers, json={
                "company": self.fixture["company"]["normalized"], "pack": "GUARDIAN",
                "website": "http://mock-providers:8080/v1/web",
            })
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertTrue(result["enriched"])
        self.assertEqual(result["score_boost"], 0)
        self.assertEqual(result["signals"]["google_places"]["name"], self.fixture["company"]["normalized"])
        self.assertEqual(result["signals"]["google_places"]["photos_count"], 0)
        self.assertEqual(result["signals"]["pagespeed"], self.fixture["pagespeed_partial"])
        self.assertEqual(result["signal_hash"], self.worker.hash_signals(result["signals"]))
        self.assertIsNotNone(datetime.fromisoformat(result["timestamp"]))
        details.assert_called_once_with("synthetic-place-v1")

    def test_provider_exceptions_are_sanitized_and_network_is_mocked(self):
        sensitive = RuntimeError("private-provider-key-must-not-leak")
        with patch.object(self.worker, "GOOGLE_PLACES_API_KEY", "synthetic"), \
                patch.object(self.worker, "GOOGLE_PAGESPEED_API_KEY", "synthetic"):
            with patch.object(self.worker.requests, "get", side_effect=sensitive) as provider:
                places = self.worker.search_place_by_company("Synthetic")
                pagespeed = self.worker.get_pagespeed_insights("http://mock-providers:8080/v1/web")
                web = self.worker.get_web_signals("http://mock-providers:8080/v1/web")
                self.assertEqual(provider.call_count, 3)
        for result in (places, pagespeed, web):
            self.assertNotIn("private-provider-key-must-not-leak", json.dumps(result))
        self.assertIsNone(places)
        self.assertIsNone(pagespeed)
        self.assertEqual(web["error"], "Provider enrichment unavailable")

    def test_fixture_is_synthetic_and_deterministic(self):
        serialized = json.dumps(self.fixture, ensure_ascii=False)
        self.assertNotIn("maps.googleapis.com", serialized)
        self.assertNotIn("googleapis.com/pagespeed", serialized)
        signals = self.fixture["web_partial"]
        self.assertEqual(self.worker.hash_signals(signals), self.worker.hash_signals(dict(signals)))


if __name__ == "__main__":
    main()
