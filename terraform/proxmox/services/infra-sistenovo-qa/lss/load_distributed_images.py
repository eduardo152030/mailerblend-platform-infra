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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute or socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("Refusing image load outside authorized CT637 --execute")
    root = args.manifest.parent.resolve()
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
        path = root / record["docker_archive"]
        if file_sha(path) != record["docker_archive_sha256"]:
            raise ValueError("Docker archive checksum mismatch: " + name)
        package.verify_docker_archive(path, record)
        archives.append((name, path, record["docker_image_id"]))
    required = sum(path.stat().st_size for _, path, _ in archives) * 2 + 2**30
    if shutil.disk_usage(root).free < required:
        raise ValueError("insufficient CT637 space for verified image load")
    before = stable_identity()
    running = subprocess.check_output(["docker", "ps", "-q", "--filter",
                                       "label=com.docker.compose.project=sistenovo-crm-qa"], text=True).split()
    if len(before) != 10 or len(running) != 10:
        raise ValueError("stable Compose identity/availability changed before LSS load")
    subprocess.run(["docker", "volume", "inspect", "sistenovo-crm-qa_qa_postgres"],
                   check=True, stdout=subprocess.DEVNULL)
    if subprocess.check_output(["docker", "ps", "-aq", "--filter", "name=lss-"], text=True).split():
        raise ValueError("existing LSS containers require an explicit reviewed reconciliation")
    for name, path, expected in archives:
        subprocess.run(["docker", "image", "load", "-i", str(path)], check=True, stdout=subprocess.DEVNULL)
        actual = subprocess.check_output(["docker", "image", "inspect", "--format", "{{.Id}}", expected], text=True).strip()
        if actual != expected:
            raise ValueError("loaded image ID mismatch: " + name)
        print(f"{name} {expected} LOADED")
    upstream = json.loads((root / "upstream-artifacts.json").read_text())["artifacts"]
    values = {f"LSS_{name.upper().replace('-', '_')}_IMAGE": identity
              for name, _, identity in archives}
    values.update({
        "LSS_CRM_API_IMAGE": manifest["components"]["crm-api"]["docker_image_id"],
        "LSS_CRM_UI_IMAGE": manifest["components"]["crm-ui"]["docker_image_id"],
        "LSS_MOCK_IMAGE": manifest["components"]["mock"]["docker_image_id"],
        "LSS_E2E_IMAGE": manifest["components"]["e2e"]["docker_image_id"],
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
    print("All five custom and six upstream immutable references verified; stable QA preserved.")


if __name__ == "__main__":
    main()
