"""Regression checks for the phase #188 proxy renderer."""
import hashlib
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch


CUTOVER = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/infra-auth/cutover-188.py"))
ROUTES = CUTOVER["ROUTES"]
SOURCE = CUTOVER["SOURCE"]
DESTINATION = "192.168.1.75:18090"


def vhost():
    return "server {\n" + "".join(
        f"  location = /auth/v1/{name} {{\n"
        f"    proxy_pass http://{SOURCE}/{name};\n"
        "  }\n"
        for name in ROUTES
    ) + "  location / { return 418; }\n}\n"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


class ProxyCandidateTest(unittest.TestCase):
    def test_exact_five_upstreams_change(self):
        original = vhost()
        rendered = CUTOVER["render"](original, digest(original), DESTINATION, False)
        self.assertEqual(rendered.replace(DESTINATION, SOURCE), original)

    def test_freeze_changes_only_five_proxy_directives(self):
        original = vhost()
        frozen = CUTOVER["render"](original, digest(original), DESTINATION, True)
        self.assertEqual(frozen.count("return 503;"), 5)
        self.assertIn("location / { return 418; }", frozen)
        self.assertNotIn(SOURCE, frozen)

    def test_refuses_stale_hash_and_misplaced_proxy(self):
        original = vhost()
        with self.assertRaises(ValueError):
            CUTOVER["render"](original, "wrong", DESTINATION, False)
        misplaced = original.replace(
            f"    proxy_pass http://{SOURCE}/token;\n  }}",
            f"  }}\n  proxy_pass http://{SOURCE}/token;",
        )
        with self.assertRaises(ValueError):
            CUTOVER["render"](misplaced, digest(misplaced), DESTINATION, False)


    @unittest.skipUnless(os.environ.get("CUTOVER_PG16_BIN"), "requires disposable PostgreSQL 16 binaries")
    def test_exact_native_transfer_and_reverse_reconciliation(self):
        binaries = Path(os.environ["CUTOVER_PG16_BIN"])
        function = CUTOVER["copy_frozen"]
        namespace = function.__globals__
        with tempfile.TemporaryDirectory(prefix="cutover188-test-") as work:
            root = Path(work)
            data = root / "data"

            def local(name, *args, **kwargs):
                return subprocess.run([str(binaries / name), *args], check=True,
                                      capture_output=True, timeout=30, **kwargs)

            local("initdb", "-D", str(data), "-U", "postgres", "--auth=trust", "--no-sync")
            local("pg_ctl", "-D", str(data), "-l", str(root / "server.log"), "-o", f"-h '' -k {work}", "-w", "start")
            try:
                def pg_cmd(database, utility, *parameters):
                    args = list(parameters)
                    args[args.index("-d") + 1] = database
                    return [str(binaries / utility), "-h", work, *args]

                def sql(database, statement):
                    return subprocess.check_output(pg_cmd(database, "psql", "-XAt", "-U", "postgres",
                                                          "-d", "postgres", "-v", "ON_ERROR_STOP=1",
                                                          "-c", statement)).decode().strip()

                def frozen(database):
                    if sql(database, "SELECT NOT rolcanlogin FROM pg_roles WHERE rolname='crm_auth'") != "t":
                        raise RuntimeError("writer admission open")

                sql("postgres", "CREATE ROLE crm_auth NOLOGIN")
                for name in ("source", "destination"):
                    sql("postgres", f"CREATE DATABASE {name}")
                    sql(name, """
                        CREATE SCHEMA auth AUTHORIZATION crm_auth;
                        SET ROLE crm_auth;
                        CREATE TYPE auth.status AS ENUM ('verified', 'revoked');
                        CREATE TABLE auth.identities(id uuid PRIMARY KEY, status auth.status);
                        CREATE SEQUENCE auth.audit_seq START 5;
                    """)
                sql("source", "INSERT INTO auth.identities VALUES ('00000000-0000-0000-0000-000000000001','verified')")
                with patch.dict(namespace, {"pg_cmd": pg_cmd, "require_frozen": frozen}):
                    sql("postgres", "ALTER ROLE crm_auth LOGIN")
                    with self.assertRaises(RuntimeError):
                        function("source", "destination", root, lambda: None)
                    sql("postgres", "ALTER ROLE crm_auth NOLOGIN")
                    function("source", "destination", root, lambda: None)
                    self.assertEqual(sql("destination", "SELECT status FROM auth.identities"), "verified")
                    sql("destination", "UPDATE auth.identities SET status='revoked'")
                    sql("destination", "SELECT nextval('auth.audit_seq')")
                    function("destination", "source", root, lambda: None)
                    self.assertEqual(sql("source", "SELECT status FROM auth.identities"), "revoked")
                    self.assertEqual(sql("source", "SELECT last_value,is_called FROM auth.audit_seq"), "5|t")
            finally:
                local("pg_ctl", "-D", str(data), "-w", "stop")


if __name__ == "__main__":
    unittest.main()
