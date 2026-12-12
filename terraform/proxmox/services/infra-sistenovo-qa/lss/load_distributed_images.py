#!/usr/bin/env python3
"""Verify and load exact distributed LSS images without compiling or touching stable QA."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile

COMPONENTS = ("crm-api", "crm-ui", "signals-worker", "mock", "e2e")


def file_sha(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def docker_json(*args):
    return json.loads(subprocess.check_output(["docker", *args], text=True))


def stable_identity():
    return subprocess.check_output(["docker", "ps", "-aq", "--filter",
                                    "label=com.docker.compose.project=sistenovo-crm-qa"], text=True).split()


def stable_reference(container):
    image = subprocess.check_output(["docker", "inspect", "--format", "{{.Image}}", container], text=True).strip()
    refs = docker_json("image", "inspect", "--format", "{{json .RepoDigests}}", image)
    if not refs:
        raise ValueError("stable upstream digest unavailable")
    return sorted(refs)[0]


def main():
    wrapper = Path(__file__).resolve().parents[3] / "scripts/with-iac-tmp"
    if os.environ.get("IAC_TMP_ACTIVE") != "1" and wrapper.is_file():
        os.execv(wrapper, [str(wrapper), sys.executable, *sys.argv])

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute or socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("Refusing image load outside authorized CT637 --execute")
    root = args.manifest.parent.resolve()
    if args.manifest.is_symlink() or not args.manifest.is_file():
        raise ValueError("deployment manifest must be a non-symlink regular file")
    manifest = json.loads(args.manifest.read_text())
    if manifest.get("schema_version") != "lss-oci-distribution-v1" or manifest.get("platform") != "linux/amd64":
        raise ValueError("unsupported distribution manifest")
    if set(manifest.get("components", {})) != set(COMPONENTS):
        raise ValueError("exact five custom components required")
    package_path = Path(__file__).with_name("package-lss-oci-distribution.py")
    spec = importlib.util.spec_from_file_location("lss_distribution_verify", package_path)
    package = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(package)
    archives = []
    for name, record in manifest["components"].items():
        path = root / record["oci_archive"]
        if path.is_symlink() or not path.is_file():
            raise ValueError("OCI archive must be a non-symlink regular file")
        if file_sha(path) != record["oci_archive_sha256"]:
            raise ValueError("OCI archive checksum mismatch: " + name)
        package.verify_oci(path, record)
        archives.append((name, path, record))
    required = sum(path.stat().st_size for _, path, _ in archives) * 2 + 2**30
    if shutil.disk_usage(root).free < required:
        raise ValueError("insufficient CT637 space for verified image load")
    memory = dict(line.split(":", 1) for line in Path("/proc/meminfo").read_text().splitlines())
    available_kib = int(memory["MemAvailable"].strip().split()[0])
    if available_kib < 1024 * 1024 or os.getloadavg()[0] > 8:
        raise ValueError("CT637 memory/CPU pressure blocks image load")
    before = stable_identity()
    running = subprocess.check_output(["docker", "ps", "-q", "--filter",
                                       "label=com.docker.compose.project=sistenovo-crm-qa"], text=True).split()
    if len(before) != 10 or len(running) != 10:
        raise ValueError("stable Compose identity/availability changed before LSS load")
    subprocess.run(["docker", "volume", "inspect", "sistenovo-crm-qa_qa_postgres"],
                   check=True, stdout=subprocess.DEVNULL)
    if subprocess.check_output(["docker", "ps", "-aq", "--filter", "name=lss-"], text=True).split():
        raise ValueError("existing LSS containers require an explicit reviewed reconciliation")
    loaded = {}
    for name, path, record in archives:
        subprocess.run(["docker", "image", "load", "-i", str(path)], check=True, stdout=subprocess.DEVNULL)
        candidates = subprocess.check_output(["docker", "image", "ls", "-aq", "--no-trunc"], text=True).split()
        matching = []
        for candidate in candidates:
            diff_ids = docker_json("image", "inspect", "--format", "{{json .RootFS.Layers}}", candidate)
            if diff_ids != record["docker_diff_ids"]:
                continue
            with tempfile.TemporaryDirectory(prefix="lss-load-verify-") as temporary:
                saved = Path(temporary) / "image.tar"
                subprocess.run(["docker", "image", "save", "--output", str(saved), candidate], check=True,
                               stdout=subprocess.DEVNULL)
                try:
                    package.verify_docker_archive(saved, record)
                    matching.append(candidate)
                except ValueError:
                    continue
        if len(set(matching)) != 1:
            raise ValueError("exactly one config/DiffID-verified imported image required: " + name)
        actual = matching[0]
        loaded[name] = {"docker_image_id": actual, "oci_archive_sha256": record["oci_archive_sha256"],
                        "platform_manifest_digest": record["platform_manifest_digest"],
                        "image_config_digest": record["image_config_digest"]}
        print(f"{name} {actual} LOADED_AND_CONFIG_VERIFIED")
    upstream = json.loads((root / "upstream-artifacts.json").read_text())["artifacts"]
    values = {f"LSS_{name.upper().replace('-', '_')}_IMAGE": row["docker_image_id"]
              for name, row in loaded.items()}
    values.update({
        "LSS_POSTGRES_IMAGE": upstream["postgresql"]["image_reference"],
        "LSS_N8N_IMAGE": upstream["n8n"]["image_reference"],
        "LSS_REDIS_IMAGE": upstream["redis"]["image_reference"],
        "LSS_NGINX_IMAGE": upstream["crm-ui-nginx"]["image_reference"],
        "LSS_GOTRUE_IMAGE": stable_reference("sistenovo-crm-qa-auth-1"),
        "LSS_MAILPIT_IMAGE": stable_reference("sistenovo-crm-qa-mailpit-1"),
    })
    for key in ("LSS_POSTGRES_IMAGE", "LSS_N8N_IMAGE", "LSS_REDIS_IMAGE", "LSS_NGINX_IMAGE",
                "LSS_GOTRUE_IMAGE", "LSS_MAILPIT_IMAGE"):
        subprocess.run(["docker", "pull", values[key]], check=True, stdout=subprocess.DEVNULL)
    output = root / "runtime-images.env"
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        for key, value in sorted(values.items()):
            stream.write(f"{key}={value}\n")
    after_running = subprocess.check_output(["docker", "ps", "-q", "--filter",
                                             "label=com.docker.compose.project=sistenovo-crm-qa"], text=True).split()
    if stable_identity() != before or len(after_running) != 10:
        raise ValueError("stable QA identity/availability changed during image load")
    receipt = root / "image-load-receipt.json"
    fd = os.open(receipt, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        json.dump({"result": "PASS", "source_commit": manifest["source_commit"],
                   "components": loaded}, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print("All five custom and six upstream immutable references verified; stable QA preserved.")


if __name__ == "__main__":
    main()
