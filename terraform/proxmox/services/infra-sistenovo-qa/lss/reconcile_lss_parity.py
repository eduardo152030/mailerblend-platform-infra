#!/usr/bin/env python3
"""Additively reconcile LSS QA with the versioned production baseline schema."""
import argparse
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from research_privileges import RESEARCH_PRIVILEGES

REHEARSAL = "lss-migration-rehearsal-postgres-1"
INTEGRATED = "lss-integrated-qa-crm-postgres-1"
ROOT = Path("/opt/lss-qa/migrations/parity")
REFERENCE = "lss_reference"
MIGRATIONS = {
    "00_crm_schema_v2_robusto.sql": "5a5aad95c7f7083d4f41bc531037c38ec9669c1d5ccbad8d89d5eda82675e30b",
    "10_linkedin_migrations_linkedin_sourcing.sql": "f769aa9363aaa76dd185738efa3a3dab8ac45cd4044a3f8bb8f4d9f2d6295e5b",
    "10.2_linkedin_fix_index_final.sql": "515298e0bb17a6ecee7d1ed9b559d73a77c74df72b060f9e0bf36f316932d2d3",
    "11_linkedin_populate_knowledge_base.sql": "226d86e5e11ea9213458a515797a2925ca15fbc1e9ca9b4f5e567a08a8873178",
    "12_linkedin_migration_invite_templates.sql": "fe6afe9c177887361176649786255b74fa09100b359fdb7d6189865634dea86f",
    "12.1_linkedin_fix_get_template_function.sql": "80b40aae308643e2ff190a7492ab7844f390e7e9876f2d34ec89c34852cacac6",
    "13.linkedin_queries_kb_tables.sql": "0669d5105e17cb57db5e7f4321935f22590300a60e8d39698df72d8d279fab83",
    "13.2_linkedin_query_generator.sql": "76e4f631284fc00e51769bee44ee70140d11570c7f31f35829fe50bf48882945",
    "13.1_linkedin_queries_seed_data.sql": "a11d59fcea649bd4a2419a9601a009bc8fedbdb0ae59844e1154dad46d2b8956",
    "28.sql": "6a5dda4fec2b626e21496b0b36bf8b6022601d93dc5f180159880da9c2d5f39b",
    "29.sql": "9c0c3450e67313c31d3af6c01248f9dba9579452f308be46668cee28d4a7891f",
}
TARGETS = {
    "rehearsal": (REHEARSAL, "postgres", "lss-migration-rehearsal"),
    "integrated": (INTEGRATED, "lss_crm_qa", "lss-integrated-qa"),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def psql(container, database, statement=None, input_text=None):
    command = ["docker", "exec", "-i", container, "psql", "-U", "postgres", "-d", database,
               "-v", "ON_ERROR_STOP=1", "-At"]
    if statement:
        command += ["-c", statement]
    result = subprocess.run(command, input=input_text, capture_output=True, text=True, timeout=180)
    if result.returncode:
        raise RuntimeError("PostgreSQL operation failed: " + result.stderr[-1500:])
    return result.stdout


def project(container):
    return subprocess.run(
        ["docker", "inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}', container],
        check=True, capture_output=True, text=True, timeout=10,
    ).stdout.strip()


def split_sql(text):
    statements, current = [], []
    i, quote, dollar, line_comment, block_comment = 0, None, None, False, False
    while i < len(text):
        char = text[i]
        if line_comment:
            current.append(char)
            if char == "\n":
                line_comment = False
        elif block_comment:
            current.append(char)
            if text.startswith("*/", i):
                current.append("/")
                i += 1
                block_comment = False
        elif quote:
            current.append(char)
            if char == quote:
                if i + 1 < len(text) and text[i + 1] == quote:
                    current.append(text[i + 1])
                    i += 1
                else:
                    quote = None
        elif dollar:
            if text.startswith(dollar, i):
                current.append(dollar)
                i += len(dollar) - 1
                dollar = None
            else:
                current.append(char)
        elif text.startswith("--", i):
            current.extend(["-", "-"])
            i += 1
            line_comment = True
        elif text.startswith("/*", i):
            current.extend(["/", "*"])
            i += 1
            block_comment = True
        elif char in {"'", '"'}:
            current.append(char)
            quote = char
        elif char == "$":
            match = re.match(r"\$[A-Za-z_]*\$", text[i:])
            if match:
                dollar = match.group(0)
                current.append(dollar)
                i += len(dollar) - 1
            else:
                current.append(char)
        elif char == ";":
            current.append(char)
            statement = "".join(current).strip()
            if statement:
                statements.append(statement)
            current = []
        else:
            current.append(char)
        i += 1
    if "".join(current).strip():
        statements.append("".join(current).strip())
    return statements


def rows(output):
    return [line.split("|") for line in output.splitlines() if line]


def build_reference():
    for name, expected in MIGRATIONS.items():
        if digest(ROOT / name) != expected:
            raise ValueError(f"Migration hash mismatch: {name}")
    psql(REHEARSAL, "postgres", f"DROP SCHEMA IF EXISTS {REFERENCE} CASCADE; CREATE SCHEMA {REFERENCE}")
    for name in MIGRATIONS:
        sql = (ROOT / name).read_text().replace("public.", f"{REFERENCE}.")
        sql = sql.replace("search_path TO public", f"search_path TO {REFERENCE}")
        sql = sql.replace("search_path = public", f"search_path = {REFERENCE}")
        sql = sql.replace("search_path TO 'public'", f"search_path TO '{REFERENCE}'")
        sql = sql.replace("search_path = 'public'", f"search_path = '{REFERENCE}'")
        sql = "\n".join(line for line in sql.splitlines() if not line.lstrip().upper().startswith("DROP "))
        if name == "10_linkedin_migrations_linkedin_sourcing.sql":
            sql = sql.replace(
                "CREATE INDEX idx_activity_type_date ON linkedin_activity_log(activity_type, DATE(executed_at));",
                "CREATE INDEX IF NOT EXISTS idx_activity_type_executed ON linkedin_activity_log(activity_type, executed_at DESC);",
            ).replace("ADD CONSTRAINT IF NOT EXISTS", "ADD CONSTRAINT")
        elif name == "10.2_linkedin_fix_index_final.sql":
            sql = "CREATE INDEX IF NOT EXISTS idx_activity_type_executed ON linkedin_activity_log(activity_type, executed_at DESC);"
        elif name == "12_linkedin_migration_invite_templates.sql":
            sql = (sql[:sql.index("CREATE OR REPLACE FUNCTION get_template_for_lead(")]
                   + sql[sql.index("CREATE OR REPLACE FUNCTION increment_template_stats("):])
            for pack in ("GUARDIAN", "MOTOR", "ALL"):
                sql = sql.replace(f"SELECT * FROM get_template_for_lead('{pack}');", "")
        elif name == "12.1_linkedin_fix_get_template_function.sql":
            sql = sql[:sql.index("-- Test")]
        try:
            psql(REHEARSAL, "postgres", input_text=f"SET search_path={REFERENCE},public;\n" + sql)
        except RuntimeError as error:
            raise RuntimeError(f"Applying {name}: {error}") from None
    return subprocess.run(
        ["docker", "exec", REHEARSAL, "pg_dump", "-U", "postgres", "-d", "postgres",
         "--schema-only", f"--schema={REFERENCE}"],
        check=True, capture_output=True, text=True, timeout=120,
    ).stdout


def existing_objects(container, database):
    def query(sql):
        return rows(psql(container, database, sql))
    return {
        "tables": {row[0] for row in query("SELECT tablename FROM pg_tables WHERE schemaname='public'")},
        "sequences": {row[0] for row in query("SELECT relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='S'")},
        "columns": {tuple(row[:2]) for row in query("SELECT table_name,column_name FROM information_schema.columns WHERE table_schema='public'")},
        "constraints": {tuple(row[:2]) for row in query("SELECT conrelid::regclass::text,conname FROM pg_constraint")},
        "indexes": {row[0] for row in query("SELECT indexname FROM pg_indexes WHERE schemaname='public'")},
        "triggers": {tuple(row[:2]) for row in query("SELECT tgrelid::regclass::text,tgname FROM pg_trigger WHERE NOT tgisinternal")},
        "routines": {row[0] for row in query("SELECT routine_name FROM information_schema.routines WHERE routine_schema='public'")},
        "views": {row[0] for row in query("SELECT viewname FROM pg_views WHERE schemaname='public'")},
        "extensions": {row[0] for row in query("SELECT extname FROM pg_extension")},
    }


def filter_statements(statements, objects):
    accepted, counts = [], {key: 0 for key in ("tables", "sequences", "constraints", "indexes", "triggers", "functions", "views")}
    new_sequences = set()
    for statement in statements:
        normalized = statement.lstrip()
        while normalized.startswith(("--", "/*")):
            if normalized.startswith("--"):
                normalized = normalized.split("\n", 1)[1].lstrip() if "\n" in normalized else ""
            else:
                normalized = normalized.split("*/", 1)[1].lstrip()
        if not normalized or normalized.startswith(("SET ", "SELECT ", "COMMENT ", "GRANT ", "REVOKE ", "CREATE SCHEMA ", "\\")):
            continue
        sequence = re.match(r"CREATE SEQUENCE lss_reference\.([A-Za-z_][\w]*)", normalized)
        if sequence:
            if sequence[1] not in objects["sequences"]:
                accepted.append(normalized.replace("lss_reference.", "public."))
                new_sequences.add(sequence[1])
                counts["sequences"] += 1
            continue
        alter_sequence = re.match(r"ALTER SEQUENCE lss_reference\.([A-Za-z_][\w]*)", normalized)
        if alter_sequence:
            if alter_sequence[1] in new_sequences:
                accepted.append(normalized.replace("lss_reference.", "public."))
            continue
        table = re.match(r"CREATE TABLE (?:IF NOT EXISTS )?lss_reference\.([A-Za-z_][\w]*)", normalized)
        if table:
            if table[1] not in objects["tables"]:
                accepted.append("CREATE TABLE IF NOT EXISTS public." + normalized.split("lss_reference.", 1)[1].replace("lss_reference.", "public."))
                counts["tables"] += 1
            continue
        constraint = re.match(r"ALTER TABLE (?:ONLY\s+)?lss_reference\.([A-Za-z_][\w]*)\s+ADD CONSTRAINT\s+([A-Za-z_][\w]*)", normalized)
        if constraint:
            if (constraint[1], constraint[2]) not in objects["constraints"]:
                accepted.append(normalized.replace("lss_reference.", "public."))
                counts["constraints"] += 1
            continue
        index = re.match(r"CREATE (?:UNIQUE )?INDEX ([A-Za-z_][\w]*)", normalized)
        if index:
            if index[1] not in objects["indexes"]:
                accepted.append(normalized.replace("lss_reference.", "public."))
                counts["indexes"] += 1
            continue
        trigger = re.match(r"CREATE TRIGGER ([A-Za-z_][\w]*) .* ON lss_reference\.([A-Za-z_][\w]*)", normalized, re.DOTALL)
        if trigger:
            if (trigger[2], trigger[1]) not in objects["triggers"]:
                accepted.append(normalized.replace("lss_reference.", "public."))
                counts["triggers"] += 1
            continue
        routine = re.match(r"CREATE (?:OR REPLACE )?FUNCTION lss_reference\.([A-Za-z_][\w]*)", normalized)
        if routine:
            if routine[1] not in objects["routines"]:
                accepted.append(normalized.replace("lss_reference.", "public."))
                counts["functions"] += 1
            continue
        view = re.match(r"CREATE (?:MATERIALIZED )?VIEW lss_reference\.([A-Za-z_][\w]*)", normalized)
        if view:
            if view[1] not in objects["views"]:
                accepted.append(normalized.replace("lss_reference.", "public."))
                counts["views"] += 1
            continue
        extension = re.match(r'CREATE EXTENSION (?:IF NOT EXISTS )?"?([A-Za-z0-9_-]+)"?', normalized)
        if extension:
            if extension[1] not in objects["extensions"]:
                accepted.append(normalized)
            continue
        if normalized.startswith(("ALTER TABLE ", "ALTER FUNCTION ", "CREATE SEQUENCE ", "ALTER TYPE ")):
            continue
        if normalized.startswith("CREATE "):
            raise ValueError("Unsupported DDL in reference dump: " + normalized[:120])
    return accepted, counts


def missing_columns(container, database, target_database):
    reference_columns = rows(psql(REHEARSAL, database, """SELECT c.relname,a.attname,
        format_type(a.atttypid,a.atttypmod),a.attnotnull,pg_get_expr(d.adbin,d.adrelid)
        FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
        JOIN pg_attribute a ON a.attrelid=c.oid
        LEFT JOIN pg_attrdef d ON d.adrelid=c.oid AND d.adnum=a.attnum
        WHERE n.nspname='lss_reference' AND c.relkind='r' AND a.attnum>0 AND NOT a.attisdropped
        ORDER BY c.relname,a.attnum"""))
    target_columns = existing_objects(container, target_database)["columns"]
    statements = []
    for table, column, data_type, not_null, default in reference_columns:
        if (table, column) not in target_columns:
            definition = f'ALTER TABLE public."{table}" ADD COLUMN IF NOT EXISTS "{column}" {data_type}'
            if default:
                definition += " DEFAULT " + default.replace("lss_reference.", "public.")
            if not_null == "t":
                definition += " NOT NULL"
            statements.append(definition + ";")
    return statements


def validate_counts(before_counts, after_counts):
    preserved_after = {table: after_counts.get(table) for table in before_counts}
    if before_counts != preserved_after:
        differences = {table: (before, preserved_after[table])
                       for table, before in before_counts.items()
                       if before != preserved_after[table]}
        raise RuntimeError("Preserved row counts changed during additive reconciliation: " + str(differences))
    new_table_counts = {table: count for table, count in after_counts.items() if table not in before_counts}
    if any(new_table_counts.values()):
        raise RuntimeError("New tables unexpectedly contain rows: " + str(new_table_counts))


def ensure_extensions(container, database):
    statements = []
    for extension in ("uuid-ossp", "pg_trgm"):
        schema = psql(container, database,
            f"SELECT n.nspname FROM pg_extension e JOIN pg_namespace n ON n.oid=e.extnamespace WHERE e.extname='{extension}'").strip()
        if not schema:
            statements.append(f'CREATE EXTENSION IF NOT EXISTS "{extension}" WITH SCHEMA public;')
        elif schema != "public":
            statements.append(f'ALTER EXTENSION "{extension}" SET SCHEMA public;')
    return "\n".join(statements)


def ordered_statements(accepted, columns):
    create_sequences = [statement for statement in accepted if statement.startswith("CREATE SEQUENCE")]
    ownership = [statement for statement in accepted if statement.startswith("ALTER SEQUENCE")]
    tables = [statement for statement in accepted if statement.startswith("CREATE TABLE")]
    other = [statement for statement in accepted if not statement.startswith(("CREATE SEQUENCE", "ALTER SEQUENCE", "CREATE TABLE"))]
    return create_sequences + tables + columns + ownership + other


def lock_statements(tables):
    return [f'LOCK TABLE public."{table}" IN SHARE ROW EXCLUSIVE MODE;' for table in sorted(tables)]


def validation_sql(before_counts, new_tables, required_tables, integrated, sequences=()):
    lines = ["DO $validation$", "DECLARE observed bigint; BEGIN"]
    for table, expected in sorted(before_counts.items()):
        literal = table.replace("'", "''")
        lines.append(f"EXECUTE format('SELECT count(*) FROM public.%I', '{literal}') INTO observed;")
        lines.append(f"IF observed <> {expected} THEN RAISE EXCEPTION 'preserved count mismatch: {literal}'; END IF;")
    for table in sorted(set(new_tables) | set(required_tables)):
        literal = table.replace("'", "''")
        lines.append(f"IF to_regclass('public.{literal}') IS NULL THEN RAISE EXCEPTION 'required table missing: {literal}'; END IF;")
    for table in sorted(new_tables):
        literal = table.replace("'", "''")
        lines.append(f"EXECUTE format('SELECT count(*) FROM public.%I', '{literal}') INTO observed;")
        lines.append(f"IF observed <> 0 THEN RAISE EXCEPTION 'new table is not empty: {literal}'; END IF;")
    if integrated:
        for table in sorted(required_tables):
            literal = table.replace("'", "''")
            for privilege in ("SELECT", "INSERT", "UPDATE", "DELETE"):
                lines.append(f"IF NOT has_table_privilege('lss_crm', 'public.{literal}', '{privilege}') THEN RAISE EXCEPTION 'missing table grant: {literal} {privilege}'; END IF;")
        for sequence in sorted(sequences):
            literal = sequence.replace("'", "''")
            lines.append(f"IF NOT has_sequence_privilege('lss_crm', 'public.{literal}', 'USAGE') THEN RAISE EXCEPTION 'missing sequence grant: {literal}'; END IF;")
    lines.append("END $validation$;")
    return "\n".join(lines)


def table_counts(container, database):
    tables = [row[0] for row in rows(psql(container, database,
        "SELECT tablename FROM pg_tables WHERE schemaname='public'"))]
    counts = {}
    for table in tables:
        counts[table] = int(psql(container, database,
            f'SELECT count(*) FROM public."{table}"').strip())
    return counts


def consumer_grants_ready(container, database):
    result = psql(container, database, """WITH public_tables AS MATERIALIZED (
            SELECT tablename FROM pg_tables WHERE schemaname='public'
        ), public_sequences AS MATERIALIZED (
            SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='public' AND c.relkind='S'
        )
        SELECT
        has_schema_privilege('lss_crm', 'public', 'USAGE')
        AND NOT EXISTS (
            SELECT 1 FROM public_tables WHERE NOT (
                CASE tablename
                    WHEN 'linkedin_research_evidence' THEN
                        has_table_privilege('lss_crm', 'public.linkedin_research_evidence', 'SELECT') AND
                        has_table_privilege('lss_crm', 'public.linkedin_research_evidence', 'INSERT') AND
                        NOT has_table_privilege('lss_crm', 'public.linkedin_research_evidence', 'UPDATE') AND
                        NOT has_table_privilege('lss_crm', 'public.linkedin_research_evidence', 'DELETE')
                    WHEN 'linkedin_research_requests' THEN
                        has_table_privilege('lss_crm', 'public.linkedin_research_requests', 'SELECT') AND
                        has_table_privilege('lss_crm', 'public.linkedin_research_requests', 'INSERT') AND
                        has_table_privilege('lss_crm', 'public.linkedin_research_requests', 'UPDATE') AND
                        NOT has_table_privilege('lss_crm', 'public.linkedin_research_requests', 'DELETE')
                    ELSE
                        has_table_privilege('lss_crm', format('public.%I', tablename), 'SELECT') AND
                        has_table_privilege('lss_crm', format('public.%I', tablename), 'INSERT') AND
                        has_table_privilege('lss_crm', format('public.%I', tablename), 'UPDATE') AND
                        has_table_privilege('lss_crm', format('public.%I', tablename), 'DELETE')
                END
            )
        )
        AND NOT EXISTS (
            SELECT 1 FROM public_sequences
              WHERE NOT has_sequence_privilege('lss_crm', format('public.%I', relname), 'USAGE')
        )""").strip()
    return result == "t"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=TARGETS, required=True)
    parser.add_argument("--acknowledge", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    container, database, project_name = TARGETS[args.target]
    if socket.gethostname() != "infra-sistenovo-qa" or args.acknowledge != f"{project_name}:schema-parity":
        raise SystemExit("Refusing schema reconciliation outside acknowledged LSS QA")
    if project(container) != project_name:
        raise SystemExit("Unexpected target Compose project")
    with Path("/tmp/lss-qa-heavy.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit("Another LSS QA operation is active") from None
        dump = build_reference()
        statements = split_sql(dump)
        objects = existing_objects(container, database)
        accepted, counts = filter_statements(statements, objects)
        columns = missing_columns(container, "postgres", database)
        before_counts = table_counts(container, database)
        grants_ready = (args.target != "integrated" or consumer_grants_ready(container, database))
        changed = bool(accepted or columns) or not grants_ready
        required = {"linkedin_outcomes", "linkedin_knowledge_base", "linkedin_activity_log",
                    "linkedin_cooldowns", "linkedin_invite_templates", "linkedin_queries_kb",
                    "linkedin_query_generator_config", "linkedin_query_history",
                    "linkedin_rate_limits", "linkedin_segments", "contactos"}
        new_tables = {match[1] for statement in accepted
                      if (match := re.match(r"CREATE TABLE IF NOT EXISTS public\.([A-Za-z_][\w]*)", statement))}
        new_sequences = {match[1] for statement in accepted
                         if (match := re.match(r"CREATE SEQUENCE public\.([A-Za-z_][\w]*)", statement))}
        backup = None
        if changed:
            backup_dir = Path("/opt/lss-qa/backups")
            backup_dir.mkdir(mode=0o700, exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            backup = backup_dir / f"{args.target}-pre-parity-{stamp}-{os.getpid()}.dump"
            with backup.open("xb") as target:
                subprocess.run(["docker", "exec", container, "pg_dump", "-U", "postgres", "-d", database, "-Fc"],
                               check=True, stdout=target, timeout=180)
            os.chmod(backup, 0o600)
            payload = "BEGIN;\n" + ensure_extensions(container, database) + "\n"
            payload += "\n".join(lock_statements(before_counts) + ordered_statements(accepted, columns)) + "\n"
            if args.target == "integrated":
                payload += """GRANT USAGE ON SCHEMA public TO lss_crm;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO lss_crm;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO lss_crm;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO lss_crm;
ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
GRANT USAGE, SELECT ON SEQUENCES TO lss_crm;
""" + RESEARCH_PRIVILEGES
            payload += validation_sql(before_counts, new_tables, required,
                                      args.target == "integrated", new_sequences) + "\nCOMMIT;\n"
            psql(container, database, input_text=payload)
        after_tables = existing_objects(container, database)["tables"]
        missing = sorted(required - after_tables)
        if missing:
            raise RuntimeError("Required LSS tables remain missing: " + ",".join(missing))
        grants_verified = (args.target != "integrated" or consumer_grants_ready(container, database))
        if not grants_verified:
            raise RuntimeError("Consumer grant verification failed")
        evidence = {
            "schema_version": "lss-schema-parity-v1", "target": args.target,
            "database": database, "changed": changed,
            "consumer_grants_verified": grants_verified,
            "transactional_validation": "before_commit",
            "created_tables": counts["tables"], "created_sequences": counts["sequences"],
            "added_columns": len(columns),
            "created_constraints": counts["constraints"], "created_indexes": counts["indexes"],
            "created_triggers": counts["triggers"], "created_functions": counts["functions"],
            "created_views": counts["views"], "table_count": len(after_tables),
            "backup_sha256": digest(backup) if backup else None,
            "backup_bytes": backup.stat().st_size if backup else None,
            "historical_records_rewritten": False, "secrets_included": False,
        }
        args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
        print(json.dumps(evidence, sort_keys=True))


if __name__ == "__main__":
    main()
