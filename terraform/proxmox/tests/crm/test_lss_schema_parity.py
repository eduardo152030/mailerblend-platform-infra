import importlib.util
from pathlib import Path
from unittest import TestCase, main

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
        statements = self.module.split_sql("""CREATE TABLE lss_reference.example(id uuid);
ALTER TABLE ONLY lss_reference.example ADD CONSTRAINT example_pkey PRIMARY KEY(id);
CREATE UNIQUE INDEX example_id_idx ON lss_reference.example(id);
CREATE TRIGGER example_trigger BEFORE UPDATE ON lss_reference.example FOR EACH ROW EXECUTE FUNCTION lss_reference.fn();
CREATE FUNCTION lss_reference.fn() RETURNS void AS $$ BEGIN PERFORM 1; END; $$ LANGUAGE plpgsql;
CREATE VIEW lss_reference.example_view AS SELECT 1;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
""")
        empty = {key: set() for key in ("tables", "columns", "constraints", "indexes", "triggers", "routines", "views", "extensions")}
        accepted, counts = self.module.filter_statements(statements, empty)
        self.assertEqual(len(accepted), 7)
        self.assertEqual(counts, {"tables": 1, "constraints": 1, "indexes": 1, "triggers": 1, "functions": 1, "views": 1})
        populated = {
            "tables": {"example"}, "columns": set(), "constraints": {("example", "example_pkey")},
            "indexes": {"example_id_idx"}, "triggers": {("example", "example_trigger")},
            "routines": {"fn"}, "views": {"example_view"}, "extensions": {"uuid-ossp"},
        }
        accepted, counts = self.module.filter_statements(statements, populated)
        self.assertEqual(accepted, [])
        self.assertEqual(set(counts.values()), {0})

    def test_unsupported_create_fails_closed(self):
        with self.assertRaises(ValueError):
            self.module.filter_statements(["CREATE ROLE unsafe"], {key: set() for key in (
                "tables", "columns", "constraints", "indexes", "triggers", "routines", "views", "extensions")})

    def test_migration_hashes_match_versioned_files(self):
        import hashlib
        root = ROOT / "services/infra-composable-crm/database-schemas"
        for name, expected in self.module.MIGRATIONS.items():
            source = root / ("28_linkedin_wave1_integrity.sql" if name == "28.sql" else
                             "29_knowledge_query_idempotency.sql" if name == "29.sql" else name)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), expected, name)


if __name__ == "__main__":
    main()
