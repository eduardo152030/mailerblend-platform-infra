#!/usr/bin/env python3
"""Merge only CT638 targets and inventory into the live Prometheus catalogue."""
import argparse
import importlib.util
import fcntl
import json
from pathlib import Path
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import urlopen

spec = importlib.util.spec_from_file_location("activation", Path(__file__).with_name("activate-monitoring-632-635.py"))
activation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(activation)
ROOT = activation.ROOT
SERVICE = "infra-sistenovo-edge"
TARGETS = {
    "node-exporter.json": {"192.168.1.138:9100"},
    "cadvisor.json": {"192.168.1.138:8085"},
    "blackbox.json": {"https://data.sistenovo.es/healthz", "https://data-preview.sistenovo.es/healthz"},
}


def query(expr):
    with urlopen("http://127.0.0.1:9090/api/v1/query?" + urlencode({"query": expr}), timeout=5) as response:
        return json.load(response)["data"]["result"]


def accepted():
    expressions = (
        ('up{vmid="638"} == 1', 4),
        ('probe_success{vmid="638"} == 1', 2),
        ('probe_http_status_code{vmid="638"} == 200', 2),
        ('lxc:cpu_inventory:expected{ct_id="638",service="infra-sistenovo-edge"} == 1', 1),
    )
    return all(len(query(expr)) == count for expr, count in expressions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo_config", type=Path)
    args = parser.parse_args()
    assert Path("/etc/hostname").read_text().strip() == "infra-prom"
    parent = ROOT.parent / ".rollback"
    parent.mkdir(mode=0o700, exist_ok=True)
    with (parent / "ct638.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        baseline = activation.health()
        changes = {}
        for file, addresses in TARGETS.items():
            dest = ROOT / "targets" / file
            old = json.loads(dest.read_bytes())
            source = json.loads((args.repo_config / "targets" / file).read_bytes())
            rows = [r for r in source if r["labels"].get("vmid") == "638"]
            assert len(rows) == len(addresses)
            assert all(len(r["targets"]) == 1 and r["labels"]["service"] == SERVICE for r in rows)
            assert {r["targets"][0] for r in rows} == addresses
            for row in rows:
                collisions = [r for r in old if row["targets"][0] in r["targets"]]
                if collisions != [row]:
                    assert not collisions, f"Existing target differs: {row['targets'][0]}"
                    old.append(row)
                    changes[dest] = (json.dumps(old, indent=2) + "\n").encode()
        rule = Path("rules/ct638-inventory.yml")
        dest = ROOT / rule
        candidate = (args.repo_config / rule).read_bytes()
        if dest.exists():
            assert dest.read_bytes() == candidate
        else:
            changes[dest] = candidate
        if not changes:
            assert accepted()
            print("CT638: 4 targets UP; no changes or reload")
            return
        backup = parent / datetime.now(timezone.utc).strftime("ct638-%Y%m%dT%H%M%SZ")
        backup.mkdir(mode=0o700)
        originals = {p: (p.read_bytes(), p.stat().st_mode & 0o777) if p.exists() else (None, 0o644) for p in changes}
        for path, (data, _) in originals.items():
            if data is not None:
                saved = backup / path.name
                activation.install(saved, data, 0o600)
                assert saved.read_bytes() == data
        (backup / "added.json").write_text(json.dumps([str(p.relative_to(ROOT)) for p, (old, _) in originals.items() if old is None]))
        reloaded = False
        try:
            for path, data in changes.items():
                activation.install(path, data, originals[path][1])
            activation.promtool()
            reloaded = True
            activation.reload()
            for _ in range(24):
                if accepted():
                    current = activation.health()
                    assert all(key in current and (state != "up" or current[key] == "up") for key, state in baseline.items())
                    print(f"CT638: Node, cAdvisor, Serving y Preview UP; respaldo {backup}")
                    return
                time.sleep(5)
            raise TimeoutError("CT638 did not converge")
        except Exception:
            for path, (data, mode) in originals.items():
                if data is None:
                    path.unlink(missing_ok=True)
                else:
                    activation.install(path, data, mode)
            activation.promtool()
            if reloaded:
                activation.reload()
            raise


if __name__ == "__main__":
    main()
