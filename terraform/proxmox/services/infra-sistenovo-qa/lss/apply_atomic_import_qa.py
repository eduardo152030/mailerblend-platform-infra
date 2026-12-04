#!/usr/bin/env python3
"""Apply migration 30 only to the isolated LSS integrated QA database."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import socket
import subprocess

from apply_wave1_qa import CONTAINER, GRANTS, PROJECT, digest, docker, privileges_ready, project_identity, sql

REHEARSAL = "lss-migration-rehearsal-postgres-1"

MIGRATION = Path("/opt/lss-qa/migrations/30.sql")
EXPECTED_SHA256 = "9371b93e7a7c0e608f01b7d3c44d7583d4deb25f0f7cb33f8a86c1f15f34b246"
EXPECTED_TABLES = ("linkedin_import_batches", "linkedin_import_items")


def verify_isolated_restore(backup):
    database = f"lss_restore_check_{os.getpid()}"
    docker("exec", REHEARSAL, "createdb", "-U", "postgres", database)
    try:
        with backup.open("rb") as source:
            docker("exec", "-i", REHEARSAL, "pg_restore", "-U", "postgres", "-d", database,
                   stdin=source, stdout=subprocess.DEVNULL)
        restored = docker("exec", REHEARSAL, "psql", "-U", "postgres", "-d", database,
                          "-Atc", "SELECT to_regclass('public.linkedin_leads')", stdout=subprocess.PIPE, text=True).stdout.strip()
        if restored != "linkedin_leads":
            raise RuntimeError("Isolated restore verification failed")
    finally:
        docker("exec", REHEARSAL, "dropdb", "-U", "postgres", database)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acknowledge", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if socket.gethostname() != "infra-sistenovo-qa" or args.acknowledge != f"{PROJECT}:atomic-import-30":
        raise SystemExit("Refusing migration 30 outside acknowledged integrated LSS QA")
    if project_identity() != PROJECT:
        raise SystemExit("Unexpected CRM PostgreSQL Compose project")
    lock = Path("/tmp/lss-qa-heavy.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("Another LSS QA operation is active") from None
    identity = sql("SELECT current_database(), current_user").stdout.strip().split("|")
    if identity != ["lss_crm_qa", "postgres"]:
        raise SystemExit("Unexpected migration database or role")
    core = sql("SELECT to_regclass('public.linkedin_action_events'), to_regclass('public.linkedin_query_mutation_requests')").stdout.strip()
    if "|" not in core or any(not value for value in core.split("|")):
        raise SystemExit("Wave 1 base is incomplete")
    if digest(MIGRATION) != EXPECTED_SHA256:
        raise SystemExit("Migration 30 hash mismatch")
    existing = sql("SELECT to_regclass('public.linkedin_import_batches'), to_regclass('public.linkedin_import_items')").stdout.strip().split("|")
    if any(existing) and not all(existing):
        raise SystemExit("Partial migration 30 state requires reconciliation")
    changed = not all(existing) or not privileges_ready()
    backup = None
    if changed:
        backup_dir = Path("/opt/lss-qa/backups")
        backup_dir.mkdir(mode=0o700, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = backup_dir / f"lss-crm-pre-import30-{stamp}-{os.getpid()}.dump"
        with backup.open("xb") as target:
            docker("exec", CONTAINER, "pg_dump", "-U", "postgres", "-d", "lss_crm_qa", "-Fc", stdout=target)
        os.chmod(backup, 0o600)
        if backup.stat().st_size == 0:
            raise SystemExit("Empty pre-migration backup")
        verify_isolated_restore(backup)
        if not all(existing):
            sql(None, MIGRATION)
        sql(GRANTS)
    verification = sql("""SELECT
        to_regclass('public.linkedin_import_batches'),
        to_regclass('public.linkedin_import_items'),
        EXISTS(SELECT 1 FROM information_schema.columns WHERE table_name='linkedin_leads' AND column_name='canonical_url'),
        EXISTS(SELECT 1 FROM pg_indexes WHERE indexname='linkedin_leads_canonical_url_key')
    """).stdout.strip().split("|")
    if verification != ["linkedin_import_batches", "linkedin_import_items", "t", "t"] or not privileges_ready():
        raise SystemExit("Migration 30 verification failed; retained backup must be used for authorized rollback")
    evidence = {
        "schema_version": "lss-atomic-import-migration-v1", "project": PROJECT,
        "database": "lss_crm_qa", "changed": changed,
        "migration_sha256": EXPECTED_SHA256,
        "backup_sha256": digest(backup) if backup else None,
        "backup_bytes": backup.stat().st_size if backup else None,
        "isolated_restore_verified": bool(backup), "secrets_included": False,
    }
    args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
