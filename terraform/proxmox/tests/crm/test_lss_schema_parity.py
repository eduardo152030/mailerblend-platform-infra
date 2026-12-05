import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "services/infra-sistenovo-qa/lss/reconcile_lss_parity.py"


def load():
    spec = importlib.util.spec_from_file_location("lss_schema_parity", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class SchemaParityTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load()

    def test_split_sql_preserves_function_bodies(self):
        sql = """CREATE TABLE lss_reference.example(id uuid);
CREATE FUNCTION lss_reference.fn() RETURNS void AS $$
BEGIN
  PERFORM 1;
END;
$$ LANGUAGE plpgsql;
CREATE INDEX idx_example ON lss_reference.example(id);
"""
        statements = self.module.split_sql(sql)
        self.assertEqual(len(statements), 3)
        self.assertIn("PERFORM 1;", statements[1])

    def test_filter_is_additive_and_idempotent(self):
        statements = self.module.split_sql("""CREATE SEQUENCE lss_reference.example_seq;
ALTER SEQUENCE lss_reference.example_seq OWNED BY lss_reference.example.id;
CREATE TABLE lss_reference.example(id uuid);
ALTER TABLE ONLY lss_reference.example
    ADD CONSTRAINT example_pkey PRIMARY KEY(id);
CREATE UNIQUE INDEX example_id_idx ON lss_reference.example(id);
CREATE TRIGGER example_trigger BEFORE UPDATE ON lss_reference.example FOR EACH ROW EXECUTE FUNCTION lss_reference.fn();
CREATE FUNCTION lss_reference.fn() RETURNS void AS $$ BEGIN PERFORM 1; END; $$ LANGUAGE plpgsql;
CREATE VIEW lss_reference.example_view AS SELECT 1;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
""")
        empty = {key: set() for key in ("tables", "sequences", "columns", "constraints", "indexes", "triggers", "routines", "views", "extensions")}
        accepted, counts = self.module.filter_statements(statements, empty)
        self.assertEqual(len(accepted), 9)
        self.assertEqual(counts, {"tables": 1, "sequences": 1, "constraints": 1, "indexes": 1, "triggers": 1, "functions": 1, "views": 1})
        populated = {
            "tables": {"example"}, "sequences": {"example_seq"}, "columns": set(), "constraints": {("example", "example_pkey")},
            "indexes": {"example_id_idx"}, "triggers": {("example", "example_trigger")},
            "routines": {"fn"}, "views": {"example_view"}, "extensions": {"uuid-ossp"},
        }
        accepted, counts = self.module.filter_statements(statements, populated)
        self.assertEqual(accepted, [])
        self.assertEqual(set(counts.values()), {0})

    def test_unsupported_create_fails_closed(self):
        with self.assertRaises(ValueError):
            self.module.filter_statements(["CREATE ROLE unsafe"], {key: set() for key in (
                "tables", "sequences", "columns", "constraints", "indexes", "triggers", "routines", "views", "extensions")})

    def test_counts_preserve_existing_and_reject_unexpected_new_rows(self):
        self.module.validate_counts({"linkedin_leads": 2}, {"linkedin_leads": 2, "linkedin_outcomes": 0})
        with self.assertRaises(RuntimeError):
            self.module.validate_counts({"linkedin_leads": 2}, {"linkedin_leads": 1})
        with self.assertRaises(RuntimeError):
            self.module.validate_counts({"linkedin_leads": 2}, {"linkedin_leads": 2, "linkedin_outcomes": 1})

    def test_runner_matches_restricted_fixture_contract(self):
        runner = (ROOT / "services/infra-sistenovo-qa/lss/run_wave1_pg_tests.py").read_text()
        fixture = (ROOT / "services/infra-composable-crm/api/tests/test_linkedin_wave1.py").read_text()
        self.assertIn("postgresql://lss_test:", runner)
        self.assertIn("@127.0.0.1:5432/postgres", runner)
        self.assertIn("container:{CONTAINER}", runner)
        self.assertIn("lss-migration-rehearsal:postgres:lss_test", fixture)
        self.assertIn("{PROJECT}:postgres:lss_test", runner)
        self.assertNotIn("postgresql://postgres:", runner)
        self.assertNotIn("NetworkSettings.Networks", runner)

    def test_noop_checks_consumer_grants_and_postcommit_writes_do_not_fail_atomicity(self):
        text = (ROOT / "services/infra-sistenovo-qa/lss/reconcile_lss_parity.py").read_text()
        self.assertIn("grants_ready = (args.target != \"integrated\" or consumer_grants_ready", text)
        self.assertIn("changed = bool(accepted or columns) or not grants_ready", text)
        self.assertIn("grants_verified = (args.target != \"integrated\" or consumer_grants_ready", text)
        self.assertNotIn("\n        validate_counts(before_counts, after_counts)\n", text)
        self.assertIn("lock_statements(before_counts)", text)
        self.assertIn("payload += validation_sql", text)
        self.assertIn("format('public.%I', tablename)", text)
        self.assertIn("format('public.%I', relname)", text)
        self.assertNotIn("has_table_privilege('lss_crm', tablename", text)
        self.assertIn("public_tables AS MATERIALIZED", text)
        self.assertIn("public_sequences AS MATERIALIZED", text)

    def test_atomic_apply_locks_and_restores_before_mutation(self):
        text = (ROOT / "services/infra-sistenovo-qa/lss/apply_atomic_import_qa.py").read_text()
        self.assertIn("if compose_project(container) != expected_project", text)
        self.assertIn("fcntl.flock", text)
        self.assertIn("changed = not all(existing) or not consumer_grants_ready", text)
        self.assertIn("restore_target_identity()", text)
        self.assertIn('"lss_auth"', text)
        self.assertIn("has_column =", text)
        self.assertIn("collisions =", text)
        self.assertNotIn("privileges_ready()", text)
        self.assertLess(text.index("verify_isolated_restore(backup)"), text.index("sql(GRANTS)"))
        self.assertIn('"isolated_restore_verified": bool(backup)', text)

    def test_research_apply_requires_acknowledged_target_and_scoped_grants(self):
        path = ROOT / "services/infra-sistenovo-qa/lss/apply_research_qa.py"
        text = path.read_text()
        self.assertIn("research-evidence-31", text)
        self.assertIn("verify_isolated_restore", text)
        self.assertIn("effective_grants", text)
        self.assertNotIn("GRANT ALL", text)
        migration = (ROOT / "services/infra-composable-crm/database-schemas/31_linkedin_research_evidence.sql").read_text()
        self.assertNotIn("ON ALL TABLES", migration)
        self.assertIn("REVOKE UPDATE, DELETE ON linkedin_research_evidence", migration)

    def test_restore_role_guard_requires_all_three_roles(self):
        path = ROOT / "services/infra-sistenovo-qa/lss/apply_atomic_import_qa.py"
        sys.path.insert(0, str(path.parent))
        spec = importlib.util.spec_from_file_location("lss_atomic_apply_test", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for role_names, expected in ((("lss_auth", "lss_crm", "lss_test"), True),
                                     (("lss_crm", "lss_test"), False),
                                     (("lss_auth", "lss_test"), False),
                                     (("lss_auth", "lss_crm"), False)):
            def fake_docker(*args, **kwargs):
                if args[0] == "inspect":
                    return SimpleNamespace(stdout="lss-migration-rehearsal\n")
                return SimpleNamespace(stdout="\n".join(role_names) + "\n")
            with patch.object(module, "docker", fake_docker):
                if expected:
                    module.restore_target_identity()
                else:
                    with self.assertRaises(SystemExit):
                        module.restore_target_identity()

    def test_wave1_apply_locks_and_backs_up_before_compatibility(self):
        text = (ROOT / "services/infra-sistenovo-qa/lss/apply_wave1_qa.py").read_text()
        self.assertLess(text.index("fcntl.flock"), text.index("if project_identity() != PROJECT"))
        self.assertLess(text.index("backup = backup_dir"), text.index('sql("BEGIN;\\n" + COMPATIBILITY + GRANTS'))
        self.assertIn("changed = not complete or not privileges_ready() or not columns_ready()", text)

    def test_external_sql_fixture_requires_restricted_identity(self):
        text = (ROOT / "services/infra-composable-crm/api/tests/test_linkedin_wave1.py").read_text()
        self.assertIn("lss-migration-rehearsal:postgres:lss_test", text)
        self.assertIn("rolsuper", text)
        self.assertIn("lss.cluster_identity", text)
        self.assertLess(text.index("expected = (\"lss_test\""), text.index("DROP SCHEMA public CASCADE"))

    def test_sequence_ownership_is_ordered_after_new_columns(self):
        accepted = ["CREATE SEQUENCE public.seq", "ALTER SEQUENCE public.seq OWNED BY public.table.value",
                    "CREATE TABLE IF NOT EXISTS public.table(id uuid)", "CREATE INDEX idx ON public.table(id)"]
        columns = ["ALTER TABLE public.table ADD COLUMN value bigint"]
        ordered = self.module.ordered_statements(accepted, columns)
        self.assertEqual(ordered, [accepted[0], accepted[2], columns[0], accepted[1], accepted[3]])
        payload = (ROOT / "services/infra-sistenovo-qa/lss/reconcile_lss_parity.py").read_text()
        self.assertLess(payload.index("payload += validation_sql"), payload.index('COMMIT;\\n"', payload.index("payload += validation_sql")))

    def test_migration_hashes_match_versioned_files(self):
        import hashlib
        root = ROOT / "services/infra-composable-crm/database-schemas"
        for name, expected in self.module.MIGRATIONS.items():
            source = root / ("28_linkedin_wave1_integrity.sql" if name == "28.sql" else
                             "29_knowledge_query_idempotency.sql" if name == "29.sql" else name)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), expected, name)


if __name__ == "__main__":
    main()
