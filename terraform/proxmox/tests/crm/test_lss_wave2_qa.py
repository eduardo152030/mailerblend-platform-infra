import importlib.util
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import yaml

ROOT = Path(__file__).resolve().parents[2]
LSS = ROOT / "services/infra-sistenovo-qa/lss"
DOCS = ROOT / "docs/projects/linkedin-stealth-sourcing"


def load_yaml(name):
    return yaml.safe_load((LSS / name).read_text())


class CandidateContractTests(unittest.TestCase):
    def test_project_service_volume_and_database_boundaries(self):
        data = load_yaml("compose.yml")
        self.assertEqual(data["name"], "lss-integrated-qa")
        expected = {"crm-postgres", "n8n-postgres", "auth", "crm-api", "crm-ui",
                    "n8n", "signals-worker", "redis", "mailpit", "mock-providers",
                    "result-exporter", "router", "e2e-runner"}
        self.assertTrue(expected.issubset(data["services"]))
        for volume in data["volumes"].values():
            self.assertTrue(volume["name"].startswith("lss_"))
            self.assertNotIn("sistenovo", volume["name"])
        text = (LSS / "compose.yml").read_text()
        for database in ("lss_crm_qa", "lss_n8n_qa"):
            self.assertIn(database, text)
        self.assertNotIn("sistenovo-crm-qa_qa_postgres", text)
        self.assertNotIn("POSTGRES_DB: sistenovo_qa", text)

    def test_networks_ports_and_resource_limits(self):
        data = load_yaml("compose.yml")
        self.assertTrue(data["networks"]["backend"]["internal"])
        for network in data["networks"].values():
            self.assertFalse(network["enable_ipv6"])
        for name, service in data["services"].items():
            self.assertIn("mem_limit", service, name)
            self.assertIn("cpus", service, name)
            self.assertEqual(service["restart"], "no", name)
            self.assertNotIn("network_mode", service)
            if name != "router":
                self.assertNotIn("ports", service, name)
        for port in data["services"]["router"]["ports"]:
            self.assertTrue(port.startswith("127.0.0.1:"), port)
        self.assertEqual(data["services"]["e2e-runner"]["profiles"], ["e2e"])

    def test_no_mutable_production_or_browser_automation_configuration(self):
        for name in ("compose.yml", "compose.rehearsal.yml", "mock.Dockerfile"):
            text = (LSS / name).read_text().lower()
            self.assertNotIn(":latest", text)
            self.assertNotIn("playwright", text)
            self.assertNotIn("linkedin-worker", text)
            self.assertNotIn("docker.sock", text)
            for address in ("192.168.1.118", "192.168.1.119", "192.168.1.120"):
                self.assertNotIn(address, text)
        self.assertNotIn("flush ruleset", (LSS / "isolation.nft").read_text())

    def test_rehearsal_is_separate_and_internal(self):
        data = load_yaml("compose.rehearsal.yml")
        self.assertEqual(data["name"], "lss-migration-rehearsal")
        self.assertEqual(data["volumes"]["rehearsal_pg"]["name"], "lss_rehearsal_pg")
        self.assertTrue(data["networks"]["rehearsal"]["internal"])
        self.assertFalse(data["networks"]["rehearsal"]["enable_ipv6"])
        self.assertNotIn("ports", data["services"]["postgres"])

    def test_monitoring_and_required_documents_parse(self):
        alerts = yaml.safe_load((LSS / "monitoring/alerts.yml").read_text())
        scrape = yaml.safe_load((LSS / "monitoring/prometheus-scrape.yml").read_text())
        names = {rule["alert"] for group in alerts["groups"] for rule in group["rules"]}
        self.assertIn("LSSQAIsolationFailure", names)
        self.assertIn("LSSQAUnexpectedExternalAction", names)
        self.assertEqual(len(scrape["scrape_configs"]), 3)
        for name in ("LSS-QA-ARCHITECTURE.md", "CT637-QA-QUALIFICATION.md",
                     "CT637-CAPACITY-ASSESSMENT.md", "QA-ISOLATION-MATRIX.md",
                     "QA-DEPLOYMENT-RUNBOOK.md", "QA-ROLLBACK-RUNBOOK.md",
                     "WAVE1-QA-ACCEPTANCE.md"):
            self.assertTrue((DOCS / name).is_file(), name)
        qualification = (DOCS / "CT637-QA-QUALIFICATION.md").read_text()
        self.assertIn("CT637 QUALIFIED SUBJECT TO RESOURCE EXPANSION", qualification)

    def test_shell_initializer_syntax(self):
        result = subprocess.run(["sh", "-n", str(LSS / "initialize-crm.sh")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


class MockProviderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("lss_mock", LSS / "mock_provider.py")
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)
        cls.server = cls.module.ThreadingHTTPServer(("127.0.0.1", 0), cls.module.Handler)
        cls.server.mode = "mock"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def get(self, path):
        try:
            with urlopen(self.base + path, timeout=3) as response:
                return response.status, json.load(response)
        except HTTPError as error:
            return error.code, json.load(error)

    def test_synthetic_packs_and_provider_fixtures(self):
        for pack in ("GUARDIAN", "MOTOR", "FORTALEZA"):
            status, body = self.get("/v1/discovery?pack=" + pack)
            self.assertEqual(status, 200)
            self.assertEqual(body["leads"][0]["pack"], pack)
            self.assertEqual(body["leads"][0]["verification"], "UNVERIFIED")
        for path in ("/v1/google-places/textsearch", "/v1/pagespeed", "/v1/calcom/availability"):
            self.assertEqual(self.get(path)[0], 200)

    def test_linkedin_is_denied_and_journaled(self):
        status, body = self.get("/v1/linkedin")
        self.assertEqual(status, 403)
        self.assertFalse(body["action_executed"])
        _, journal = self.get("/v1/journal")
        self.assertGreaterEqual(journal["calls"]["prohibited_external"], 1)

    def test_result_metrics_fail_closed_when_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            metrics = self.module.result_metrics(Path(directory) / "missing.json")
            self.assertIn("lss_qa_e2e_pass 0", metrics)
            self.assertIn("lss_qa_isolation_failures 1", metrics)


class ManifestTests(unittest.TestCase):
    def components(self, tag="candidate"):
        return [f"{name}={'a' * 40}={tag if tag == 'latest' else tag + '-' + name}=local/{name}@sha256:{'b' * 64}"
                for name in ("crm-api", "crm-ui", "n8n", "signals-worker", "mock", "e2e")]

    def run_packager(self, output, source, components):
        command = ["python3", str(LSS / "package_artifacts.py"), "--output", str(output),
                   "--input", str(source), "--build-config", "linux/amd64,locked",
                   "--migration-version", "28", "--compose-version", "lss-compose-v1",
                   "--workflow-export-version", "lss-workflows-v1",
                   "--fixture-version", "lss-synthetic-v1", "--source-date-epoch", "0"]
        for component in components:
            command += ["--component", component]
        return subprocess.run(command, capture_output=True, text=True)

    def test_manifest_is_complete_and_deterministic(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "candidate.yml"
            source.write_text("name: synthetic\n")
            first, second = Path(directory) / "one.json", Path(directory) / "two.json"
            for output in (first, second):
                result = self.run_packager(output, source, self.components())
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(first.read_bytes(), second.read_bytes())
            data = json.loads(first.read_text())
            self.assertEqual(len(data["components"]), 6)
            self.assertEqual(data["source_date_utc"], "1970-01-01T00:00:00Z")
            self.assertEqual(len(data["manifest_payload_sha256"]), 64)

    def test_manifest_rejects_latest(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "candidate.yml"
            source.write_text("name: synthetic\n")
            result = self.run_packager(Path(directory) / "bad.json", source,
                                       self.components(tag="latest"))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("immutable non-latest", result.stderr)


if __name__ == "__main__":
    unittest.main()
