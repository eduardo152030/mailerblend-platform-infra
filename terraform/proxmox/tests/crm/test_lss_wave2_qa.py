import hashlib
import importlib.util
import json
import subprocess
import tempfile
from argparse import Namespace
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import urlopen

import yaml

ROOT = Path(__file__).resolve().parents[2]
LSS = ROOT / "services/infra-sistenovo-qa/lss"
DOCS = ROOT / "docs/projects/linkedin-stealth-sourcing"


def load_yaml(name):
    return yaml.safe_load((LSS / name).read_text())


class CandidateContractTests(unittest.TestCase):
    def test_manual_commercial_workflow_has_only_qa_upstreams(self):
        path = LSS / "workflows/commercial-discovery-qa.json"
        workflow = json.loads(path.read_text())
        self.assertFalse(workflow["active"])
        nodes = workflow["nodes"]
        self.assertEqual(len(nodes), 6)
        self.assertEqual([node["type"] for node in nodes if node["type"].endswith("Trigger")],
                         ["n8n-nodes-base.manualTrigger"])
        requests = [node for node in nodes if node["type"] == "n8n-nodes-base.httpRequest"]
        self.assertEqual([(node["parameters"].get("method", "GET"), node["parameters"]["url"])
                          for node in requests],
                         [("GET", "http://mock-providers:8080/v1/discovery"),
                          ("POST", "http://signals-worker:3001/enrich/places")])
        self.assertTrue(all("credentials" not in node for node in nodes))
        self.assertEqual(requests[1]["parameters"]["genericAuthType"], "httpHeaderAuth")
        config = load_yaml("compose.yml")
        prefix = config["services"]["n8n"]["environment"]["N8N_PATH"]
        router = (LSS / "router.conf").read_text()
        self.assertIn(f"location {prefix} {{", router)
        self.assertIn("proxy_pass http://n8n:5678/;", router)

    def test_private_https_batches_only_change_lss_names(self):
        path = LSS / "private-https"
        create = json.loads((path / "route53-create.json").read_text())["Changes"]
        rollback = json.loads((path / "route53-rollback.json").read_text())["Changes"]
        records = [{"Name": hostname, "Type": "A", "TTL": 300,
                    "ResourceRecords": [{"Value": "192.168.1.71"}]}
                   for hostname in ("qa-lss.mailerblend.com.", "qa-n8n.mailerblend.com.")]
        self.assertEqual(create, [{"Action": "CREATE", "ResourceRecordSet": record}
                                  for record in records])
        self.assertEqual(rollback, [{"Action": "DELETE", "ResourceRecordSet": record}
                                    for record in records])
        overlay = yaml.safe_load((path / "compose.yml").read_text())["services"]
        self.assertEqual(set(overlay), {"router", "auth", "crm-api", "n8n"})
        self.assertEqual(overlay["router"]["ports"], ["192.168.1.74:18497:8443"])
        self.assertNotIn("GOTRUE_JWT_ISSUER", overlay["auth"]["environment"])
        self.assertNotIn("CRM_AUTH_ISSUER", overlay["crm-api"]["environment"])
        self.assertEqual(overlay["n8n"]["environment"]["N8N_DIAGNOSTICS_ENABLED"], "false")
        self.assertEqual(overlay["n8n"]["environment"]["DB_POSTGRESDB_POOL_SIZE"], "4")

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

    def test_worker_uses_only_dedicated_synthetic_provider_configuration(self):
        worker = load_yaml("compose.yml")["services"]["signals-worker"]["environment"]
        self.assertEqual(worker["LSS_PROVIDER_MODE"], "qa")
        self.assertEqual(worker["LSS_QA_GOOGLE_PLACES_BASE_URL"],
                         "http://mock-providers:8080/v1/google-places")
        self.assertEqual(worker["LSS_QA_PAGESPEED_URL"], "http://mock-providers:8080/v1/pagespeed")
        self.assertIn("LSS_QA_PROVIDER_KEY", worker)
        self.assertNotIn("GOOGLE_PLACES_KEY", worker)
        self.assertNotIn("PAGESPEED_KEY", worker)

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
                     "QA-LIFECYCLE-RUNBOOK.md", "CT637-BACKUP-RESTORATION-PLAN.md",
                     "SISTENOVO-QA-REGRESSION-BASELINE.md", "LSS-WAVE1-WAVE2-DEPENDENCY-MATRIX.md",
                     "LSS-INDEPENDENT-REVIEW-HANDOFFS.md", "WAVE1-QA-ACCEPTANCE.md"):
            self.assertTrue((DOCS / name).is_file(), name)
        preservation = json.loads((DOCS / "CT637-PRESERVATION-MANIFEST.json").read_text())
        self.assertEqual(preservation["static_preservation_checks"]["protected_volume"],
                         "sistenovo-crm-qa_qa_postgres")
        self.assertEqual(len(preservation["docker"]["containers"]), 11)
        plan_evidence = json.loads((DOCS / "CT637-TERRAFORM-PLAN-EVIDENCE.json").read_text())
        self.assertEqual(plan_evidence["gate_result"].split(":")[0], "PREPARED FOR INDEPENDENT REVIEW")
        self.assertEqual(plan_evidence["plan_summary"], {"add": 0, "change": 1, "destroy": 0})
        qualification = (DOCS / "CT637-QA-QUALIFICATION.md").read_text()
        self.assertIn("CT637 QUALIFIED SUBJECT TO RESOURCE EXPANSION", qualification)

    def test_shell_initializer_syntax(self):
        result = subprocess.run(["sh", "-n", str(LSS / "initialize-crm.sh")],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_router_strips_the_external_gotrue_prefix(self):
        router = (LSS / "router.conf").read_text()
        self.assertIn("location /auth/v1/", router)
        self.assertIn("proxy_pass http://auth:9999/;", router)
        self.assertNotIn("proxy_pass http://auth:9999;", router)
        self.assertIn("location /_svc/", router)
        self.assertEqual(router.count("proxy_pass http://crm-api:8080/;"), 2)
        https_runner = (LSS / "https_route_acceptance.py").read_text()
        self.assertIn("ssl.create_default_context()", https_runner)
        self.assertNotIn("_create_unverified_context", https_runner)
        self.assertIn('"/_svc/ready": 200', https_runner)
        self.assertIn('"/auth/v1/health": 404', https_runner)
        self.assertIn("UI fallback detected instead of JSON API", https_runner)
        browser = (LSS / "workspace_browser_acceptance.py").read_text()
        self.assertNotIn("ignore_https_errors", browser)
        self.assertNotIn("StrictHostKeyChecking=no", browser)
        self.assertNotIn("print(secret", browser)
        self.assertIn("Direct external browser request detected", browser)
        ui_volumes = load_yaml("compose.yml")["services"]["crm-ui"]["volumes"]
        self.assertIn("/opt/lss-qa/lss-runtime-auth.js:/usr/share/nginx/html/runtime-auth.js:ro", ui_volumes)
        mint = (LSS / "mint_qa_anon_jwt.py").read_text()
        self.assertNotIn("print(token", mint)
        self.assertNotIn("print(secret", mint)
        self.assertIn('"role": "anon"', mint)
        self.assertIn('"aud": "authenticated"', mint)
        self.assertIn("window.sistenovoQaAnon", mint)
        session = (ROOT / "services/infra-composable-crm/compose/crm-ui/crm-core-main/src/lib/crm-session.ts").read_text()
        self.assertIn("https://qa-lss.mailerblend.com", session)
        index = (ROOT / "services/infra-composable-crm/compose/crm-ui/crm-core-main/index.html").read_text()
        self.assertLess(index.index("/runtime-auth.js"), index.index("/src/main.tsx"))
        nginx = (ROOT / "services/infra-composable-crm/compose/crm-ui/nginx.conf").read_text()
        self.assertIn("location = /runtime-auth.js", nginx)
        smoke = (LSS / "existing_crm_browser_smoke.py").read_text()
        self.assertIn("viewer_status", smoke)
        self.assertIn("admin_status", smoke)
        self.assertIn("Synthetic GUARDIAN knowledge", smoke)
        self.assertIn("Deployed UI revision does not match", smoke)
        self.assertTrue((LSS / "synthetic_kb_seed.sql").is_file())

    def test_atomic_import_migration_hash_matches_the_reviewed_sql(self):
        runner = (LSS / "apply_atomic_import_qa.py").read_text()
        expected = runner.split('EXPECTED_SHA256 = "', 1)[1].split('"', 1)[0]
        migration = ROOT / "services/infra-composable-crm/database-schemas/30_linkedin_atomic_import.sql"
        actual = hashlib.sha256(migration.read_bytes()).hexdigest()
        self.assertEqual(expected, actual)
        self.assertIn('args.acknowledge != f"{expected_project}:atomic-import-30"', runner)
        self.assertIn("pg_dump", runner)
        api_environment = load_yaml("compose.yml")["services"]["crm-api"]["environment"]
        self.assertEqual(api_environment["CRM_LINKEDIN_IMPORT_TOKEN"],
                         "${LSS_CRM_LINKEDIN_IMPORT_SECRET:?dedicated LinkedIn service token required}")


class LifecycleContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("lss_lifecycle", LSS / "lifecycle.py")
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.env = Path(self.temporary.name) / "qa.env"
        self.env.write_text("SYNTHETIC_ONLY=1\n")
        self.env.chmod(0o600)

    def tearDown(self):
        self.temporary.cleanup()

    def invoke(self, action="down", project="lss-integrated-qa", compose="compose.yml", extra=()):
        command = ["python3", str(LSS / "lifecycle.py"), action, "--project", project,
                   "--compose-file", str(LSS / compose), "--project-dir", str(LSS),
                   "--env-file", str(self.env), "--dry-run", *extra]
        return subprocess.run(command, capture_output=True, text=True)

    def test_integrated_up_is_scoped_and_preserves_data(self):
        result = self.invoke("up")
        self.assertEqual(result.returncode, 0, result.stderr)
        descriptor, rendered = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(descriptor["contract"]["project"], "lss-integrated-qa")
        self.assertIn("e2e-runner", descriptor["contract"]["services"])
        self.assertIn("lss-integrated-backend", descriptor["contract"]["networks"])
        self.assertIn("lss_crm_postgres", descriptor["contract"]["volumes"])
        command = rendered["command"]
        self.assertEqual(command[:3], ["docker", "compose", "--project-name"])
        self.assertIn("--no-build", command)
        self.assertNotIn("--volumes", command)
        for forbidden in ("prune", "system", "--all", "docker.sock"):
            self.assertNotIn(forbidden, command)

    def test_private_https_lifecycle_retains_overlay_only_when_enabled(self):
        marker = Path(self.temporary.name) / "enabled"
        with patch.object(self.module, "PRIVATE_HTTPS_STATE", marker):
            args = Namespace(project="lss-integrated-qa", profile="e2e", action="up")
            command = lambda: self.module.command(args, {}, LSS / "compose.yml", self.env)
            self.assertNotIn(str(LSS / "private-https/compose.yml"), command())
            marker.touch()
            self.assertIn(str(LSS / "private-https/compose.yml"), command())
            args.project = "lss-migration-rehearsal"
            self.assertNotIn(str(LSS / "private-https/compose.yml"), command())

    def test_protected_projects_paths_and_integrated_data_deletion_fail(self):
        protected = self.invoke(project="sistenovo-crm-qa")
        self.assertNotEqual(protected.returncode, 0)
        self.assertIn("protected or unknown", protected.stderr)
        wrong_path = subprocess.run([
            "python3", str(LSS / "lifecycle.py"), "down", "--project", "lss-integrated-qa",
            "--compose-file", str(LSS / "compose.yml"), "--project-dir", self.temporary.name,
            "--env-file", str(self.env), "--dry-run"], capture_output=True, text=True)
        self.assertNotEqual(wrong_path.returncode, 0)
        deletion = self.invoke(extra=("--delete-data",))
        self.assertNotEqual(deletion.returncode, 0)
        self.assertIn("data deletion requires", deletion.stderr)

    def test_rehearsal_volume_deletion_requires_exact_identity(self):
        denied = self.invoke(project="lss-migration-rehearsal", compose="compose.rehearsal.yml",
                             extra=("--delete-data",))
        self.assertNotEqual(denied.returncode, 0)
        approved = self.invoke(project="lss-migration-rehearsal", compose="compose.rehearsal.yml",
                               extra=("--delete-data", "--approve-disposable-data",
                                      "lss-migration-rehearsal:lss_rehearsal_pg"))
        self.assertEqual(approved.returncode, 0, approved.stderr)
        command = json.loads(approved.stdout.splitlines()[1])["command"]
        self.assertEqual(command[-2:], ["down", "--volumes"])
        self.assertIn("lss-migration-rehearsal", command)
        self.assertNotIn("sistenovo-crm-qa_qa_postgres", command)

    def test_static_contracts_match_compose_and_heavy_lock_is_exclusive(self):
        for project, contract in self.module.CONTRACTS.items():
            data = load_yaml(contract["file"])
            self.assertEqual(set(contract["services"]), set(data["services"]))
            actual_volumes = {value["name"] for value in data["volumes"].values()}
            self.assertEqual(set(contract["volumes"]), actual_volumes)
        with self.module.exclusive_heavy_workload(True):
            with self.assertRaises(ValueError):
                with self.module.exclusive_heavy_workload(True):
                    pass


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
        for path in ("/v1/google-places/textsearch", "/v1/google-places/textsearch/json",
                     "/v1/google-places/details/json", "/v1/pagespeed", "/v1/calcom/availability"):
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


    def test_crm_ui_healthcheck_uses_actual_listener(self):
        data = load_yaml("compose.yml")
        self.assertEqual(data["services"]["crm-ui"]["healthcheck"]["test"][-1],
                         "http://127.0.0.1:8080/healthz")
        self.assertIn("/home/node/.cache:size=128m,mode=0700,uid=1000,gid=1000", data["services"]["n8n"]["tmpfs"])
        router = (ROOT / "services/infra-sistenovo-qa/lss/router.conf").read_text()
        self.assertIn("proxy_pass http://crm-ui:8080;", router)
        self.assertIn("127.0.0.1:18099:8083", data["services"]["router"]["ports"])
        isolation = (ROOT / "services/infra-sistenovo-qa/lss/runtime_isolation.sh").read_text()
        self.assertIn("DOCKER-USER", isolation)
        self.assertIn("trap restore EXIT", isolation)
        self.assertNotIn("flush table", isolation)
        self.assertEqual(data["services"]["result-exporter"]["healthcheck"]["timeout"], "5s")


if __name__ == "__main__":
    unittest.main()
