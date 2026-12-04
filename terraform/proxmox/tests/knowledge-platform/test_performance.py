import importlib.util
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


spec = importlib.util.spec_from_file_location(
    "performance_baseline", ROOT / "scripts/knowledge-platform/performance-baseline.py",
)
baseline = importlib.util.module_from_spec(spec)
spec.loader.exec_module(baseline)


class PerformanceBaselineTests(unittest.TestCase):
    def test_safe_url_removes_query_and_fragment(self):
        self.assertEqual(
            baseline.safe_url("https://example.test/path?sig=secret#fragment"),
            "https://example.test/path",
        )

    def test_percentiles_are_bounded_and_sorted(self):
        result = baseline.percentiles([0.1, 0.3, 0.2])
        self.assertEqual(result["count"], 3)
        self.assertEqual(result["min_ms"], 100.0)
        self.assertEqual(result["p50_ms"], 200.0)
        self.assertEqual(result["p95_ms"], 300.0)

    def test_gzip_is_scoped_to_drawio(self):
        drawio = read("services/infra-diagrams/edge/nginx.conf")
        knowledge = read("services/infra-knowledge/edge/nginx.conf")
        for directive in ("gzip on;", "gzip_vary on;", "gzip_comp_level 3;",
                          "gzip_min_length 1024;", "gzip_proxied any;"):
            self.assertIn(directive, drawio)
        self.assertIn("application/javascript", drawio)
        self.assertIn("image/svg+xml", drawio)
        self.assertNotIn("gzip on;", knowledge)
        self.assertNotIn("gzip_static", drawio)
        self.assertNotIn("expires ", drawio)

    def test_nginx_logs_include_timing_without_query_strings(self):
        content = read("services/infra-knowledge/edge/nginx.conf")
        self.assertIn("log_format knowledge_access", content)
        for field in ("request_time", "upstream_connect_time",
                      "upstream_header_time", "upstream_response_time"):
            self.assertIn(field, content)
        self.assertNotIn("$args", content)
        self.assertNotIn("$query_string", content)

    def test_drawio_pilot_excludes_log_instrumentation(self):
        content = read("services/infra-diagrams/edge/nginx.conf")
        self.assertIn("log_format drawio_access '$remote_addr $request_method $uri $status';", content)
        self.assertNotIn("request_time", content)
        self.assertNotIn("upstream_response_time", content)

    def test_probe_emits_duration_atomically(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            fake = root / "bin"
            output = root / "metrics"
            fake.mkdir()
            output.mkdir()
            (fake / "hostname").write_text("#!/bin/sh\necho infra-diagrams\n", encoding="utf-8")
            (fake / "curl").write_text("#!/bin/sh\nprintf draw.io\n", encoding="utf-8")
            (fake / "hostname").chmod(0o755)
            (fake / "curl").chmod(0o755)
            env = os.environ.copy()
            env["PATH"] = str(fake) + os.pathsep + env["PATH"]
            env["KNOWLEDGE_HEALTH_DIRECTORY"] = str(output)
            subprocess.run(
                ["bash", str(ROOT / "services/common/knowledge-health/probe.sh")],
                check=True, env=env, capture_output=True, text=True, timeout=10,
            )
            metric = (output / "knowledge-health.prom").read_text(encoding="utf-8")
            self.assertIn("knowledge_app_probe_success 1", metric)
            self.assertIn("knowledge_app_probe_timestamp_seconds", metric)
            match = re.search(r"^knowledge_app_probe_duration_seconds ([0-9.]+)$", metric, re.M)
            self.assertIsNotNone(match)
            self.assertGreaterEqual(float(match.group(1)), 0.0)
            self.assertEqual(list(output.glob(".knowledge-health.*")), [])

    def test_deploy_recipe_is_idempotent_and_has_rollback(self):
        content = read("scripts/knowledge-platform/apply-nginx-performance.sh")
        for required in ("cmp -s", "cp -p", "nginx -t", "kill -s HUP",
                         "trap restore ERR", "rollback"):
            self.assertIn(required, content)
        self.assertIn('cp "$candidate" "$current"', content)
        self.assertNotIn('install -m 644 "$candidate" "$current"', content)
        for forbidden in ("docker exec", "docker compose exec", "pct set", "systemctl restart"):
            self.assertNotIn(forbidden, content)

    def test_orchestrator_uses_strict_transport_and_preserves_backups(self):
        content = read("scripts/knowledge-platform/deploy-performance.sh")
        self.assertIn("UserKnownHostsFile=$HOME/.ssh/known_hosts", content)
        self.assertIn("StrictHostKeyChecking=yes", content)
        self.assertIn("BatchMode=yes", content)
        self.assertIn("pct push", content)
        self.assertIn("probe-backup", content)
        self.assertIn("rollback-probe", content)
        self.assertIn("if ! verify_gzip", content)
        self.assertIn("recreate", content)
        self.assertIn("content-encoding: gzip", content)
        for forbidden in ("StrictHostKeyChecking=no", "UserKnownHostsFile=/dev/null",
                          "pct shell", "docker exec", "rm -rf"):
            self.assertNotIn(forbidden, content)

    def test_install_checks_duration_metric(self):
        content = read("services/common/knowledge-health/install.sh")
        self.assertIn("knowledge_app_probe_duration_seconds", content)
        self.assertIn("knowledge_app_probe_success", content)


if __name__ == "__main__":
    unittest.main()
