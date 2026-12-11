#!/usr/bin/env python3
"""Unit tests for scripts/validate-monitoring-catalogs.py."""
from __future__ import annotations

import copy
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/validate-monitoring-catalogs.py"
SPEC = importlib.util.spec_from_file_location("validate_monitoring_catalogs", SCRIPT)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MOD)


class ValidateMonitoringCatalogsTests(unittest.TestCase):
    def setUp(self) -> None:
        prom = ROOT / "services/infra-prom/config"
        self.nodes = json.loads((prom / "targets/node-exporter.json").read_text())
        self.cad = json.loads((prom / "targets/cadvisor.json").read_text())
        self.services = MOD.load_inventory(ROOT / "inventory/services")
        import yaml
        self.rules = {
            p.name: yaml.safe_load(p.read_text())
            for p in (prom / "rules").glob("*inventory*.yml")
        }

    def test_repository_catalogs_are_valid(self) -> None:
        MOD.validate_catalogs(self.nodes, self.cad, self.services, self.rules)

    def test_rejects_metric_source_confused_with_target_contract(self) -> None:
        nodes = copy.deepcopy(self.nodes)
        target = next(g for g in nodes if g["labels"]["service"] == "infra-agent-memory")
        target["labels"]["cpu_contract"] = "lxc_cgroup_v2_textfile"
        with self.assertRaisesRegex(ValueError, "Non-canonical cpu_contract"):
            MOD.validate_catalogs(nodes, self.cad, self.services, self.rules)

    def test_rejects_verified_inventory_service_missing_from_git(self) -> None:
        nodes = [g for g in self.nodes if g["labels"]["service"] != "infra-agent-memory"]
        with self.assertRaisesRegex(ValueError, "missing from node-exporter.json"):
            MOD.validate_catalogs(nodes, self.cad, self.services, self.rules)

    def test_rejects_docker_service_without_cadvisor(self) -> None:
        cad = [g for g in self.cad if g["labels"]["service"] != "infra-agent-memory"]
        with self.assertRaisesRegex(ValueError, "missing from cadvisor.json"):
            MOD.validate_catalogs(self.nodes, cad, self.services, self.rules)

    def test_rejects_unknown_service_outside_inventory(self) -> None:
        nodes = copy.deepcopy(self.nodes)
        nodes[0]["labels"]["service"] = "pve-host-physical-fallback"
        with self.assertRaisesRegex(ValueError, "Unknown service"):
            MOD.validate_catalogs(nodes, self.cad, self.services, self.rules)


if __name__ == "__main__":
    unittest.main()
