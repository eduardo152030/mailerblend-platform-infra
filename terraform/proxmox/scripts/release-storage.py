#!/usr/bin/env python3
"""Publish Git archives and retain immutable releases under one service root."""
import argparse
import contextlib
import fcntl
import hashlib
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


@contextlib.contextmanager
def publication_lock(root):
    if root != root.resolve():
        raise ValueError("Service root must be canonical")
    root.mkdir(exist_ok=True)
    fd = os.open(root / ".lifecycle.lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    with os.fdopen(fd, "r+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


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


def intact(path):
    seal = path / SEAL
    marker = path / "CANDIDATE_SHA"
    return (
        seal.is_file() and not seal.is_symlink() and marker.is_file() and not marker.is_symlink()
        and marker.read_text().strip() == path.name and snapshot(path) == json.loads(seal.read_text())
    )


def publish(root, releases, sha, archive_bytes, keep=None, docker=False, health=None):
    if not SHA.fullmatch(sha):
        raise ValueError("Expected full Git commit SHA")
    target = releases / sha
    if target.is_symlink():
        raise ValueError("Release symlink refused")
    if target.exists():
        if not intact(target):
            raise ValueError(f"Existing release failed integrity validation: {target}")
        while sys.stdin.buffer.read(1024 * 1024):
            pass
    else:
        stage = releases / ".iac-upload"
        ownership = releases / ".iac-upload.owner"
        if stage.exists() or stage.is_symlink() or ownership.exists() or ownership.is_symlink():
            if (ownership.is_symlink() or not ownership.is_file()
                    or ownership.stat().st_uid != os.geteuid()
                    or ownership.read_text() != "release-storage v1\n"
                    or stage.is_symlink() or (stage.exists() and stage.stat().st_uid != os.geteuid())):
                raise ValueError("Unverified abandoned upload; inspect before publication")
            if stage.exists():
                if not health:
                    raise ValueError("A health command is required to recover an abandoned upload")
                subprocess.run(health, check=True)
                if protected(stage, references(root, docker)):
                    raise ValueError("Abandoned upload is still referenced")
                subprocess.run(["rm", "-rf", "--one-file-system", "--", str(stage)], check=True)
                subprocess.run(health, check=True)
            ownership.unlink()
        if keep is not None:
            retain(root, releases, keep, docker, health, before_publish=True)
        space(releases, archive_bytes)
        budget = int(os.environ.get("IAC_RELEASE_BUDGET_MIB", "2048")) * 1024**2
        managed = sum(allocated(path) for path in releases.iterdir()
                      if SHA.fullmatch(path.name) and not path.is_symlink() and (path / SEAL).is_file())
        if budget <= 0 or managed + archive_bytes > budget:
            raise ValueError(f"Release budget exceeded at {releases}; inspect managed and pinned trees")
        with ownership.open("x") as owner:
            owner.write("release-storage v1\n")
        stage.mkdir(mode=0o700)
        try:
            subprocess.run(["tar", "-xf", "-", "-C", str(stage)], check=True)
            with (stage / "CANDIDATE_SHA").open("x") as marker:
                marker.write(sha + "\n")
            with (stage / SEAL).open("x") as seal:
                json.dump(snapshot(stage), seal)
            if managed + allocated(stage) > budget:
                raise ValueError(f"Extracted release exceeds budget at {releases}")
            stage.chmod(0o755)
            stage.rename(target)
        finally:
            if stage.exists():
                shutil.rmtree(stage)
            ownership.unlink()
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


def retain(root, releases, keep, docker, health, activate=None, before_publish=False, dry_run=False):
    if keep < 1:
        raise ValueError("Keep at least one additional release")
    if not before_publish:
        subprocess.run(health, check=True)
    paths = references(root, docker) if not before_publish or any(releases.glob("?" * 40)) else set()
    if activate:
        active = root / "active"
        if active.is_symlink() and active.resolve(strict=True) != activate:
            point(root, "previous", active.resolve(strict=True))
        point(root, "active", activate)
        paths.add(str(activate))
    if not before_publish and not any((root / name).is_symlink() for name in ("active", "source")):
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
    excess = sorted(candidates, reverse=True)[keep:]
    if before_publish and not excess:
        return
    if before_publish:
        subprocess.run(health, check=True)
    try:
        for _, path in excess:
            if protected(path, references(root, docker)):
                continue
            try:
                unchanged = intact(path)
            except ValueError:
                unchanged = False
            if not unchanged:
                print(f"Preserved modified release: {path}")
                continue
            if dry_run:
                allocated = subprocess.check_output(["du", "-sx", "-B1", str(path)], text=True).split()[0]
                print(f"Would remove sealed unreferenced release: {path} ({allocated} bytes allocated)")
                continue
            subprocess.run(["rm", "-rf", "--one-file-system", "--", str(path)], check=True)
            print(f"Removed release: {path}")
    finally:
        subprocess.run(health, check=True)



def allocated(path):
    if not path.exists():
        return 0
    return int(subprocess.check_output(["du", "-sx", "-B1", "--", str(path)], text=True).split()[0])


def historical(root, releases, approved, docker, health, dry_run):
    if root != Path("/opt/agent-notifications-qa"):
        raise ValueError("Historical recovery is scoped to CT637 agent notifications")
    if subprocess.check_output(["hostname"], text=True).strip() != "infra-sistenovo-qa":
        raise ValueError("Historical recovery requires the CT637 identity")
    paths = references(root, docker)
    rows = {}
    locations = [(p, "legacy-release") for p in releases.iterdir()
                 if SHA.fullmatch(p.name) and not (p / SEAL).exists()]
    locations += [(p, "legacy-staging") for p in releases.glob(".staging-*")]
    locations += [(p, "legacy-tmp") for p in Path("/tmp").glob("lss-*")]
    for path, group in sorted(locations):
        if path.is_symlink() or not path.is_dir() or protected(path, paths):
            print(json.dumps({"path": str(path), "category": group, "decision": "protected"}))
            continue
        try:
            tree = snapshot(path)
        except (OSError, ValueError):
            print(json.dumps({"path": str(path), "category": group, "decision": "unverifiable"}))
            continue
        # Bind authority to directory identity and all metadata from this exact CT.
        info = path.stat()
        identity = [info.st_dev, info.st_ino, info.st_ctime_ns, tree]
        digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        providers = sum(allocated(path / name) for name, value in tree.items()
                        if value[0] == "dir" and name.endswith(".terraform/providers"))
        row = {"path": str(path), "category": group, "fingerprint": digest,
               "allocated_bytes": allocated(path), "provider_bytes": providers}
        rows[str(path)] = row
        print(json.dumps({**row, "decision": "requires-inventory-approval"}))
    print(json.dumps({"release_bytes": allocated(releases),
                      "tmp_build_bytes": allocated(Path("/tmp/iac-build")),
                      "filesystem_free_bytes": shutil.disk_usage(root).free}))
    if docker:
        subprocess.run(["docker", "system", "df", "-v"], check=True)
    subprocess.run(["journalctl", "--disk-usage"], check=True)
    if approved is None:
        return
    if not health and not dry_run:
        raise ValueError("Historical apply requires a health command")
    plan = json.loads(approved.read_text())
    selected = set()
    for entry in plan:
        name = entry["path"]
        path = Path(name)
        allowed = ((path.parent == releases and (SHA.fullmatch(path.name) or path.name.startswith(".staging-")))
                   or (path.parent == Path("/tmp") and path.name.startswith("lss-")))
        if (not allowed or name != str(path) or not re.fullmatch(r"[a-f0-9]{64}", entry["fingerprint"])
                or entry.get("classification") != "disposable" or not entry.get("evidence")):
            raise ValueError(f"Invalid authorized historical tree: {name}")
        if not path.exists() and not path.is_symlink():
            print(f"Historical tree already absent: {name}")
            continue
        if rows.get(name, {}).get("fingerprint") != entry["fingerprint"]:
            raise ValueError(f"Recovery manifest does not authorize the current tree: {name}")
        selected.add(name)
    if dry_run:
        for name in sorted(selected):
            print(json.dumps({**rows[name], "decision": "would-remove-approved"}))
        print(json.dumps({"approved_allocated_bytes": sum(rows[name]["allocated_bytes"] for name in selected)}))
        return
    subprocess.run(health, check=True)
    try:
        # Validate identity immediately before each removal and never follow a symlink.
        for name in sorted(selected):
            path = Path(name)
            if path.is_symlink() or protected(path, references(root, docker)):
                raise ValueError(f"Reference appeared after inventory: {name}")
            info = path.stat()
            digest = hashlib.sha256(json.dumps(
                [info.st_dev, info.st_ino, info.st_ctime_ns, snapshot(path)], sort_keys=True
            ).encode()).hexdigest()
            if digest != rows[name]["fingerprint"]:
                raise ValueError(f"Inventory drift: {name}")
            subprocess.run(["rm", "-rf", "--one-file-system", "--", name], check=True)
            print(f"Removed approved historical tree {name}")
    finally:
        subprocess.run(health, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    upload = actions.add_parser("publish")
    upload.add_argument("sha")
    upload.add_argument("archive_bytes", type=int)
    upload.add_argument("--keep", type=int, default=os.environ.get("IAC_RELEASE_KEEP"))
    upload.add_argument("--docker", action="store_true")
    upload.add_argument("--health-script", type=Path)
    upload.add_argument("--health-empty-project")
    upload.add_argument("--pin-legacy-source", action="store_true")
    cleanup = actions.add_parser("retain")
    cleanup.add_argument("--keep", type=int, default=os.environ.get("IAC_RELEASE_KEEP", "2"))
    cleanup.add_argument("--docker", action="store_true")
    cleanup.add_argument("--dry-run", action="store_true")
    cleanup.add_argument("--activate", type=Path)
    cleanup.add_argument("health", nargs=argparse.REMAINDER)
    recovery = actions.add_parser("historical")
    recovery.add_argument("--docker", action="store_true", required=True)
    recovery.add_argument("--approved", type=Path)
    recovery.add_argument("--dry-run", action="store_true")
    recovery.add_argument("health", nargs=argparse.REMAINDER)
    check = actions.add_parser("space")
    check.add_argument("--docker", action="store_true")
    check.add_argument("--bytes", type=int, default=0)
    args = parser.parse_args()
    if args.action == "space":
        space(args.root, args.bytes)
        if args.docker:
            docker_root = subprocess.check_output(["docker", "info", "--format", "{{.DockerRootDir}}"], text=True).strip()
            if not Path(docker_root).is_absolute():
                raise ValueError("Docker did not report an absolute storage path")
            space(docker_root)
        return
    guard = publication_lock(args.root) if args.action == "publish" else contextlib.nullcontext()
    with guard, locked(args.root) as releases:
        if args.action == "publish":
            if args.keep is not None and not args.health_script:
                parser.error("bounded publication requires --health-script")
            health = ["bash", str(args.health_script)] if args.health_script else None
            if args.health_empty_project:
                if not args.docker or not args.health_script:
                    parser.error("empty-project check requires Docker and a health script")
                health = ["bash", "-ec",
                          'if [[ -f "$1" ]]; then exec bash "$1"; fi; '
                          'ids=$(docker ps -aq --filter "label=com.docker.compose.project=$2"); '
                          '[[ -z "$ids" ]] || { echo "QA project exists without a health script" >&2; exit 1; }',
                          "release-health", str(args.health_script), args.health_empty_project]
            source, active, previous = (args.root / name for name in ("source", "active", "previous"))
            if args.pin_legacy_source and source.is_symlink() and not active.is_symlink() and not previous.is_symlink():
                legacy = source.resolve(strict=True)
                if legacy.parent != releases or not SHA.fullmatch(legacy.name):
                    raise ValueError(f"Unexpected legacy source: {legacy}")
                point(args.root, "previous", legacy)
            publish(args.root, releases, args.sha, args.archive_bytes, args.keep, args.docker, health)
        elif args.action == "historical":
            health = args.health[1:] if args.health[:1] == ["--"] else args.health
            historical(args.root, releases, args.approved, args.docker, health, args.dry_run)
        else:
            health = args.health[1:] if args.health[:1] == ["--"] else args.health
            if not health:
                parser.error("retain requires a health command")
            if args.activate and (args.activate.parent != releases or not SHA.fullmatch(args.activate.name)
                                  or args.activate.is_symlink() or not args.activate.is_dir()):
                parser.error("activation must select a release in this service root")
            if args.dry_run and args.activate:
                parser.error("dry-run cannot activate releases")
            retain(args.root, releases, args.keep, args.docker, health, args.activate, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
