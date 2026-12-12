"""Internal lifecycle of terraform-cached. Caller holds the cache flock."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

cache, workspace, data = (Path(arg) for arg in sys.argv[1:4])
budget = int(os.environ.get("IAC_TF_CACHE_MAX_MIB", "2048")) * 1024**2
registry = cache / ".workspaces.json"
reserve = 1024**3


def usage(path):
    return int(subprocess.check_output(["du", "-sx", "-B1", "--", str(path)], text=True).split()[0])


def paths_to_keep(workspaces):
    pinned = set()
    for entry in workspaces:
        root, tfdata = map(Path, entry)
        if not root.is_dir():
            raise ValueError(f"workspace not accessible: {root}; reconcile {registry}")
        lockfile = root / ".terraform.lock.hcl"
        if lockfile.is_file():
            body = lockfile.read_text()
            blocks = re.findall(r'(?ms)^provider "([^"]+)"\s*\{(.*?)^\}', body)
            if len(blocks) != len(re.findall(r'(?m)^provider\s', body)):
                raise ValueError(f"unrecognized lockfile: {lockfile}")
            for address, block in blocks:
                version = re.search(r'(?m)^\s*version\s*=\s*"([^"]+)"', block)
                if not version:
                    raise ValueError(f"missing provider version: {lockfile}")
                pinned.add((cache / address / version[1]).resolve())
        providers = tfdata / "providers"
        if not providers.exists() and not providers.is_symlink():
            continue
        for parent, dirs, files in os.walk(providers, onerror=raise_error):
            for name in dirs + files:
                link = Path(parent) / name
                if link.is_symlink():
                    target = link.resolve(strict=True)
                    if target.is_relative_to(cache):
                        parts = target.relative_to(cache).parts
                        if len(parts) < 4:
                            raise ValueError(f"ambiguous cache reference: {link}")
                        pinned.add(cache.joinpath(*parts[:4]))
        if providers.is_symlink():
            raise ValueError(f"workspace provider directory is a symlink: {providers}")
    return pinned


def raise_error(error):
    raise error


def check(workspaces, headroom=0):
    free = shutil.disk_usage(cache)
    floor = max(reserve, free.total // 10)
    used = usage(cache)
    if used + headroom <= budget and free.free - headroom >= floor:
        return
    if os.environ.get("IAC_TF_CACHE_PRUNE") == "exclusive":
        # An exclusive cache is consumed only through the wrapper. The registry
        # and lockfiles cover every workspace for which this cache can hold links.
        pinned = paths_to_keep(workspaces)
        candidates = [
            p for p in cache.glob("*/*/*/*")
            if p.is_dir() and p.resolve() == p and p not in pinned
            and re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+[-+.\w]*", p.name)
        ]
        for version in sorted(candidates, key=lambda p: p.stat().st_mtime_ns):
            root_mounts = Path("/proc/self/mountinfo").read_text().splitlines()
            mounts = {re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), row.split()[4]) for row in root_mounts}
            if any(Path(m).is_relative_to(version) for m in mounts):
                continue
            subprocess.run(["rm", "-rf", "--one-file-system", "--", str(version)], check=True)
            print(f"Terraform cache retired {version.relative_to(cache)}", file=sys.stderr)
            if usage(cache) + headroom <= budget and shutil.disk_usage(cache).free - headroom >= floor:
                return
    raise RuntimeError(
        f"Terraform cache blocked at {cache}: {usage(cache)} bytes used, "
        f"{budget} budget, {shutil.disk_usage(cache).free} free. "
        f"Review registered workspaces in {registry} and provider versions. "
        "Enable exclusive retention only after verifying all cache consumers."
    )


def main():
    if budget <= 0 or data.is_relative_to(cache):
        raise ValueError("Invalid cache budget or TF_DATA_DIR overlaps the provider cache")
    exclusive = os.environ.get("IAC_TF_CACHE_PRUNE") == "exclusive"
    if registry.exists():
        record = json.loads(registry.read_text())
        if exclusive != record["exclusive"]:
            raise ValueError(f"Cache retention mode differs from {registry}; use a fresh dedicated cache")
    else:
        if exclusive and any(cache.glob("*/*/*/*")):
            raise ValueError("Exclusive retention requires a new cache with a complete workspace registry")
        record = {"exclusive": exclusive, "workspaces": []}
    workspaces = record["workspaces"]
    entry = [str(workspace), str(data)]
    if entry not in workspaces:
        workspaces.append(entry)
        with tempfile.NamedTemporaryFile(mode="w", dir=cache, delete=False) as out:
            json.dump(record, out)
        Path(out.name).replace(registry)
    args = sys.argv[4:]
    command = args[1:] if args and args[0].startswith("-chdir=") else args
    if command[:1] == ["init"]:
        headroom = int(os.environ.get("IAC_TF_INIT_HEADROOM_MIB", "256")) * 1024**2
        if headroom < 0:
            raise ValueError("Invalid Terraform initialization headroom")
        check(workspaces, headroom)
        code = subprocess.call(["terraform", *args])
        check(workspaces)
        return code
    # Rollback/apply/validate can keep using already-installed providers.
    return subprocess.call(["terraform", *args])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError) as error:
        sys.exit(str(error))
