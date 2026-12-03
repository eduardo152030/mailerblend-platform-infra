"""Run a synthetic GoTrue migration against two disposable Compose projects."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import tempfile
from threading import Event, Thread
import time
from urllib.parse import parse_qs, urlencode, urlsplit
from uuid import UUID

import asyncpg
from urllib.request import build_opener

import jwt
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.db import get_db
from app.routers.v1.gastos import router as expense_router
from recovery import CaptureRedirect, admin_token, send
from smoke import request


ISSUER = "http://auth:9999/auth/v1"
LAB = Path(__file__).resolve().parent
REJECTED = {400, 401, 403, 422}
RESULT = {"tests": {}, "metrics": {}, "cleanup": False}


def run(args, **kwargs):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, **kwargs).stdout


def check(name, condition):
    RESULT["tests"][name] = "pass" if condition else "fail"
    print(name, RESULT["tests"][name], flush=True)
    if not condition:
        raise AssertionError(name)


class Stack:
    def __init__(self, project):
        self.project = project
        self.command = ["docker", "compose", "-p", project, "-f",
                        str(LAB / "docker-compose.yml"), "-f",
                        str(LAB / "migration.compose.yml")]

    def compose(self, *args, **kwargs):
        return run([*self.command, *args], **kwargs)

    def start_db(self):
        self.compose("up", "-d", "--wait", "postgres", "mailpit")

    def start_auth(self):
        begin = time.monotonic()
        self.compose("up", "-d", "auth")
        for _ in range(60):
            try:
                if request(self.auth, "/health")[0] == 200:
                    return round(time.monotonic() - begin, 3)
            except OSError:
                pass
            time.sleep(1)
        raise RuntimeError("GoTrue readiness deadline")

    def container(self, name):
        return self.compose("ps", "-q", name).decode().strip()

    def address(self, name):
        result = json.loads(run(["docker", "inspect", self.container(name)]))[0]
        network, = result["NetworkSettings"]["Networks"].values()
        return network["IPAddress"]

    @property
    def auth(self):
        return f"http://{self.address('auth')}:9999"

    @property
    def mail(self):
        return f"http://{self.address('mailpit')}:8025"

    def pg(self, *args, **kwargs):
        return self.compose("exec", "-T", "postgres", *args, **kwargs)

    def sql(self, sql):
        return self.pg("psql", "-XAt", "-U", "postgres", "-v",
                       "ON_ERROR_STOP=1", "-c", sql).decode().strip()

    def catalog(self):
        return self.sql("""
          SELECT concat_ws('|',c.relkind,c.relname,pg_get_userbyid(c.relowner),
                           c.relrowsecurity,c.relacl)
          FROM pg_class c WHERE relnamespace='auth'::regnamespace
          UNION ALL SELECT concat_ws('|','type',typname) FROM pg_type
          WHERE typnamespace='auth'::regnamespace AND typtype='e'
          UNION ALL SELECT concat_ws('|','function',oid::regprocedure,pg_get_functiondef(oid))
          FROM pg_proc WHERE pronamespace='auth'::regnamespace
          UNION ALL SELECT concat_ws('|','constraint',conname,pg_get_constraintdef(oid))
          FROM pg_constraint WHERE connamespace='auth'::regnamespace
          UNION ALL SELECT concat_ws('|','index',indexdef) FROM pg_indexes WHERE schemaname='auth'
          UNION ALL SELECT concat_ws('|','role',rolname,rolsuper,rolcanlogin,rolbypassrls,rolinherit)
          FROM pg_roles WHERE rolname='crm_auth'
          UNION ALL SELECT concat_ws('|','extension',extname,extversion) FROM pg_extension
          UNION ALL SELECT concat_ws('|','role config',setconfig) FROM pg_db_role_setting
          WHERE setrole='crm_auth'::regrole
          UNION ALL SELECT concat_ws('|','migration',version) FROM auth.schema_migrations
          ORDER BY 1
        """)

    def state(self):
        tables = self.sql("""
          SELECT quote_ident(relname) FROM pg_class WHERE relnamespace='auth'::regnamespace
          AND relkind IN ('r','p') ORDER BY 1
        """).splitlines()
        rows = [self.sql(
            f"SELECT concat_ws('|',count(*),md5(string_agg(row::text, E'\\n' ORDER BY row::text))) "
            f"FROM (SELECT to_jsonb(t) AS row FROM auth.{table} t) entries"
        ) for table in tables]
        sequences = self.sql("""
          SELECT quote_ident(relname) FROM pg_class WHERE relnamespace='auth'::regnamespace
          AND relkind='S' ORDER BY 1
        """).splitlines()
        values = [self.sql(f"SELECT last_value,is_called FROM auth.{seq}") for seq in sequences]
        return dict(zip(tables, rows)), dict(zip(sequences, values))

    def business_fixture(self):
        self.compose("up", "-d", "--wait", "postgres")
        self.pg("psql", "-XAt", "-U", "postgres", "-v", "ON_ERROR_STOP=1",
                input=rb"""\getenv fixture_password POSTGRES_PASSWORD
CREATE ROLE crm_rehearsal_reader LOGIN PASSWORD :'fixture_password';
CREATE TABLE public.gastos (id uuid PRIMARY KEY, project_key text, concepto text);
GRANT SELECT ON public.gastos TO crm_rehearsal_reader;
""")

    def add_expense(self, subject):
        self.sql("INSERT INTO public.gastos VALUES "
                 f"('{UUID(subject)}', 'Mailerblend', 'synthetic owner mapping')")

    def stop_auth(self):
        self.compose("stop", "auth")

    def cleanup(self):
        self.compose("down", "--volumes", "--remove-orphans")
        ids = run(["docker", "ps", "-aq", "--filter",
                   f"label=com.docker.compose.project={self.project}"])
        networks = run(["docker", "network", "ls", "-q", "--filter",
                        f"label=com.docker.compose.project={self.project}"])
        volumes = run(["docker", "volume", "ls", "-q", "--filter",
                       f"label=com.docker.compose.project={self.project}"])
        return not any(x.strip() for x in (ids, networks, volumes))

    def footprint(self):
        return json.loads(self.sql("""
          SELECT json_build_object('database_bytes',pg_database_size(current_database()),
            'auth_bytes',(SELECT sum(pg_total_relation_size(oid)) FROM pg_class
                          WHERE relnamespace='auth'::regnamespace AND relkind='r'),
            'wal_bytes',(SELECT sum(size) FROM pg_ls_waldir()),
            'connections',(SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend'))
        """))


def transfer(source, destination, archive, label):
    start = time.monotonic()
    dump = source.pg("pg_dump", "-U", "postgres", "-Fc", "-n", "auth", "-d", "postgres")
    run(["openssl", "enc", "-aes-256-cbc", "-pbkdf2", "-salt",
         "-pass", "env:LAB_BACKUP_KEY", "-out", str(archive)], input=dump)
    digest = hashlib.sha256(archive.read_bytes()).digest()
    os.chmod(archive, 0o600)
    backup_time = time.monotonic() - start
    start = time.monotonic()
    check(label + "_ciphertext_integrity", hashlib.sha256(archive.read_bytes()).digest() == digest)
    plain = run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2",
                 "-pass", "env:LAB_BACKUP_KEY", "-in", str(archive)])
    destination.pg("pg_restore", "-U", "postgres", "--exit-on-error",
                   "--clean", "--if-exists", "--single-transaction", "-d", "postgres", input=plain)
    RESULT["metrics"][label] = {"backup_s": round(backup_time, 3),
                                "restore_s": round(time.monotonic() - start, 3),
                                "encrypted_bytes": archive.stat().st_size,
                                "restore_archive_bytes_in_memory": len(plain)}
    check(label + "_state", source.state() == destination.state())
    check(label + "_catalog", source.catalog() == destination.catalog())


def login(stack, email, password):
    return request(stack.auth, "/token?grant_type=password", {"email": email, "password": password})


def refresh(stack, token):
    return request(stack.auth, "/token?grant_type=refresh_token", {"refresh_token": token})


def create(stack, email, password, metadata, key):
    status, payload = request(stack.auth, "/admin/users", {
        "email": email, "password": password, "email_confirm": True, "app_metadata": metadata,
    }, admin_token(key.encode()))
    if status not in {200, 201}:
        raise RuntimeError(f"Synthetic admin provisioning HTTP {status}")
    return payload["id"]


def crm_matrix(session, subject, business):
    """Call the actual gastos router against a separate synthetic business DB."""
    if session["user"]["id"] != subject:
        return False
    app = FastAPI()
    app.include_router(expense_router)

    async def fixture_connection():
        connection = await asyncpg.connect(
            host=business.address("postgres"), database="postgres",
            user="crm_rehearsal_reader", password=os.environ["CRM_REHEARSAL_DB_PASSWORD"],
        )
        try:
            yield connection
        finally:
            await connection.close()

    app.dependency_overrides[get_db] = fixture_connection
    client = TestClient(app)
    token = session["access_token"]
    claims = jwt.decode(token, options={"verify_signature": False})
    if claims.get("sub") != subject:
        return False
    variants = [
        (token, "Mailerblend", 200), (token, "Nucleo_tecnologico", 403),
        (None, "Mailerblend", 401),
    ]
    key = os.environ["CRM_AUTH_JWT_SECRET"]
    for field, value in [("iss", "wrong"), ("aud", "wrong"), ("role", "service_role"), ("exp", 1)]:
        variants.append((jwt.encode({**claims, field: value}, key, algorithm="HS256"), "Mailerblend", 401))
    variants.append((jwt.encode(claims, secrets.token_hex(32), algorithm="HS256"), "Mailerblend", 401))
    outcomes = []
    for value, partition, expected in variants:
        headers = {"Authorization": f"Bearer {value}"} if value else {}
        response = client.get(f"/v1/gastos/{subject}", headers=headers,
                              params={"project_key": partition})
        outcomes.append(response.status_code == expected and
                        (expected != 200 or response.json().get("id") == subject and
                         response.json().get("project_key") == partition))
    denied_write = client.post("/v1/gastos", params={"project_key": "Mailerblend"},
                               headers={"Authorization": f"Bearer {token}"}, json={})
    return all(outcomes) and denied_write.status_code == 403


def recovery_link(stack, email, redirect):
    query = urlencode({"redirect_to": redirect})
    status, _ = request(stack.auth, "/recover?" + query, {"email": email})
    if status != 200:
        raise RuntimeError(f"Synthetic recovery HTTP {status}")
    for _ in range(15):
        _, inbox = request(stack.mail, "/api/v1/messages")
        for message in inbox["messages"]:
            if any(addr["Address"] == email for addr in message["To"]):
                _, body = request(stack.mail, "/api/v1/message/" + message["ID"])
                link = re.search(r'href="(http[^"]+)"', body["HTML"])
                if not link:
                    raise RuntimeError("Missing recovery link in local SMTP capture")
                verify = urlsplit(link[1].replace("&amp;", "&"))
                if verify.netloc != "auth:9999" or verify.path != "/auth/v1/verify":
                    raise RuntimeError("Unexpected origin in local SMTP capture")
                return stack.auth + "/verify?" + verify.query
        time.sleep(0.5)
    raise RuntimeError("Local SMTP capture deadline")


def verify_recovery(url):
    status, _, headers = send(url, opener=build_opener(CaptureRedirect()).open)
    location = urlsplit(headers.get("Location", ""))
    return status, location, parse_qs(location.fragment)


def recovery(stack, email, password):
    url = recovery_link(stack, email, "http://auth:9999/restablecer")
    status, location, tokens = verify_recovery(url)
    if status not in {302, 303} or location.netloc != "auth:9999" or location.path != "/restablecer":
        return False
    if tokens.get("type") != ["recovery"] or not tokens.get("access_token"):
        return False
    updated, _, _ = send(stack.auth + "/user", "PUT", {"password": password},
                          tokens["access_token"][0])
    _, _, reused = verify_recovery(url)
    return updated == 200 and not reused.get("access_token")


def check_recovery_boundaries(stack, password, metadata, key):
    expired_email, redirect_email = "expired@example.test", "redirect@example.test"
    for email in (expired_email, redirect_email):
        create(stack, email, password, metadata, key)
    expired = recovery_link(stack, expired_email, "http://auth:9999/restablecer")
    redirected = recovery_link(stack, redirect_email, "https://denied.example.test/callback")
    status, location, tokens = verify_recovery(redirected)
    check("unauthorized_recovery_redirect_rejected", status in {302, 303}
          and location.netloc == "auth:9999" and tokens.get("type") == ["recovery"])
    # The synthetic OTP TTL is 20 seconds; use the real GoTrue expiration path.
    time.sleep(21)
    status, location, tokens = verify_recovery(expired)
    check("expired_recovery_rejected", status in {302, 303}
          and location.netloc == "auth:9999" and
          (tokens.get("error_code") == ["otp_expired"] or tokens.get("error") == ["access_denied"])
          and not tokens.get("access_token"))


def sample_resources(stack):
    result = run(["docker", "stats", "--no-stream", "--format", "{{json .}}",
                  stack.container("auth"), stack.container("postgres")])
    stats = [json.loads(row) for row in result.splitlines()]
    return {name: {"cpu_pct": record["CPUPerc"], "memory": record["MemUsage"]}
            for name, record in zip(("auth", "postgres"), stats, strict=True)}


def bench(stack, email, password):
    def one(_):
        start = time.monotonic()
        status, session = login(stack, email, password)
        login_s = time.monotonic() - start
        start = time.monotonic()
        renewal = refresh(stack, session["refresh_token"])[0] if status == 200 else 0
        return status == renewal == 200, login_s, time.monotonic() - start

    stop = Event()
    measurements = []

    def observe():
        while not stop.is_set():
            measurements.append(sample_resources(stack))
            stop.wait(0.25)

    idle = sample_resources(stack)
    wal_before = stack.sql("SELECT pg_current_wal_insert_lsn()")
    sampler = Thread(target=observe)
    sampler.start()
    start = time.monotonic()
    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            samples = list(pool.map(one, range(16)))
        elapsed = time.monotonic() - start
    finally:
        stop.set()
        sampler.join()
    wal_generated = stack.sql(
        f"SELECT pg_wal_lsn_diff(pg_current_wal_insert_lsn(), '{wal_before}')"
    )
    return {"login_avg_ms": round(sum(x[1] for x in samples) * 1000 / len(samples), 1),
            "refresh_avg_ms": round(sum(x[2] for x in samples) * 1000 / len(samples), 1),
            "pairs_per_second": round(len(samples) / elapsed, 2),
            "errors": sum(not x[0] for x in samples),
            "wal_generated_bytes": int(wal_generated),
            "idle": idle, "concurrent_samples": measurements}


def verify_network(stack, services):
    network = json.loads(run(["docker", "network", "inspect", stack.project + "_default"]))[0]
    check(stack.project + "_internal", network["Internal"] and all(
        set(container["NetworkSettings"]["Networks"]) == {stack.project + "_default"}
        and not container["HostConfig"]["PortBindings"]
        for container in (json.loads(run(["docker", "inspect", stack.container(name)]))[0]
                          for name in services)))


def exercise(source, destination, business, archive, key):
    source.start_db()
    destination.start_db()
    business.business_fixture()
    RESULT["metrics"]["source_ready_s"] = source.start_auth()
    check("postgres_16_11", all(s.sql("SHOW server_version").startswith("16.11")
                               for s in (source, destination, business)))
    verify_network(source, ("auth", "postgres", "mailpit"))
    verify_network(destination, ("postgres", "mailpit"))
    verify_network(business, ("postgres",))
    src_ip = source.address("postgres")
    shape = source.sql("""
      SELECT concat_ws('|',
        count(*) FILTER (WHERE relkind='r'),count(*) FILTER (WHERE relkind='i'),
        count(*) FILTER (WHERE relkind='S'))
      FROM pg_class WHERE relnamespace='auth'::regnamespace
    """)
    RESULT["metrics"]["catalog_shape"] = shape
    check("catalog_matches_audited_shape", shape == "27|108|1")
    email, password = "operator@example.test", secrets.token_urlsafe(24)
    metadata = {"expense_roles": ["viewer:Mailerblend"]}
    subject = create(source, email, password, metadata, key)
    business.add_expense(subject)
    blocked_email = "blocked@example.test"
    blocked_subject = create(source, blocked_email, password, metadata, key)
    status, _, _ = send(source.auth + "/admin/users/" + blocked_subject, "PUT",
                        {"ban_duration": "1h"}, admin_token(key.encode()))
    check("restricted_account_rejected_at_source", status == 200
          and login(source, blocked_email, password)[0] in REJECTED)
    dead = login(source, email, password)[1]
    check("revoke_source_session", request(source.auth, "/logout", {}, dead["access_token"])[0] == 204)
    status, session = login(source, email, password)
    check("source_login_and_crm_contract", status == 200 and session["expires_in"] == 120
          and crm_matrix(session, subject, business))
    check("wrong_password_rejected", login(source, email, "invalid-password")[0] in REJECTED)
    check("signup_disabled", request(source.auth, "/signup",
                                     {"email": "new@example.test", "password": password})[0] in REJECTED)
    invalid_verify, _, _ = send(source.auth + "/verify", "POST",
                               {"type": "recovery", "token": "invalid", "email": email})
    check("invalid_recovery_rejected", invalid_verify in REJECTED)
    source.stop_auth()
    transfer(source, destination, archive, "initial")
    start = time.monotonic()
    RESULT["metrics"]["destination_ready_s"] = destination.start_auth()
    verify_network(destination, ("auth", "postgres", "mailpit"))
    postgres_image = json.loads(run(["docker", "inspect", destination.container("postgres")]))[0]["Config"]["Image"]
    probe = ["docker", "run", "--rm", "--network", "container:" + destination.container("auth"),
             "--entrypoint", "pg_isready", postgres_image, "-t", "2", "-p", "5432", "-h"]
    for target, expected, label in [
        (destination.address("postgres"), 0, "destination_auth_can_contact_dedicated_db"),
        (src_ip, 2, "destination_auth_cannot_contact_source_db"),
        (business.address("postgres"), 2, "destination_auth_cannot_contact_crm_db"),
    ]:
        result = subprocess.run([*probe, target], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        check(label, result.returncode == expected)
    check("precutover_token_on_destination", request(destination.auth, "/user", token=session["access_token"])[0] == 200)
    RESULT["metrics"]["cutover_s"] = round(time.monotonic() - start, 3)

    start = time.monotonic()
    destination.stop_auth()
    source.start_auth()
    check("rollback_no_writes", request(source.auth, "/user", token=session["access_token"])[0] == 200)
    RESULT["metrics"]["rollback_no_writes_s"] = round(time.monotonic() - start, 3)
    source.compose("stop")
    destination.start_auth()
    status, rotated = refresh(destination, session["refresh_token"])
    check("independent_refresh_rotation", status == 200 and rotated["refresh_token"] != session["refresh_token"])
    check("revocation_survives_restore", refresh(destination, dead["refresh_token"])[0] in REJECTED)
    check("restricted_account_still_rejected", login(destination, blocked_email, password)[0] in REJECTED)
    status, fresh = login(destination, email, password)
    check("destination_login_uuid_jwt_crm", status == 200 and fresh["user"]["id"] == subject
          and crm_matrix(fresh, subject, business))
    destination.stop_auth()
    destination.start_auth()
    check("destination_restart_persistence", login(destination, email, password)[1]["user"]["id"] == subject)
    check("logout_stateless_contract", request(destination.auth, "/logout", {}, fresh["access_token"])[0] == 204
          and crm_matrix(fresh, subject, business) and refresh(destination, fresh["refresh_token"])[0] in REJECTED)
    updated_password = secrets.token_urlsafe(24)
    check("local_smtp_recovery_one_time", recovery(destination, email, updated_password))
    check("new_password_and_old_rejected", login(destination, email, updated_password)[0] == 200
          and login(destination, email, password)[0] in REJECTED)
    new_email = "new-operator@example.test"
    new_subject = create(destination, new_email, password, metadata, key)
    business.add_expense(new_subject)
    status, _, _ = send(destination.auth + "/admin/users/" + new_subject, "PUT",
                        {"user_metadata": {"rehearsal": "retained"}}, admin_token(key.encode()))
    check("acknowledged_metadata_mutation", status == 200)
    RESULT["metrics"]["workload"] = bench(destination, email, updated_password)
    check("bounded_workload", RESULT["metrics"]["workload"]["errors"] == 0
          and bool(RESULT["metrics"]["workload"]["concurrent_samples"]))
    RESULT["metrics"]["destination_db"] = destination.footprint()
    status, last = login(destination, new_email, password)
    check("new_user_has_session_before_rollback", status == 200)
    start = time.monotonic()
    destination.stop_auth()
    source.start_db()
    transfer(destination, source, archive.with_name("return.enc"), "return")
    source.start_auth()
    status, new_session = login(source, new_email, password)
    check("rollback_new_uuid_metadata_and_crm", status == 200 and new_session["user"]["id"] == new_subject
          and new_session["user"]["user_metadata"]["rehearsal"] == "retained"
          and crm_matrix(new_session, new_subject, business))
    status, restored = login(source, email, updated_password)
    check("rollback_preserves_password_uuid_and_revocation", status == 200
          and restored["user"]["id"] == subject and login(source, email, password)[0] in REJECTED
          and refresh(source, fresh["refresh_token"])[0] in REJECTED)
    check("rollback_continues_acknowledged_refresh", refresh(source, last["refresh_token"])[0] == 200)
    RESULT["metrics"]["rollback_with_writes_s"] = round(time.monotonic() - start, 3)
    RESULT["metrics"]["acknowledged_state_loss"] = 0
    check_recovery_boundaries(source, password, metadata, key)


def main():
    key = secrets.token_hex(32)
    os.environ.update(CRM_REHEARSAL_DB_PASSWORD=secrets.token_hex(24),
                      CRM_REHEARSAL_JWT_SECRET=key, CRM_AUTH_JWT_SECRET=key,
                      CRM_AUTH_ISSUER=ISSUER, CRM_AUTH_ENABLED="1", LAB_BACKUP_KEY=secrets.token_hex(32))
    prefix = os.environ.get("REHEARSAL_PROJECT_PREFIX", "auth186" + secrets.token_hex(4))
    source, destination, business = (Stack(prefix + suffix) for suffix in ("src", "dst", "crm"))
    out = Path(sys.argv[1])
    failure = None
    with tempfile.TemporaryDirectory() as work:
        try:
            exercise(source, destination, business, Path(work) / "backup.enc", key)
        except Exception as error:
            failure = type(error).__name__
            RESULT["last_check"] = next(reversed(RESULT["tests"]), None)
            if isinstance(error, subprocess.CalledProcessError):
                failure += f" exit={error.returncode} executable={Path(error.cmd[0]).name}"
        finally:
            clean = []
            for stack in (destination, source, business):
                try:
                    clean.append(stack.cleanup())
                except subprocess.CalledProcessError:
                    clean.append(False)
            RESULT["cleanup"] = all(clean)
    RESULT["failure"] = failure
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(RESULT, indent=2) + "\n")
    raise SystemExit(1 if failure or not RESULT["cleanup"] else 0)


if __name__ == "__main__":
    main()
