#!/usr/bin/env python3
"""Validate Node Exporter/cAdvisor catalogs against inventory and CPU contract.

Read-only repository validation; performs no network calls. Ensures no target
uses a non-canonical cpu_contract label (e.g. confusing metric cpu_source with
the target cpu_contract) and that verified services are fully represented.
"""
from __future__ import annotations

import ipaddress
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_CPU_CONTRACT = "lxc_cgroup_v1"


def load_inventory(inventory_dir: Path) -> dict[str, dict[str, Any]]:
    services: dict[str, dict[str, Any]] = {}
    for path in sorted(inventory_dir.glob("*.yml")):
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        svc = data.get("service") or {}
        mon = data.get("monitoring") or {}
        ssh = data.get("ssh") or (data.get("provisioning") or {}).get("ssh") or {}
        name = svc.get("name")
        if not name:
            continue
        if name in services:
            raise ValueError(f"Duplicate service in inventory: {name}")
        ip = str(ipaddress.ip_interface(svc["ip"]).ip) if svc.get("ip") else None
        services[name] = {
            "vmid": str(svc["vmid"]) if svc.get("vmid") is not None else None,
            "ip": ip,
            "node_exporter": bool(mon.get("node_exporter")),
            "docker": bool(mon.get("docker")),
            "verified": str(ssh.get("state", "")).strip().lower() == "verified",
        }
    return services


def validate_catalogs(
    node_groups: list[dict[str, Any]],
    cadvisor_groups: list[dict[str, Any]],
    services: dict[str, dict[str, Any]],
    rule_files: dict[str, Any] | None = None,
) -> None:
    seen_addresses: set[str] = set()
    seen_services: set[str] = set()
    node_by_service: dict[str, dict[str, Any]] = {}
    for group in node_groups:
        targets, labels = group.get("targets"), group.get("labels") or {}
        if not isinstance(targets, list) or len(targets) != 1:
            raise ValueError("Each node-exporter entry must have exactly one target")
        address = targets[0]
        if address in seen_addresses:
            raise ValueError(f"Duplicate node-exporter target: {address}")
        seen_addresses.add(address)
        if labels.get("job") != "node_exporter" or not labels.get("service") or not labels.get("vmid"):
            raise ValueError(f"Invalid node-exporter identity labels: {address}")
        if labels.get("cpu_contract") != EXPECTED_CPU_CONTRACT:
            raise ValueError(
                f"Non-canonical cpu_contract {labels.get('cpu_contract')!r} on {address}; "
                f"expected {EXPECTED_CPU_CONTRACT!r}"
            )
        service = labels["service"]
        if service in seen_services:
            raise ValueError(f"Duplicate node-exporter service: {service}")
        seen_services.add(service)
        node_by_service[service] = labels
        if service not in services:
            raise ValueError(f"Unknown service in node-exporter.json (not in inventory): {service}")
        if service in services:
            inv = services[service]
            if inv["ip"] and address != f"{inv['ip']}:9100":
                raise ValueError(f"Target IP mismatch for {service}: {address}")
            if inv["vmid"] and labels["vmid"] != inv["vmid"]:
                raise ValueError(f"VMID mismatch for {service}: {labels['vmid']} != {inv['vmid']}")

    # Verified inventory services must be present in versioned catalogs.
    for service, inv in services.items():
        if inv["node_exporter"] and inv["verified"] and service not in node_by_service:
            raise ValueError(f"Verified service {service} (vmid {inv['vmid']}) missing from node-exporter.json")

    cad_by_service = {g["labels"]["service"]: g for g in cadvisor_groups}
    for service, labels in node_by_service.items():
        inv = services.get(service)
        if inv and inv["docker"] and service not in cad_by_service:
            raise ValueError(f"Docker service {service} missing from cadvisor.json")
    if rule_files is not None:
        for service, inv in services.items():
            if not (inv["verified"] and inv["node_exporter"]):
                continue
            records = {
                (r.get("record"), r.get("labels", {}).get("ct_id")): r.get("labels", {})
                for doc in rule_files.values()
                for g in (doc or {}).get("groups", [])
                for r in g.get("rules", [])
                if r.get("labels", {}).get("service") == service
            }
            if ("lxc:cpu_inventory:expected", inv["vmid"]) not in records:
                raise ValueError(f"Missing lxc:cpu_inventory:expected rule for {service} (ct_id {inv['vmid']})")
            if inv["docker"] and ("lxc:cadvisor:required", inv["vmid"]) not in records:
                raise ValueError(f"Missing lxc:cadvisor:required rule for {service} (ct_id {inv['vmid']})")


def main() -> int:
    prom = ROOT / "services/infra-prom/config"
    services = load_inventory(ROOT / "inventory/services")
    nodes = json.loads((prom / "targets/node-exporter.json").read_text(encoding="utf-8"))
    cad = json.loads((prom / "targets/cadvisor.json").read_text(encoding="utf-8"))
    rule_files = {
        p.name: yaml.safe_load(p.read_text(encoding="utf-8"))
        for p in (prom / "rules").glob("*inventory*.yml")
    }
    validate_catalogs(nodes, cad, services, rule_files)
    print(f"OK: {len(nodes)} node-exporter targets validated against inventory and {EXPECTED_CPU_CONTRACT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
