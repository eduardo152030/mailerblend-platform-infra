#!/usr/bin/env python3
"""Guarded migration 31 application for rehearsal or authorized integrated QA."""
import argparse
from datetime import datetime, timezone
import fcntl
import json
import os
from pathlib import Path
import socket

from apply_atomic_import_qa import compose_project, execute_sql, verify_isolated_restore
from apply_wave1_qa import CONTAINER, PROJECT, digest, docker
from research_privileges import RESEARCH_PRIVILEGES

ROOT = Path("/opt/lss-qa/migrations")
MIGRATION = ROOT / "31.sql"
EXPECTED_SHA256 = "76f303e57d64d3abbc756a3ad451187869f09f23caf7d5b3e387ff6cad982321"
GRANTS = """GRANT SELECT, INSERT, UPDATE ON linkedin_research_requests TO lss_crm;
GRANT SELECT, INSERT ON linkedin_research_evidence TO lss_crm;
REVOKE UPDATE, DELETE ON linkedin_research_evidence FROM lss_crm;
REVOKE DELETE ON linkedin_research_requests FROM lss_crm;
""" + RESEARCH_PRIVILEGES


def grants_ready(container, database):
    return execute_sql(container, database, """SELECT
      has_table_privilege('lss_crm','linkedin_research_requests','SELECT'),
      has_table_privilege('lss_crm','linkedin_research_requests','INSERT'),
      has_table_privilege('lss_crm','linkedin_research_requests','UPDATE'),
      NOT has_table_privilege('lss_crm','linkedin_research_requests','DELETE'),
      has_table_privilege('lss_crm','linkedin_research_evidence','SELECT'),
      has_table_privilege('lss_crm','linkedin_research_evidence','INSERT'),
      NOT has_table_privilege('lss_crm','linkedin_research_evidence','UPDATE'),
      NOT has_table_privilege('lss_crm','linkedin_research_evidence','DELETE')""").stdout.strip() == "t|t|t|t|t|t|t|t"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acknowledge", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--target", choices=("integrated", "rehearsal"), default="rehearsal")
    args = parser.parse_args()
    rehearsal = args.target == "rehearsal"
    container = "lss-migration-rehearsal-postgres-1" if rehearsal else CONTAINER
    database = "postgres" if rehearsal else "lss_crm_qa"
    expected_project = "lss-migration-rehearsal" if rehearsal else PROJECT
    if socket.gethostname() != "infra-sistenovo-qa" or args.acknowledge != f"{expected_project}:research-evidence-31":
        raise SystemExit("Refusing migration 31 outside acknowledged LSS QA target")
    if compose_project(container) != expected_project:
        raise SystemExit("Unexpected CRM PostgreSQL Compose project")
    run_sql = lambda statement=None, input_path=None: execute_sql(container, database, statement, input_path)
    lock = Path("/tmp/lss-qa-heavy.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("Another LSS QA operation is active") from None
    if run_sql("SELECT current_database(),current_user").stdout.strip() != f"{database}|postgres":
        raise SystemExit("Unexpected migration database or role")
    if run_sql("SELECT to_regclass('public.linkedin_import_batches')").stdout.strip() != "linkedin_import_batches":
        raise SystemExit("Migration 30 base is missing")
    if digest(MIGRATION) != EXPECTED_SHA256:
        raise SystemExit("Migration 31 hash mismatch")
    existing = run_sql("SELECT to_regclass('public.linkedin_research_requests'),to_regclass('public.linkedin_research_evidence')").stdout.strip().split("|")
    if any(existing) and not all(existing):
        raise SystemExit("Partial migration 31 state requires reconciliation")
    changed = not all(existing) or not grants_ready(container, database)
    backup = None
    if changed:
        backup_dir = Path("/opt/lss-qa/backups")
        backup_dir.mkdir(mode=0o700, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = backup_dir / f"lss-crm-pre-research31-{stamp}-{os.getpid()}.dump"
        with backup.open("xb") as target:
            docker("exec", container, "pg_dump", "-U", "postgres", "-d", database, "-Fc", stdout=target)
        os.chmod(backup, 0o600)
        if backup.stat().st_size == 0:
            raise SystemExit("Empty pre-migration backup")
        verify_isolated_restore(backup)
        if not all(existing):
            run_sql(None, MIGRATION)
        run_sql(GRANTS)
    verification = run_sql("SELECT to_regclass('public.linkedin_research_requests'),to_regclass('public.linkedin_research_evidence')").stdout.strip().split("|")
    if not all(verification) or not grants_ready(container, database):
        raise SystemExit("Migration 31 verification failed; retained backup must be used for authorized rollback")
    evidence = {"schema_version": "lss-research-migration-v1", "project": expected_project,
                "database": database, "changed": changed, "migration_sha256": EXPECTED_SHA256,
                "backup_sha256": digest(backup) if backup else None,
                "backup_bytes": backup.stat().st_size if backup else None,
                "isolated_restore_verified": bool(backup), "effective_grants": True, "secrets_included": False}
    args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
