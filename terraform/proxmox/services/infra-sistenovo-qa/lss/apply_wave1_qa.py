#!/usr/bin/env python3
"""Apply the reviewed empty-schema Wave 1 migrations only to integrated LSS QA."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research_privileges import RESEARCH_PRIVILEGES

PROJECT = "lss-integrated-qa"
CONTAINER = "lss-integrated-qa-crm-postgres-1"
ROOT = Path("/opt/lss-qa/migrations")
MIGRATIONS = {
    "00-base.sql": "0f4535ee22d56ca4b692345795cabc3c8d345b2ab9c5bde3c2255c513f910f39",
    "28.sql": "6a5dda4fec2b626e21496b0b36bf8b6022601d93dc5f180159880da9c2d5f39b",
    "29.sql": "9c0c3450e67313c31d3af6c01248f9dba9579452f308be46668cee28d4a7891f",
}
TABLES = (
    "linkedin_leads", "linkedin_attempts", "linkedin_approvals", "linkedin_conversations",
    "linkedin_lead_lifecycle", "linkedin_action_events", "linkedin_query_history",
    "linkedin_query_mutation_requests",
)
GRANTS = """
GRANT USAGE ON SCHEMA public TO lss_crm;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO lss_crm;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO lss_crm;
""" + RESEARCH_PRIVILEGES


COMPATIBILITY = """
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS contacto_id uuid;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS wait_window_days integer DEFAULT 14;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS next_action_at timestamptz;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS web_signal_hash varchar(64);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS web_last_checked_at timestamptz;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS places_place_id varchar(255);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS places_rating numeric(2,1);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS places_user_ratings_total integer;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS places_types text[];
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS places_website varchar(500);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS places_address text;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS places_last_checked_at timestamptz;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS places_signal_hash varchar(64);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS signal_changed boolean DEFAULT false;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS last_signal_check_at timestamptz;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS ab_test_group varchar(50);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS research_data jsonb;
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS research_depth varchar(20);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS research_completed_at timestamptz;
"""


def privileges_ready():
    result = sql("""SELECT bool_and(
        CASE tablename
            WHEN 'linkedin_research_evidence' THEN
                has_table_privilege('lss_crm', tablename, 'SELECT') AND
                has_table_privilege('lss_crm', tablename, 'INSERT') AND
                NOT has_table_privilege('lss_crm', tablename, 'UPDATE') AND
                NOT has_table_privilege('lss_crm', tablename, 'DELETE')
            WHEN 'linkedin_research_requests' THEN
                has_table_privilege('lss_crm', tablename, 'SELECT') AND
                has_table_privilege('lss_crm', tablename, 'INSERT') AND
                has_table_privilege('lss_crm', tablename, 'UPDATE') AND
                NOT has_table_privilege('lss_crm', tablename, 'DELETE')
            ELSE
                has_table_privilege('lss_crm', tablename, 'SELECT') AND
                has_table_privilege('lss_crm', tablename, 'INSERT') AND
                has_table_privilege('lss_crm', tablename, 'UPDATE') AND
                has_table_privilege('lss_crm', tablename, 'DELETE')
        END
    ) FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'linkedin_%'""").stdout.strip()
    return result == "t"


def columns_ready():
    result = sql("""SELECT count(*) FROM information_schema.columns
        WHERE table_schema='public' AND table_name='linkedin_leads' AND column_name IN
        ('contacto_id','wait_window_days','next_action_at','web_signal_hash','web_last_checked_at',
         'places_place_id','places_rating','places_user_ratings_total','places_types','places_website',
         'places_address','places_last_checked_at','places_signal_hash','signal_changed',
         'last_signal_check_at','ab_test_group','research_data','research_depth','research_completed_at')
    """).stdout.strip()
    return result == "19"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def docker(*args, **kwargs):
    return subprocess.run(["docker", *args], check=True, timeout=120, **kwargs)


def sql(statement, input_path=None):
    command = ["exec"]
    if input_path:
        command.append("-i")
    command += [CONTAINER, "psql", "-U", "postgres", "-d", "lss_crm_qa", "-v", "ON_ERROR_STOP=1", "-At"]
    if statement:
        command += ["-c", statement]
    if input_path:
        with input_path.open("rb") as source:
            return docker(*command, stdin=source, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return docker(*command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def project_identity():
    return docker("inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}',
                  CONTAINER, stdout=subprocess.PIPE, text=True).stdout.strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acknowledge", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if socket.gethostname() != "infra-sistenovo-qa" or args.acknowledge != f"{PROJECT}:wave1-empty-schema":
        raise SystemExit("Refusing migration outside the acknowledged empty LSS QA schema")
    lock = Path("/tmp/lss-qa-heavy.lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("Another LSS QA operation is active") from None
    if project_identity() != PROJECT:
        raise SystemExit("Unexpected CRM PostgreSQL project")
    identity = sql("SELECT current_database(), current_user").stdout.strip().split("|")
    if identity != ["lss_crm_qa", "postgres"]:
        raise SystemExit("Unexpected migration database or role")
    existing = sql("SELECT to_regclass('public.linkedin_leads'), to_regclass('public.linkedin_action_events'), "
                   "to_regclass('public.linkedin_query_mutation_requests')").stdout.strip().split("|")
    complete = all(existing)
    if any(existing) and not complete:
        raise SystemExit("Partial Wave 1 schema requires reconciliation; no migration was attempted")
    changed = not complete or not privileges_ready() or not columns_ready()
    if not changed:
        evidence = {"project": PROJECT, "changed": False,
                    "reason": "Wave 1 schema complete; LSS runtime privileges verified"}
        args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
        print(json.dumps(evidence, sort_keys=True))
        return
    for name, expected in MIGRATIONS.items():
        if digest(ROOT / name) != expected:
            raise SystemExit(f"Migration hash mismatch: {name}")

    backup_dir = Path("/opt/lss-qa/backups")
    backup_dir.mkdir(mode=0o700, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = backup_dir / f"lss-crm-pre-wave1-{stamp}-{os.getpid()}.dump"
    with backup.open("xb") as target:
        docker("exec", CONTAINER, "pg_dump", "-U", "postgres", "-d", "lss_crm_qa", "-Fc", stdout=target)
    os.chmod(backup, 0o600)
    if backup.stat().st_size == 0:
        raise SystemExit("Empty backup; migration aborted")
    try:
        if not complete:
            for name in MIGRATIONS:
                sql(None, ROOT / name)
            found = sql("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tablename LIKE 'linkedin_%'").stdout.splitlines()
            missing = sorted(set(TABLES) - set(found))
            if missing:
                raise RuntimeError("Missing expected tables: " + ",".join(missing))
            trigger = sql("SELECT count(*) FROM pg_trigger WHERE tgname='linkedin_action_events_append_only'").stdout.strip()
            if trigger != "1":
                raise RuntimeError("Append-only trigger missing")
        sql("BEGIN;\n" + COMPATIBILITY + GRANTS + "\nCOMMIT;")
        if not privileges_ready() or not columns_ready():
            raise RuntimeError("LSS runtime privileges or columns missing")
    except Exception:
        print(f"Migration failed; private rollback dump retained at {backup}")
        raise
    evidence = {
        "schema_version": "lss-wave1-migration-v1", "project": PROJECT, "changed": True,
        "database": "lss_crm_qa", "migrations": MIGRATIONS,
        "backup_sha256": digest(backup), "backup_bytes": backup.stat().st_size,
        "secrets_included": False,
    }
    args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
    print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
