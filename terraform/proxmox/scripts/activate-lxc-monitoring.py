#!/usr/bin/env python3
"""Merge one verified LXC into the live Prometheus catalogue."""
import argparse
import importlib.util
import fcntl
import json
import sys
import re
import secrets
import select
import subprocess
from pathlib import Path
from lxc_operator_ssh import (bundle_lock, current_evidence, digest, require,
                              require_fresh_receipt, trusted_ssh_command)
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


TARGET_FILES = ("node-exporter.json", "cadvisor.json", "blackbox.json")


def catalogue_digest(rows):
    # The published catalogue includes unrelated rows and formatting.
    return digest(json.dumps(rows, sort_keys=True, separators=(",", ":")).encode())


def activate_over_ssh(command, receipt_path, ct):
    with bundle_lock(receipt_path.parent):
        # Fail before connecting if this attempt no longer authorizes activation.
        current_evidence(receipt_path.parent, receipt_path)
        with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as remote:
            try:
                require(select.select([remote.stdout], [], [], 30)[0], "PROM_SESSION_TIMEOUT")
                challenge = remote.stdout.readline(128).decode().strip()
                require(re.fullmatch(r"[a-f0-9]{64}", challenge), "INVALID_PROM_SESSION")
                receipt, candidates = current_evidence(receipt_path.parent, receipt_path)
                require(receipt["ct_id"] == ct, "VERIFICATION_BUNDLE_MISMATCH")
                request = {
                    "challenge": challenge,
                    "receipt": receipt,
                    "targets": {name: catalogue_digest(json.loads(candidates[name]))
                                for name in TARGET_FILES},
                    "rule": digest(candidates["expected-inventory.yml"]),
                }
                output, _ = remote.communicate(json.dumps(request).encode() + b"\n", timeout=300)
                require(remote.returncode == 0, "PROM_ACTIVATION_FAILED")
                print(output.decode(), end="")
            finally:
                if remote.poll() is None:
                    remote.kill()


def receive(args):
    # This challenge lives only in this SSH process. A saved receipt or previous
    # request cannot start a supported transaction in a different process.
    require(Path("/etc/hostname").read_text().strip() == "infra-prom", "INVALID_PROM_HOST")
    challenge = secrets.token_hex(32)
    print(challenge, flush=True)
    try:
        request = json.loads(sys.stdin.readline(65536))
    except ValueError:
        require(False, "INVALID_PROM_SESSION")
    require(isinstance(request, dict) and request.get("challenge") == challenge,
            "INVALID_PROM_SESSION")
    receipt = request["receipt"]
    require_fresh_receipt(receipt)
    activate(args, receipt, request)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo_config", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--ct", type=int, required=True)
    parser.add_argument("--docker", action="store_true")
    parser.add_argument("--prom-host")
    parser.add_argument("--prom-script", type=Path, default=Path(__file__).resolve())
    parser.add_argument("--prom-known-hosts", type=Path, default=Path.home() / ".ssh/known_hosts")
    args = parser.parse_args()
    if args.receipt == Path("-"):
        require(not args.prom_host, "INVALID_PROM_RECEIPT_SOURCE")
        receive(args)
        return
    require(args.prom_host and args.prom_script.is_absolute()
            and args.repo_config.is_absolute(), "PROM_REMOTE_DESTINATION_REQUIRED")
    command = ["python3", str(args.prom_script), str(args.repo_config), "-", "--ct", str(args.ct)]
    if args.docker:
        command.append("--docker")
    activate_over_ssh(trusted_ssh_command(args.prom_host, command, args.prom_known_hosts),
                      args.receipt, args.ct)


def activate(args, receipt, request):
    ct = str(args.ct)
    assert receipt["ct_id"] == args.ct
    assert receipt["cpu_source"] == "cgroup_v2_textfile"
    service = receipt["service"]
    assert re.fullmatch(r"[a-z0-9-]+", service)
    catalogues = {}
    for name in TARGET_FILES:
        source = json.loads((args.repo_config / "targets" / name).read_bytes())
        rows = [row for row in source if row["labels"].get("vmid") == ct]
        require(catalogue_digest(rows) == request["targets"].get(name),
                f"VERIFICATION_CATALOGUE_MISMATCH: {name}")
        catalogues[name] = rows
    require(bool(catalogues["cadvisor.json"]) == args.docker, "VERIFICATION_DOCKER_MISMATCH")
    rule = Path(f"rules/ct{ct}-inventory.yml")
    candidate = (args.repo_config / rule).read_bytes()
    require(digest(candidate) == request["rule"], "VERIFICATION_INVENTORY_RULE_MISMATCH")
    count = probes = 0
    parent = ROOT.parent / ".rollback"
    parent.mkdir(mode=0o700, exist_ok=True)
    with (parent / "lxc-monitoring.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        baseline = activation.health()
        changes = {}
        for file, rows in catalogues.items():
            if file == "cadvisor.json" and not args.docker:
                continue
            dest = ROOT / "targets" / file
            old = json.loads(dest.read_bytes())
            assert all(len(r["targets"]) == 1 and r["labels"]["service"] == service for r in rows)
            assert len({r["targets"][0] for r in rows}) == len(rows)
            if file == "blackbox.json":
                probes = len(rows)
            else:
                assert len(rows) == 1
            if file in {"node-exporter.json", "cadvisor.json"}:
                port = "9100" if file == "node-exporter.json" else "8085"
                require(rows[0]["targets"] == [f'{receipt["ssh_operator_access"]["ip"]}:{port}'],
                        "VERIFICATION_TARGET_IP_MISMATCH")
            if file == "node-exporter.json":
                assert rows[0]["labels"]["cpu_contract"] == "lxc_cgroup_v1"
            count += len(rows)
            for row in rows:
                collisions = [r for r in old if row["targets"][0] in r["targets"]]
                if collisions != [row]:
                    assert not collisions, f"Existing target differs: {row['targets'][0]}"
                    old.append(row)
                    changes[dest] = (json.dumps(old, indent=2) + "\n").encode()
        dest = ROOT / rule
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
