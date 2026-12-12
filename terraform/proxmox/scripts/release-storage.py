#!/usr/bin/env python3
"""Publish Git archives and retain immutable releases under one service root."""
import argparse
import contextlib
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

SHA = re.compile(r"[0-9a-f]{40}")
SEAL = ".iac-release.json"


def space(path, additional=0):
    usage = shutil.disk_usage(path)
    reserve = int(os.environ.get("IAC_MIN_FREE_MIB", "1024")) * 1024**2
    percent = int(os.environ.get("IAC_MIN_FREE_PERCENT", "10"))
    if reserve <= 0 or not 1 <= percent <= 99 or additional < 0:
        raise ValueError("Invalid disk thresholds")
    if usage.free - additional < max(reserve, usage.total * percent // 100):
        raise RuntimeError(f"Insufficient disk space at {path}: {usage.free} bytes free")


@contextlib.contextmanager
def locked(root):
    if root != root.resolve():
        raise ValueError("Service root must be canonical")
    root.mkdir(exist_ok=True)
    releases = root / "releases"
    releases.mkdir(exist_ok=True)
    if releases.is_symlink() or releases.stat().st_dev != root.stat().st_dev:
        raise ValueError("Releases must live on the service filesystem")
    with os.fdopen(os.open(root / ".release.lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600), "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield releases


def snapshot(directory):
    entries = {}
    for parent, directories, files in os.walk(directory, followlinks=False, onerror=raise_error):
        for name in directories + files:
            path = Path(parent) / name
            if path == directory / SEAL:
                continue
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                entry = ["link", os.readlink(path)]
            elif stat.S_ISDIR(info.st_mode):
                entry = ["dir", info.st_ino]
            elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                entry = ["file", info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]
            else:
                raise ValueError(f"Unexpected filesystem object: {path}")
            entries[str(path.relative_to(directory))] = entry
    return entries


def raise_error(error):
    raise error


def point(root, name, target):
    with tempfile.TemporaryDirectory(dir=root) as temporary:
        link = Path(temporary) / name
        link.symlink_to(target)
        link.replace(root / name)


def publish(root, releases, sha, archive_bytes):
    if not SHA.fullmatch(sha):
        raise ValueError("Expected full Git commit SHA")
    target = releases / sha
    if target.is_symlink():
        raise ValueError("Release symlink refused")
    if not target.exists():
        space(releases, archive_bytes)
        with tempfile.TemporaryDirectory(prefix=".staging-", dir=releases) as temporary:
            stage = Path(temporary) / "tree"
            stage.mkdir()
            subprocess.run(["tar", "-xf", "-", "-C", str(stage)], check=True)
            with (stage / "CANDIDATE_SHA").open("x") as marker:
                marker.write(sha + "\n")
            with (stage / SEAL).open("x") as seal:
                json.dump(snapshot(stage), seal)
            stage.rename(target)
    elif not target.is_dir() or (target / "CANDIDATE_SHA").read_text().strip() != sha:
        raise ValueError(f"Invalid existing release: {target}")
    else:
        # Drain the retry's archive so the publishing pipe completes successfully.
        while sys.stdin.buffer.read(1024 * 1024):
            pass
    point(root, "source", target)


def references(root, docker):
    paths = {str(path.resolve(strict=True)) for path in root.iterdir() if path.is_symlink()}
    for name in ("source", "active", "previous"):
        pointer = root / name
        if pointer.exists() and (not pointer.is_symlink() or pointer.resolve().parent != root / "releases"):
            raise ValueError(f"Invalid release pointer: {pointer}")
    for process in Path("/proc").iterdir():
        if not process.name.isdecimal():
            continue
        try:
            for path in (process / "cwd", process / "root", process / "exe", *(process / "fd").iterdir()):
                try:
                    paths.add(os.readlink(path).removesuffix(" (deleted)"))
                except FileNotFoundError:
                    continue
            for line in (process / "maps").read_text().splitlines():
                fields = line.split(maxsplit=5)
                if len(fields) == 6 and fields[5].startswith("/"):
                    paths.add(fields[5].removesuffix(" (deleted)"))
            for line in (process / "mountinfo").read_text().splitlines():
                for field in line.split()[3:5]:
                    paths.add(re.sub(r"\\([0-7]{3})", lambda match: chr(int(match[1], 8)), field))
        except FileNotFoundError:
            continue
    if docker:
        if os.environ.get("DOCKER_HOST") or os.environ.get("DOCKER_CONTEXT"):
            raise ValueError("Retention requires the local Docker daemon")
        command = ["docker", "--host", "unix:///var/run/docker.sock"]
        containers = subprocess.check_output(command + ["ps", "-aq"], text=True).split()
        for container in containers:
            data, = json.loads(subprocess.check_output(command + ["inspect", container], text=True))
            paths.update(mount["Source"] for mount in data["Mounts"] if mount.get("Source"))
            labels = data["Config"].get("Labels") or {}
            for name in ("working_dir", "config_files"):
                paths.update(labels.get("com.docker.compose.project." + name, "").split(","))
        volumes = subprocess.check_output(command + ["volume", "ls", "-q"], text=True).split()
        for volume in volumes:
            data, = json.loads(subprocess.check_output(command + ["volume", "inspect", volume], text=True))
            paths.add(data["Mountpoint"])
            paths.add((data["Options"] or {}).get("device", ""))
    absolute = {os.path.normpath(path) for path in paths if path.startswith("/")}
    return absolute | {os.path.realpath(path) for path in absolute}


def protected(release, paths):
    name = str(release)
    return any(path == name or path.startswith(name + "/") for path in paths)


def retain(root, releases, keep, docker, health, activate=None):
    if keep < 1:
        raise ValueError("Keep at least one additional release")
    subprocess.run(health, check=True)
    paths = references(root, docker)
    if activate:
        active = root / "active"
        if active.is_symlink() and active.resolve(strict=True) != activate:
            point(root, "previous", active.resolve(strict=True))
        point(root, "active", activate)
        paths.add(str(activate))
    if not any((root / name).is_symlink() for name in ("active", "source")):
        raise ValueError("Missing release reference")
    candidates = []
    for path in releases.iterdir():
        if path.is_symlink() or not SHA.fullmatch(path.name) or not path.is_dir() or protected(path, paths):
            continue
        seal = path / SEAL
        if seal.is_file() and not seal.is_symlink():
            candidates.append((seal.stat().st_mtime_ns, path))
        else:
            print(f"Preserved unmanaged release: {path}")
    try:
        for _, path in sorted(candidates, reverse=True)[keep:]:
            if protected(path, references(root, docker)):
                continue
            try:
                unchanged = snapshot(path) == json.loads((path / SEAL).read_text())
            except ValueError:
                unchanged = False
            if not unchanged:
                print(f"Preserved modified release: {path}")
                continue
            subprocess.run(["rm", "-rf", "--one-file-system", "--", str(path)], check=True)
            print(f"Removed release: {path}")
    finally:
        subprocess.run(health, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    upload = actions.add_parser("publish")
    upload.add_argument("sha")
    upload.add_argument("archive_bytes", type=int)
    cleanup = actions.add_parser("retain")
    cleanup.add_argument("--keep", type=int, default=os.environ.get("IAC_RELEASE_KEEP", "2"))
    cleanup.add_argument("--docker", action="store_true")
    cleanup.add_argument("--activate", type=Path)
    cleanup.add_argument("health", nargs=argparse.REMAINDER)
    check = actions.add_parser("space")
    check.add_argument("--docker", action="store_true")
    args = parser.parse_args()
    if args.action == "space":
        space(args.root)
        if args.docker:
            docker_root = subprocess.check_output(["docker", "info", "--format", "{{.DockerRootDir}}"], text=True).strip()
            if not Path(docker_root).is_absolute():
                raise ValueError("Docker did not report an absolute storage path")
            space(docker_root)
        return
    with locked(args.root) as releases:
        if args.action == "publish":
            publish(args.root, releases, args.sha, args.archive_bytes)
        else:
            health = args.health[1:] if args.health[:1] == ["--"] else args.health
            if not health:
                parser.error("retain requires a health command")
            if args.activate and (args.activate.parent != releases or not SHA.fullmatch(args.activate.name)
                                  or args.activate.is_symlink() or not args.activate.is_dir()):
                parser.error("activation must select a release in this service root")
            retain(args.root, releases, args.keep, args.docker, health, args.activate)


if __name__ == "__main__":
    main()
