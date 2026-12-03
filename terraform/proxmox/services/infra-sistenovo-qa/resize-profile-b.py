#!/usr/bin/env python3
"""Guarded CT637 15→30 GiB online growth; no shrink/restart or stable-QA mutation."""
import argparse
import fcntl
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "docs/projects/linkedin-stealth-sourcing/CT637-PRESERVATION-MANIFEST.json"
ACK = "CT637-PROFILE-B-NO-SHRINK"


def call(*args):
    return subprocess.check_output(args, text=True, timeout=120)


def receipt_valid(path):
    data = json.loads(path.read_text())
    required = {"result": "PASS", "ct_id": 637, "full_archive_verified": True,
                "restore_files_verified": True, "off_host_verified": True}
    if any(data.get(key) != value for key, value in required.items()):
        raise ValueError("Backup/restore receipt does not satisfy CT637 Gate B")
    return data


def container_identity():
    ids = call("pct", "exec", "637", "--", "docker", "ps", "-aq").split()
    if len(ids) != 11:
        raise ValueError("Expected exactly 11 preserved CT637 containers")
    rows = json.loads(call("pct", "exec", "637", "--", "docker", "inspect", *ids))
    return {row["Name"].lstrip("/"): {"id": row["Id"], "started_at": row["State"]["StartedAt"],
            "image": row["Image"]} for row in rows}


def filesystem_identity():
    """Return ext4 byte size and UUID without modifying the filesystem."""
    fields = dict(line.split(":", 1) for line in call(
        "dumpe2fs", "-h", "/dev/pve/vm-637-disk-0").splitlines() if ":" in line)
    if "resize_inode" not in fields.get("Filesystem features", "").split():
        raise ValueError("Filesystem does not support online growth")
    return {"bytes": int(fields["Block count"]) * int(fields["Block size"]),
            "uuid": fields["Filesystem UUID"].strip()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--acknowledge")
    parser.add_argument("--backup-receipt", required=True, type=Path)
    args = parser.parse_args()
    receipt_valid(args.backup_receipt)
    if args.execute and args.acknowledge != ACK:
        raise ValueError("Execution requires the exact no-shrink acknowledgment")
    with Path("/run/lock/ct637-profile-b.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if call("pct", "status", "637").strip() != "status: running":
            raise ValueError("CT637 is not running")
        cfg = dict(line.split(": ", 1) for line in call("pct", "config", "637").splitlines() if ": " in line)
        resources = (cfg.get("cores"), cfg.get("memory"), cfg.get("swap"))
        if cfg.get("hostname") != "infra-sistenovo-qa" or resources not in {
                ("3", "3072", "1024"), ("4", "6144", "2048")}:
            raise ValueError("Unexpected CT637 identity/resources")
        if cfg.get("rootfs") not in {"local-lvm:vm-637-disk-0,size=15G",
                                      "local-lvm:vm-637-disk-0,size=30G"} or "lock" in cfg:
            raise ValueError("Unexpected root disk or locked CT")
        thin = call("lvs", "--noheadings", "--nosuffix", "-o", "data_percent,metadata_percent", "pve/data").split()
        if float(thin[0]) >= 80 or float(thin[1]) >= 10:
            raise ValueError("Thin-pool safety threshold exceeded")
        before = int(call("blockdev", "--getsize64", "/dev/pve/vm-637-disk-0"))
        filesystem_before = filesystem_identity()
        if filesystem_before["bytes"] != before:
            raise ValueError("Existing LV/filesystem mismatch; stop and never shrink")
        if before not in (15 * 2**30, 30 * 2**30):
            raise ValueError("Unexpected disk size; refusing shrink or non-Profile-B growth")
        pid = call("lxc-info", "-n", "637", "-pH").strip()
        stable_before = container_identity()
        preserved = json.loads(MANIFEST.read_text())["docker"]["containers"]
        # Resource updates may restart the CT; immutable IDs/images preserve identity.
        # StartedAt is still compared exactly before/after this disk operation below.
        expected = {row["name"]: {"id": row["id"], "image": row["image_id"]} for row in preserved}
        actual = {name: {"id": row["id"], "image": row["image"]}
                  for name, row in stable_before.items()}
        if actual != expected:
            raise ValueError("Stable QA differs from the reviewed preservation manifest")
        if args.execute and before == 15 * 2**30:
            subprocess.run(["pct", "resize", "637", "rootfs", "30G"], check=True, timeout=120)
        after = int(call("blockdev", "--getsize64", "/dev/pve/vm-637-disk-0"))
        if after != 30 * 2**30 if args.execute else after != before:
            raise ValueError("Unexpected disk transition; preserve LV and never shrink")
        filesystem_after = filesystem_identity()
        if filesystem_after["bytes"] != after or filesystem_after["uuid"] != filesystem_before["uuid"]:
            raise ValueError("Partial filesystem growth or UUID change; preserve LV and never shrink")
        if call("lxc-info", "-n", "637", "-pH").strip() != pid or container_identity() != stable_before:
            raise ValueError("CT restart or stable container identity change detected")
        print(json.dumps({"result": "PASS", "changed": before != after,
                          "before_bytes": before, "after_bytes": after,
                          "filesystem_bytes": filesystem_after["bytes"],
                          "filesystem_uuid_unchanged": True, "ct_pid_unchanged": True,
                          "stable_containers_unchanged": True, "execute": args.execute}))


if __name__ == "__main__":
    main()
