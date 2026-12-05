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
import sys

from apply_wave1_qa import CONTAINER, GRANTS, PROJECT, digest, docker
from reconcile_lss_parity import consumer_grants_ready

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services/infra-composable-crm/api"))
from app.linkedin_identity import canonical_linkedin_url

REHEARSAL = "lss-migration-rehearsal-postgres-1"

MIGRATION = Path("/opt/lss-qa/migrations/30.sql")
EXPECTED_SHA256 = "a4ab48b79041c180ee443a34d0a375c9f7a662bce4bd2b0cd04dfa3321169eed"
EXPECTED_TABLES = ("linkedin_import_batches", "linkedin_import_items")


def execute_sql(container, database, statement=None, input_path=None):
    command = ["exec"]
    if input_path:
        command.append("-i")
    command += [container, "psql", "-U", "postgres", "-d", database, "-v", "ON_ERROR_STOP=1", "-At"]
    if statement:
        command += ["-c", statement]
    if input_path:
        with input_path.open("rb") as source:
            return docker(*command, stdin=source, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return docker(*command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def compose_project(container):
    return docker("inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}',
                  container, stdout=subprocess.PIPE, text=True).stdout.strip()


def restore_target_identity():
    project = compose_project(REHEARSAL)
    if project != "lss-migration-rehearsal":
        raise SystemExit("Unexpected restore target Compose project")
    roles = docker("exec", REHEARSAL, "psql", "-U", "postgres", "-d", "postgres", "-Atc",
                   "SELECT rolname FROM pg_roles WHERE rolname IN ('lss_auth','lss_crm','lss_test') ORDER BY 1",
                   stdout=subprocess.PIPE, text=True).stdout.splitlines()
    if roles != ["lss_auth", "lss_crm", "lss_test"]:
        raise SystemExit("Restricted rehearsal restore roles are missing")


def canonicalization_preflight(execute):
    has_column = execute("SELECT count(*) FROM information_schema.columns WHERE table_schema='public' AND table_name='linkedin_leads' AND column_name='canonical_url'").stdout.strip() == "1"
    predicate = "canonical_url IS NULL" if has_column else "true"
    rows = execute(f"SELECT id,linkedin_url FROM linkedin_leads WHERE {predicate} ORDER BY id").stdout.splitlines()
    identities = {}
    for row in rows:
        lead_id, url = row.split("|", 1)
        try:
            identity = canonical_linkedin_url(url)
        except ValueError as error:
            raise SystemExit(f"Historical canonicalization preflight failed for {lead_id}: {error}") from None
        identities.setdefault(identity, []).append(lead_id)
    collisions = {identity: ids for identity, ids in identities.items() if len(ids) > 1}
    if collisions:
        raise SystemExit("Historical canonicalization collisions require reviewed resolution; no silent merge")


def verify_isolated_restore(backup):
    restore_target_identity()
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
    parser.add_argument("--target", choices=("integrated", "rehearsal"), default="integrated")
    args = parser.parse_args()
    container = REHEARSAL if args.target == "rehearsal" else CONTAINER
    database = "postgres" if args.target == "rehearsal" else "lss_crm_qa"
    expected_project = "lss-migration-rehearsal" if args.target == "rehearsal" else PROJECT
    if socket.gethostname() != "infra-sistenovo-qa" or args.acknowledge != f"{expected_project}:atomic-import-30":
        raise SystemExit("Refusing migration 30 outside acknowledged LSS QA target")
    if compose_project(container) != expected_project:
        raise SystemExit("Unexpected CRM PostgreSQL Compose project")
    run_sql = lambda statement=None, input_path=None: execute_sql(container, database, statement, input_path)
    lock = Path("/tmp/lss-qa-heavy.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("Another LSS QA operation is active") from None
    identity = run_sql("SELECT current_database(), current_user").stdout.strip().split("|")
    if identity != [database, "postgres"]:
        raise SystemExit("Unexpected migration database or role")
    core = run_sql("SELECT to_regclass('public.linkedin_action_events'), to_regclass('public.linkedin_query_mutation_requests')").stdout.strip()
    if "|" not in core or any(not value for value in core.split("|")):
        raise SystemExit("Wave 1 base is incomplete")
    if digest(MIGRATION) != EXPECTED_SHA256:
        raise SystemExit("Migration 30 hash mismatch")
    existing = run_sql("SELECT to_regclass('public.linkedin_import_batches'), to_regclass('public.linkedin_import_items')").stdout.strip().split("|")
    if any(existing) and not all(existing):
        raise SystemExit("Partial migration 30 state requires reconciliation")
    canonicalization_preflight(run_sql)
    changed = not all(existing) or not consumer_grants_ready(container, database)
    backup = None
    if changed:
        backup_dir = Path("/opt/lss-qa/backups")
        backup_dir.mkdir(mode=0o700, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = backup_dir / f"lss-crm-pre-import30-{stamp}-{os.getpid()}.dump"
        with backup.open("xb") as target:
            docker("exec", container, "pg_dump", "-U", "postgres", "-d", database, "-Fc", stdout=target)
        os.chmod(backup, 0o600)
        if backup.stat().st_size == 0:
            raise SystemExit("Empty pre-migration backup")
        verify_isolated_restore(backup)
        if not all(existing):
            run_sql(None, MIGRATION)
        run_sql(GRANTS)
    verification = run_sql("""SELECT
        to_regclass('public.linkedin_import_batches'),
        to_regclass('public.linkedin_import_items'),
        EXISTS(SELECT 1 FROM information_schema.columns WHERE table_name='linkedin_leads' AND column_name='canonical_url'),
        EXISTS(SELECT 1 FROM pg_indexes WHERE indexname='linkedin_leads_canonical_url_key')
    """).stdout.strip().split("|")
    if verification != ["linkedin_import_batches", "linkedin_import_items", "t", "t"] or not consumer_grants_ready(container, database):
        raise SystemExit("Migration 30 verification failed; retained backup must be used for authorized rollback")
    evidence = {
        "schema_version": "lss-atomic-import-migration-v1", "project": expected_project,
        "database": database, "changed": changed,
        "migration_sha256": EXPECTED_SHA256,
        "backup_sha256": digest(backup) if backup else None,
        "backup_bytes": backup.stat().st_size if backup else None,
        "isolated_restore_verified": bool(backup), "secrets_included": False,
    }
    args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
