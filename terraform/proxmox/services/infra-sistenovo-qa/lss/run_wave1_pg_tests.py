#!/usr/bin/env python3
"""Run Wave 1 tests only against the acknowledged disposable CT637 rehearsal."""
import argparse
import fcntl
import json
from pathlib import Path
import socket
import stat
import subprocess
import time

PROJECT = "lss-migration-rehearsal"
CONTAINER = "lss-migration-rehearsal-postgres-1"
ENV_FILE = Path("/opt/lss-qa/lss-rehearsal.env")
SOURCE = Path(__file__).resolve().parents[3]
API = SOURCE / "services/infra-composable-crm/api"


def docker_format(template):
    return subprocess.run(
        ["docker", "inspect", "--format", template, CONTAINER],
        check=True, capture_output=True, text=True, timeout=10,
    ).stdout.strip()


def rehearsal_dsn():
    if docker_format('{{index .Config.Labels "com.docker.compose.project"}}') != PROJECT:
        raise ValueError("Unexpected PostgreSQL Compose identity")
    mode = stat.S_IMODE(ENV_FILE.stat().st_mode)
    if mode & 0o077:
        raise ValueError("Rehearsal environment must be private")
    password = "lss_test"  # Versioned, disposable-only credential; never a production secret.
    return f"postgresql://lss_test:{password}@127.0.0.1:5432/postgres", password


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True)
    parser.add_argument("--test-libs", type=Path, required=True)
    parser.add_argument("--acknowledge", required=True)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    if socket.gethostname() != "infra-sistenovo-qa" or args.acknowledge != PROJECT:
        raise SystemExit("Refusing tests outside the acknowledged CT637 disposable rehearsal")
    if not API.is_dir() or not args.test_libs.is_dir() or args.image.endswith(":latest"):
        raise SystemExit("Missing versioned source/test libraries or mutable test image")
    image = subprocess.run(["docker", "image", "inspect", "--format", "{{.Id}}", args.image],
                           capture_output=True, text=True, timeout=10)
    if image.returncode or not image.stdout.strip():
        raise SystemExit("Test OCI image is not locally available")
    image_identity = image.stdout.strip()
    if args.image.startswith("sha256:") and args.image != image_identity:
        raise SystemExit("Test OCI image identity mismatch")
    started = time.monotonic()
    with Path("/tmp/lss-qa-heavy.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another LSS E2E or rehearsal is active") from None
        dsn, password = rehearsal_dsn()
        container_api = "/work/terraform/proxmox/services/infra-composable-crm/api"
        command = [
            "docker", "run", "--rm", "--network", f"container:{CONTAINER}",
            "-v", f"{SOURCE.parent.parent}:/work:ro",
            "-v", f"{args.test_libs}:/opt/testlibs:ro",
            "-e", "PYTHONPATH=/opt/testlibs", "-e", f"LSS_TEST_PG_DSN={dsn}",
            "-e", f"LSS_TEST_PG_RESET_ACK={PROJECT}:postgres:lss_test",
            "-w", container_api, "--entrypoint", "python", image_identity,
            "-m", "pytest", "tests/test_linkedin_wave1.py", "tests/test_commercial_config.py", "-v", "--tb=short",
        ]
        try:
            result = subprocess.run(command + ["tests/test_commercial_config.py", "tests/test_linkedin_atomic_import.py", "tests/test_linkedin_research.py"],
                                    capture_output=True, text=True, timeout=300)
            output = result.stdout + result.stderr
            returncode = result.returncode
        except subprocess.TimeoutExpired as error:
            output = (error.stdout or "") + (error.stderr or "")
            returncode = 124
        output = output.replace(password, "<redacted>").replace(dsn, "<redacted>")
        print(output)
    evidence = {
        "schema_version": "lss-wave1-pg-tests-v1",
        "project": PROJECT,
        "test_files": ["tests/test_linkedin_wave1.py", "tests/test_commercial_config.py", "tests/test_linkedin_atomic_import.py", "tests/test_linkedin_research.py"],
        "exit_code": returncode,
        "duration_seconds": round(time.monotonic() - started, 3),
        "database_role": "lss_test", "network": f"container:{CONTAINER}",
        "image_identity": image_identity,
        "secrets_included": False,
    }
    if args.evidence:
        args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
    print(json.dumps(evidence, sort_keys=True))
    raise SystemExit(returncode)


if __name__ == "__main__":
    main()
