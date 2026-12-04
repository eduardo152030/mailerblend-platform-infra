#!/usr/bin/env python3
"""Merge one verified LXC into the live Prometheus catalogue."""
import argparse
import importlib.util
import fcntl
import json
from pathlib import Path
from lxc_operator_ssh import require_receipt
import time
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import urlopen

spec = importlib.util.spec_from_file_location("activation", Path(__file__).with_name("activate-monitoring-632-635.py"))
activation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(activation)
ROOT = activation.ROOT


def query(expr):
    with urlopen("http://127.0.0.1:9090/api/v1/query?" + urlencode({"query": expr}), timeout=5) as response:
        return json.load(response)["data"]["result"]


def accepted(ct, service, count, probes):
    expressions = (
        (f'up{{vmid="{ct}",service="{service}"}} == 1', count),
        (f'probe_success{{vmid="{ct}",service="{service}"}} == 1', probes),
        (f'lxc:cpu_inventory:expected{{ct_id="{ct}",service="{service}"}} == 1', 1),
    )
    return all(len(query(expr)) == expected for expr, expected in expressions)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo_config", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--ct", type=int, required=True)
    parser.add_argument("--docker", action="store_true")
    args = parser.parse_args()
    ct = str(args.ct)
    receipt = json.loads(args.receipt.read_text())
    assert receipt["result"] == "PASS" and receipt["ct_id"] == args.ct
    assert receipt["cpu_source"] == "cgroup_v2_textfile"
    require_receipt(receipt)
    service = receipt["service"]
    import re
    assert re.fullmatch(r"[a-z0-9-]+", service)
    filenames = ["node-exporter.json", "blackbox.json"]
    if args.docker:
        filenames.append("cadvisor.json")
    count = probes = 0
    assert Path("/etc/hostname").read_text().strip() == "infra-prom"
    parent = ROOT.parent / ".rollback"
    parent.mkdir(mode=0o700, exist_ok=True)
    with (parent / "lxc-monitoring.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        baseline = activation.health()
        changes = {}
        for file in filenames:
            dest = ROOT / "targets" / file
            old = json.loads(dest.read_bytes())
            source = json.loads((args.repo_config / "targets" / file).read_bytes())
            rows = [r for r in source if r["labels"].get("vmid") == ct]
            assert all(len(r["targets"]) == 1 and r["labels"]["service"] == service for r in rows)
            assert len({r["targets"][0] for r in rows}) == len(rows)
            if file == "blackbox.json":
                probes = len(rows)
            else:
                assert len(rows) == 1
            if file == "node-exporter.json":
                assert rows[0]["labels"]["cpu_contract"] == "lxc_cgroup_v1"
            count += len(rows)
            for row in rows:
                collisions = [r for r in old if row["targets"][0] in r["targets"]]
                if collisions != [row]:
                    assert not collisions, f"Existing target differs: {row['targets'][0]}"
                    old.append(row)
                    changes[dest] = (json.dumps(old, indent=2) + "\n").encode()
        rule = Path(f"rules/ct{ct}-inventory.yml")
        dest = ROOT / rule
        candidate = (args.repo_config / rule).read_bytes()
        if dest.exists():
            assert dest.read_bytes() == candidate
        else:
            changes[dest] = candidate
        if not changes:
            assert accepted(ct, service, count, probes)
            print(f"CT{ct}: {count} targets UP; no changes or reload")
            return
        backup = parent / datetime.now(timezone.utc).strftime(f"ct{ct}-%Y%m%dT%H%M%SZ")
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
                if accepted(ct, service, count, probes):
                    current = activation.health()
                    assert all(key in current and (state != "up" or current[key] == "up") for key, state in baseline.items())
                    print(f"CT{ct}: {count} targets UP; respaldo {backup}")
                    return
                time.sleep(5)
            raise TimeoutError(f"CT{ct} did not converge")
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
