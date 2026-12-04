#!/usr/bin/env python3
"""Run Wave 1 tests only against the acknowledged disposable CT637 rehearsal."""
import argparse
import fcntl
import json
import os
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
    values = {}
    for line in ENV_FILE.read_text().splitlines():
        key, separator, value = line.partition("=")
        if separator and key in {"LSS_REHEARSAL_PASSWORD"}:
            values[key] = value
    password = values.get("LSS_REHEARSAL_PASSWORD", "")
    address = docker_format("{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}")
    if not password or not address:
        raise ValueError("Incomplete disposable PostgreSQL configuration")
    return f"postgresql://postgres:{password}@{address}:5432/postgres", password


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, required=True)
    parser.add_argument("--acknowledge", required=True)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    if socket.gethostname() != "infra-sistenovo-qa" or args.acknowledge != PROJECT:
        raise SystemExit("Refusing tests outside the acknowledged CT637 disposable rehearsal")
    if not args.python.is_file() or not API.is_dir():
        raise SystemExit("Missing private test interpreter or versioned CRM source")
    started = time.monotonic()
    with Path("/tmp/lss-qa-heavy.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another LSS E2E or rehearsal is active") from None
        dsn, password = rehearsal_dsn()
        environment = dict(os.environ)
        environment.update(LSS_TEST_PG_DSN=dsn, LSS_TEST_PG_RESET_ACK=PROJECT)
        try:
            result = subprocess.run(
                [str(args.python), "-m", "pytest", "tests/test_linkedin_wave1.py", "-v", "--tb=short"],
                cwd=API, env=environment, capture_output=True, text=True, timeout=300,
            )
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
        "test_file": "tests/test_linkedin_wave1.py",
        "exit_code": returncode,
        "duration_seconds": round(time.monotonic() - started, 3),
        "secrets_included": False,
    }
    if args.evidence:
        args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
    print(json.dumps(evidence, sort_keys=True))
    raise SystemExit(returncode)


if __name__ == "__main__":
    main()
