#!/usr/bin/env python3
"""Archive stopped legacy GoTrue and its activation files on CT618 only."""

import argparse
import fcntl
import json
from pathlib import Path
import socket
import stat
import subprocess


ROOT = Path("/opt/crm-auth")
HISTORY = ROOT / "recovery-189"
FILES = (".env", "docker-compose.yml", "bootstrap.py", "prepare-ct618.py", "check-issuer.py", "initialize.sql")
NAME = "crm-auth-auth-1"
IMAGE = "sha256:1736a63078f5922b198c4cbe50f80ab9a2d3b54fe8b7b6cfb2e9dc5dbbc12c6b"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=15)


def inspect_stopped():
    entries = docker("ps", "-aq", "--filter", f"name=^/{NAME}$").split()
    if not entries:
        return None
    container, = json.loads(docker("inspect", entries[0]))
    labels = container["Config"]["Labels"]
    if (container["Name"] != f"/{NAME}" or container["Image"] != IMAGE
            or labels.get("com.docker.compose.project") != "crm-auth"
            or labels.get("com.docker.compose.service") != "auth"
            or container["State"]["Status"] != "exited"
            or container["HostConfig"]["RestartPolicy"]["Name"] != "no"):
        raise RuntimeError("Legacy container is not the expected stopped GoTrue")
    return entries[0]


def verify():
    marker = Path("/etc/crm-auth/cutover-authority")
    info = marker.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
        raise RuntimeError("Authority marker is not a private regular file")
    if marker.read_text().strip() != "ct639":
        raise RuntimeError("CT639 must hold auth authority")
    role = docker("exec", "supabase-db", "psql", "-XAt", "-U", "postgres", "-d", "postgres",
                  "-v", "ON_ERROR_STOP=1", "-c",
                  "SELECT NOT rolcanlogin AND NOT EXISTS (SELECT FROM pg_stat_activity WHERE usename='crm_auth') "
                  "AND EXISTS (SELECT FROM pg_namespace WHERE nspname='auth') "
                  "FROM pg_roles WHERE rolname='crm_auth'")
    if role.strip() != "t":
        raise RuntimeError("Legacy SQL auth role is not fenced")
    docker("image", "inspect", IMAGE)
    existing = inspect_stopped()
    for name in FILES:
        active, saved = ROOT / name, HISTORY / name
        candidates = [p for p in (active, saved) if p.exists() or p.is_symlink()]
        if len(candidates) != 1 or not stat.S_ISREG(candidates[0].lstat().st_mode):
            raise RuntimeError(f"Unexpected legacy artifact: {name}")
    return existing


def retire():
    container = verify()
    volumes = sorted(docker("volume", "ls", "-q").splitlines())
    HISTORY.mkdir(mode=0o700, exist_ok=True)
    info = HISTORY.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o077:
        raise RuntimeError("Recovery directory is not private")
    for name in FILES:
        original = ROOT / name
        if original.exists():
            original.rename(HISTORY / name)
    if container:
        if inspect_stopped() != container:
            raise RuntimeError("Legacy container identity changed")
        docker("rm", container)
    if verify() is not None or any((ROOT / name).exists() for name in FILES):
        raise RuntimeError("Legacy activation artifacts remain")
    if volumes != sorted(docker("volume", "ls", "-q").splitlines()):
        raise RuntimeError("Volume inventory changed during retirement")
    print("PASS: legacy auth container absent, activation files archived, image/volumes and fenced schema preserved")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "retire"))
    args = parser.parse_args()
    if socket.gethostname() != "infra-composable-crm":
        raise RuntimeError("Run only inside the verified CT618 guest")
    if args.action == "check":
        verify()
        print("PASS: legacy GoTrue stopped, CT639 authoritative and recovery inputs present")
        return
    with Path("/run/lock/crm-auth-cutover-authority.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        retire()


if __name__ == "__main__":
    main()
