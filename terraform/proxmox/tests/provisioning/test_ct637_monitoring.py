import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[2]
MONITORING = ROOT / "services/infra-sistenovo-qa/monitoring"
SCRIPT = MONITORING / "node-cgroup.sh"
sys.path.insert(0, str(ROOT / "scripts"))
from lxc_provisioning import render_monitoring


class CT637MonitoringTests(unittest.TestCase):
    def inventory(self):
        data = yaml.safe_load((ROOT / "inventory/services/infra-sistenovo-qa.yml").read_text())
        data = copy.deepcopy(data)
        data["service"]["ip"] = data["monitoring"]["scrape_ip"]
        return data

    def fixture(self, root, cpus=4):
        for name in ("etc", "proc", "sys/fs/cgroup"):
            (root / name).mkdir(parents=True, exist_ok=True)
        (root / "etc/hostname").write_text("infra-sistenovo-qa\n")
        rows = ["cpu 1 2 3 4"] + [f"cpu{index} 1 2 3 4" for index in range(cpus)]
        (root / "proc/stat").write_text("\n".join(rows) + "\n")
        (root / "sys/fs/cgroup/cpu.stat").write_text(
            "usage_usec 9391013523\nuser_usec 6331973931\nsystem_usec 3059039592\n"
        )

    def test_versioned_bundle_matches_current_inventory_renderer(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp)
            render_monitoring(self.inventory(), output, ROOT)
            for name in ("install-config.json", "node-cgroup.sh"):
                self.assertEqual((MONITORING / name).read_bytes(), (output / name).read_bytes(), name)
        config = json.loads((MONITORING / "install-config.json").read_text())
        self.assertEqual((config["ct_id"], config["cpu"], config["memory_mib"]), (637, 4, 6144))

    def test_four_cpu_cgroup_counters_are_exported_without_host_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            output = root / "metrics"
            result = subprocess.run(
                ["sh", str(SCRIPT), "--once"],
                env=dict(os.environ, PILOT_HOST_ROOT=str(root), PILOT_METRIC_DIR=str(output)),
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            text = (output / "lxc-cpu.prom").read_text()
            self.assertIn('ct_id="637"', text)
            self.assertIn("lxc_cpu_capacity_cores{ct_id=\"637\",resource_scope=\"lxc\",cpu_source=\"cgroup_v2\"} 4", text)
            self.assertIn("9391.013523", text)
            self.assertIn("lxc_cpu_collector_success", text)
            self.assertNotIn("node_cpu_seconds_total", text)
            self.assertFalse((output / "lxc-cpu.prom.tmp").exists())

    def test_cpu_count_mismatch_fails_closed_without_stale_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root, cpus=3)
            output = root / "metrics"
            result = subprocess.run(
                ["sh", str(SCRIPT), "--once"],
                env=dict(os.environ, PILOT_HOST_ROOT=str(root), PILOT_METRIC_DIR=str(output)),
                capture_output=True,
            )
            self.assertEqual(result.returncode, 2)
            self.assertFalse(output.exists())

    def test_installer_synchronizes_bundle_conditionally_before_standard_install(self):
        source = (MONITORING / "install.sh").read_text()
        sync = source.index("for file in install-config.json node-cgroup.sh", source.index("backup_needed=false") + 1)
        standard = source.index('python3 "$base/../bundle/install-monitoring.py"')
        self.assertLess(sync, standard)
        self.assertIn('if ! cmp -s "$base/$file" "$base/../bundle/$file"', source)
        self.assertIn('cp -a "$base/../bundle/install-config.json"', source)
        self.assertIn('backup="$(realpath "$base/..")/.rollback/cpu-', source)
        self.assertIn("--no-collector.cpu", (ROOT / "scripts/lxc_provisioning.py").read_text())

    def test_rollback_is_scoped_to_the_versioned_cpu_backup(self):
        source = (MONITORING / "rollback-cpu-contract.sh").read_text()
        self.assertIn('[[ "$backup" == /opt/ct637-monitoring/.rollback/cpu-* ]]', source)
        self.assertIn("systemctl start lxc-cpu.service", source)
        self.assertNotIn("docker", source)
        self.assertNotIn("pct ", source)


if __name__ == "__main__":
    unittest.main()
