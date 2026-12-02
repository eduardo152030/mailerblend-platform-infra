"""Destructive test only inside a freshly created, socket-only PostgreSQL 16 lab."""
import argparse
import asyncio
import base64
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import UUID

import asyncpg

CRM = Path(__file__).resolve().parents[2]
QA = CRM.parent / "infra-sistenovo-qa" / "runtime"
ORIGIN = "https://qa-local.example.test:8443"
USER = "qa_pitr"
DB = "sistenovo_qa"
KEY = base64.urlsafe_b64encode(bytes(range(32))).decode()
SAFE_ENV = {k: v for k, v in os.environ.items() if not k.startswith(("PG", "AWS", "CRM", "SMTP"))}
HTTP = build_opener(ProxyHandler({}))


def run(command, *, timeout=45, **kwargs):
    return subprocess.run(command, env=SAFE_ENV, capture_output=True, text=True, timeout=timeout, **kwargs)


def require(command):
    result = run(command)
    if result.returncode:
        # Keep test output restricted to the operation, never PG row errors.
        raise RuntimeError(f"{Path(command[0]).name} failed ({result.returncode})")
    return result.stdout.strip()


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def wait_until(predicate, seconds=12):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(0.1)
    raise RuntimeError("Local readiness deadline exceeded")


class Cluster:
    def __init__(self, lab, name, port):
        self.socket = lab / (name + "-socket")
        self.socket.mkdir(mode=0o700)
        self.data = lab / name
        self.log = lab / (name + ".log")
        self.port = port

    def params(self):
        return ["-h", str(self.socket), "-p", str(self.port), "-U", USER]

    def psql(self, statement, database=DB, check=True):
        command = [PG / "psql", *self.params(), "-d", database, "-XAt", "-v", "ON_ERROR_STOP=1", "-c", statement]
        return require(command) if check else run(command, timeout=3)

    def start(self):
        return run([PG / "pg_ctl", "-D", self.data, "-l", self.log,
                    "-o", f"-h '' -k {self.socket} -p {self.port}",
                    "-w", "-t", "8", "start"], timeout=12)

    def stop(self):
        if self.data.exists():
            run([PG / "pg_ctl", "-D", self.data, "-m", "immediate", "-w", "-t", "8", "stop"], timeout=12)

    async def connect(self):
        return await asyncpg.connect(host=str(self.socket), port=self.port, user=USER, database=DB)


@contextmanager
def process(command, env, port):
    with subprocess.Popen(command, cwd=CRM / "api", env=SAFE_ENV | env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        def ready():
            if proc.poll() is not None:
                raise RuntimeError("Local process exited before readiness")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.25):
                    return True
            except OSError:
                return False
        try:
            wait_until(ready)
            yield
        finally:
            proc.terminate()
            proc.wait(timeout=10)


@contextmanager
def ingress(lab, cluster, api_settings=None, origin=ORIGIN, authority_secret=None):
    assert cluster.psql("SHOW listen_addresses") == ""
    api_port, gate_port = free_port(), free_port()
    secret = authority_secret or secrets.token_urlsafe(32)
    common = {"CRM_ATTRIBUTION_AUTHORITY_SECRET": secret, "CRM_INGEST_SECRET": secrets.token_urlsafe(32)}
    api = common | {
        "PYTHONPATH": str(CRM / "api"), "CRM_ATTRIBUTION_PROFILE": "qa",
        "CRM_ATTRIBUTION_SCOPE": "sistenovo-qa", "QA_WEB_ORIGIN": origin,
        "CRM_ATTRIBUTION_V1_ENABLED": "1", "CRM_ATTRIBUTION_IDENTITY_KEY": KEY,
        "CRM_FORM_NOTIFICATIONS_ENABLED": "1", "CRM_FORM_NOTIFICATION_RECIPIENTS": "notify@example.test",
        "CRM_DB_DSN": f"postgresql://{USER}@/{DB}?host={cluster.socket}&port={cluster.port}",
    }
    gate = common | {"API_ENV": "qa", "CRM_API_BASE": "http://api:8080", "SISTENOVO_QA_WEB_ORIGIN": origin,
                     "CRM_ATTRIBUTION_V1_ENABLED": "true", "QA_GATEWAY_LOOPBACK": "1"}
    source = (QA / "gateway.mjs").read_text()
    assert 'server.listen(8080,' in source
    (lab / "gateway.mjs").write_text(source.replace("server.listen(8080,", f"server.listen({gate_port},"))
    (lab / "transport.mjs").write_text(f"""
const fetchLocal = globalThis.fetch;
globalThis.fetch = (input, options) => {{
  const url = new URL(input);
  if (url.origin !== 'http://api:8080' || !url.pathname.startsWith('/v1/intake/')) throw new Error('Egress blocked');
  return fetchLocal(new URL(url.pathname,'http://127.0.0.1:{api_port}'), options);
}};
await import('./gateway.mjs');
""")
    with process([os.sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                  "--port", str(api_port), "--no-access-log"], api | (api_settings or {}), api_port):
        with process(["node", str(lab / "transport.mjs")], gate, gate_port):
            yield gate_port, api_port


def post(port, path, body, ref=None, discard=False):
    headers = {"Content-Type": "application/json", "Origin": ORIGIN}
    if ref:
        headers |= {"Idempotency-Key": ref["submission_id"], "X-Attribution-Capability": ref["capability"]}
    req = Request(f"http://127.0.0.1:{port}/api/leads/{path}", json.dumps(body).encode(), headers)
    with HTTP.open(req, timeout=8) as response:
        assert response.status == 200
        return None if discard else json.load(response)


async def create(cluster, gate, label, paid=False, discard=False, old_touch=False):
    ref = post(gate, "reconciliation/bootstrap", {})
    key = UUID(ref["submission_id"])
    body = {"Nombre": "Persona sintética", "Email": f"{label}@example.test", "Teléfono": "+34612000000",
            "Servicio": "Cloud y DevOps", "numero_empleados": "2-5", "GDPR Consent": True,
            "urgencia": "Durante este mes", "Mensaje": "Consulta sintética para el ensayo aislado de restauración."}
    if paid:
        from app.attribution.authority import record_evidence
        conn = await cluster.connect()
        try:
            now = datetime.now(timezone.utc)
            for purpose in ("ads_attribution", "ads_user_data"):
                assert await record_evidence(conn, key, "sistenovo-qa", "google", purpose, "VERIFIED",
                    "sistenovo-consent-v1", "TEST_REFERENCE", "synthetic", now, now + timedelta(hours=2))
        finally:
            await conn.close()
        captured = (now - (timedelta(days=90, minutes=-5) if old_touch else timedelta(seconds=1))).isoformat()
        touch = {"captured_at": captured, "acquisition": "paid", "provider": "google", "gclid": "TEST_PITR"}
        body["attribution"] = {"schema_version": 1, "first_touch": touch, "last_touch": touch, "last_paid_touch": touch,
            "first_visit_at": captured, "paid_ambiguity_at": None, "consent": {
                "ad_storage": "granted", "analytics_storage": "granted", "ad_user_data": "granted",
                "ad_personalization": "unknown", "microsoft_ad_storage": "unknown", "updated_at": (now - timedelta(seconds=1)).isoformat(),
                "policy_version": "sistenovo-consent-v1",
                "provider_permissions": {"google": "granted", "microsoft": "unknown", "meta": "unknown",
                                         "linkedin": "unknown", "tiktok": "unknown"}}}
    post(gate, "submit", body, ref, discard)
    return ref, body


def commercial(cluster, ref):
    key = UUID(ref["submission_id"])
    raw = cluster.psql(f"""
      SELECT jsonb_build_array(c.id,f.id,o.id,to_jsonb(q),to_jsonb(r),to_jsonb(d),to_jsonb(t),
         a.formulario_id,i.formulario_id)
      FROM webform_intake_receipts r JOIN formulario_web f ON f.id=(r.response->>'formulario_id')::uuid
      JOIN contactos c ON c.id=f.contacto_id JOIN oportunidades o ON o.formulario_id=f.id
      JOIN webform_qualification q ON q.formulario_id=f.id
      JOIN crm_notifications.form_delivery d ON d.formulario_id=f.id
      JOIN webform_attribution_attempts t ON t.submission_id=r.submission_id
      LEFT JOIN webform_attribution a ON a.submission_id=r.submission_id
      LEFT JOIN webform_original_identity i ON i.formulario_id=f.id WHERE r.submission_id='{key}'""")
    return json.loads(raw) if raw else None


def restore(cluster, archive, label, timeline="1"):
    shutil.copytree(BACKUP, cluster.data)
    with (cluster.data / "postgresql.auto.conf").open("a") as out:
        out.write(f"""
archive_mode = off
restore_command = 'cp {archive}/%f %p'
recovery_target_name = '{label}'
recovery_target_timeline = '{timeline}'
recovery_target_action = 'promote'
""")
    (cluster.data / "recovery.signal").touch()
    return cluster.start()


def promote_ready(cluster):
    def ready():
        result = cluster.psql("SELECT NOT pg_is_in_recovery()", check=False)
        return result.returncode == 0 and result.stdout.strip() == "t"
    wait_until(ready)


def initialize(source, archive=None):
    require([PG / "initdb", "-D", source.data, "-U", USER, "--auth-local=trust",
             "--auth-host=reject", "--no-locale", "-E", "UTF8"])
    if archive:
        with (source.data / "postgresql.conf").open("a") as out:
            out.write(f"""
listen_addresses = ''
wal_level = replica
archive_mode = on
archive_command = 'test -f {archive}/%f || (cp %p {archive}/%f.incoming && mv {archive}/%f.incoming {archive}/%f)'
""")
    assert source.start().returncode == 0
    assert source.psql("SHOW archive_mode", "postgres") == ("on" if archive else "off")
    source.psql(f"CREATE DATABASE {DB}", "postgres")
    for glob in ("00_*", "01_patch*", "05_add_urgencia*", *[f"{i}_*" for i in range(14, 23)]):
        migration, = (CRM / "database-schemas").glob(glob + ".sql")
        require([PG / "psql", *source.params(), "-d", DB, "-v", "ON_ERROR_STOP=1", "-f", migration])
    require([PG / "psql", *source.params(), "-d", DB, "-v", "ON_ERROR_STOP=1", "-f",
             QA / "25-qa-webform-cloud-label.sql"])


async def exercise(lab):
    global BACKUP
    from app.attribution.authority import suppress, record_evidence
    from app.attribution.recovery import RestoreCheckpoint, RestoreNotReady, reconcile_restore
    archive = lab / "wal"
    archive.mkdir(mode=0o700)
    BACKUP = lab / "backup"
    source = Cluster(lab, "source", 54831)
    restored = Cluster(lab, "positive", 54832)
    clusters = [source, restored]
    try:
        initialize(source, archive)
        with ingress(lab, source) as (gate, _):
            before, _ = await create(source, gate, "restore-before", paid=True, old_touch=True)
            assert commercial(source, before)
            backup_at = datetime.now(timezone.utc)
            start = time.monotonic()
            require([PG / "pg_basebackup", *source.params(), "-D", BACKUP, "-X", "stream", "--checkpoint=fast"])
            backup_seconds = time.monotonic() - start
            require([PG / "pg_verifybackup", BACKUP])
            source.psql("SELECT pg_create_restore_point('qa_before_commercial')")
            after, payload = await create(source, gate, "restore-after", discard=True)
            private, _ = await create(source, gate, "restore-private", paid=True)
            source.psql(f"""UPDATE crm_notifications.form_delivery d SET state='sent', sent_at=now()
              FROM webform_intake_receipts r WHERE r.submission_id='{UUID(after['submission_id'])}'
              AND d.formulario_id=(r.response->>'formulario_id')::uuid""")
            refs = (before, after, private)
            expected = [commercial(source, ref) for ref in refs]
            assert all(expected) and expected[2][-2:] == [expected[2][1], expected[2][1]]
            lsn = source.psql("SELECT pg_create_restore_point('qa_required_commercial')")
            segment = source.psql(f"SELECT pg_walfile_name('{lsn}'::pg_lsn)")
            source.psql("SELECT pg_switch_wal()")
            wait_until(lambda: (archive / segment).is_file())
            assert (archive / segment).stat().st_size == 16 * 1024 * 1024
        key = UUID(private["submission_id"])
        conn = await source.connect()
        try:
            await suppress(conn, key, datetime.now(timezone.utc))
            stamp = await conn.fetchval("SELECT suppressed_at FROM webform_ads_suppression WHERE submission_id=$1", key)
        finally:
            await conn.close()
        start = time.monotonic()
        result = restore(restored, archive, "qa_required_commercial")
        assert result.returncode == 0
        promote_ready(restored)
        restore_seconds = time.monotonic() - start
        assert restored.psql(f"SELECT pg_last_wal_replay_lsn()>='{lsn}'::pg_lsn") == "t"
        assert restored.psql("SELECT timeline_id FROM pg_control_checkpoint()") == "2"
        assert [commercial(restored, ref) for ref in refs] == expected
        assert restored.psql(f"SELECT count(*) FROM webform_ads_suppression WHERE submission_id='{key}'") == "0"
        try:
            post(gate, "reconciliation/receipt", after)
        except URLError as error:
            assert isinstance(error.reason, ConnectionRefusedError)
        else:
            raise AssertionError("Ingress exposed before privacy reconciliation")
        conn = await restored.connect()
        try:
            ledger_path = lab / "ledger.json"
            signing = secrets.token_bytes(32)
            now = datetime.now(timezone.utc)
            document = {"schema_version": 2, "source": "isolated-pitr", "scope": "sistenovo-qa",
                        "backup_at": backup_at.isoformat(), "covered_through": now.isoformat(),
                        "generated_at": now.isoformat(), "first_sequence": 1, "last_sequence": 1,
                        "entries": [{"sequence": 1, "submission_id": str(key), "suppressed_at": stamp.isoformat()}]}
            checkpoint = RestoreCheckpoint("isolated-pitr", "sistenovo-qa", backup_at, 0, now, 1)
            stale = (now - timedelta(seconds=1)).isoformat()
            for bad in (None, document | {"entries": []}, document | {"covered_through": stale},
                        document | {"signature_mismatch": True}):
                signature = ""
                if bad is not None:
                    ledger_path.write_text(json.dumps(bad))
                    signature = hmac.new(signing, ledger_path.read_bytes(), hashlib.sha256).hexdigest()
                    if "signature_mismatch" in bad:
                        signature = "0" * 64
                try:
                    await reconcile_restore(conn, ledger_path, signature, signing, checkpoint, now)
                except RestoreNotReady:
                    pass
                else:
                    raise AssertionError("Incomplete ledger opened readiness")
            ledger_path.write_text(json.dumps(document))
            signature = hmac.new(signing, ledger_path.read_bytes(), hashlib.sha256).hexdigest()
            for _ in range(2):
                await reconcile_restore(conn, ledger_path, signature, signing, checkpoint, now + timedelta(minutes=6))
            recovered_before = commercial(restored, before)
            assert recovered_before[:7] == expected[0][:7] and recovered_before[-1] is None
            assert await conn.fetchval("SELECT snapshot->'last_paid_touch'='null' FROM webform_attribution WHERE submission_id=$1", UUID(before["submission_id"]))
            current = commercial(restored, private)
            assert current[:7] == expected[2][:7] and current[-1] is None
            assert await conn.fetchval("SELECT snapshot->'last_paid_touch'='null' FROM webform_attribution WHERE submission_id=$1", key)
            assert not await record_evidence(conn, key, "sistenovo-qa", "google", "ads_attribution", "VERIFIED",
                "sistenovo-consent-v1", "TEST_REFERENCE", "synthetic", now, now + timedelta(hours=1))
        finally:
            await conn.close()
        with ingress(lab, restored) as (gate, _):
            assert post(gate, "reconciliation/receipt", after) == {"kind": "CONFIRMED"}
            post(gate, "submit", payload, after)
            assert commercial(restored, after) == expected[1]
        assert source.psql("SELECT system_identifier FROM pg_control_system()") == restored.psql(
            "SELECT system_identifier FROM pg_control_system()")
        print("PITR positive: 3 original transactions, 2 post-backup; unchanged receipt/qualification/outbox; expiry and later suppression reapplied")
        print(f"PostgreSQL {source.psql('SHOW server_version')}; source timeline 1; restore timeline 2; target {lsn}")
        size = lambda directory: sum(p.stat().st_size for p in directory.rglob("*") if p.is_file())
        print(f"Backup {size(BACKUP)} bytes in {backup_seconds:.2f}s; WAL {size(archive)} bytes; recovery {restore_seconds:.2f}s")
        await negatives(lab, archive, segment, after, clusters)
    finally:
        for cluster in reversed(clusters):
            cluster.stop()


async def negatives(lab, archive, segment, after, clusters):
    damaged = lab / "bad-backup"
    shutil.copytree(BACKUP, damaged)
    (damaged / "PG_VERSION").unlink()
    assert run([PG / "pg_verifybackup", damaged]).returncode != 0
    assert segment.isalnum()
    for case in ("missing", "corrupt", "timeline", "early"):
        path = lab / ("wal-" + case)
        path.mkdir()
        for wal in archive.iterdir():
            if wal.name != segment or case not in {"missing", "corrupt"}:
                os.link(wal, path / wal.name)
        if case == "corrupt":
            (path / segment).write_bytes(bytes(16 * 1024 * 1024))
        cluster = Cluster(lab, case, 54833)
        clusters.append(cluster)
        label = "qa_before_commercial" if case == "early" else "qa_required_commercial"
        result = restore(cluster, path, label, "99" if case == "timeline" else "1")
        if case == "early":
            assert result.returncode == 0
            promote_ready(cluster)
            assert commercial(cluster, after) is None
        else:
            assert result.returncode != 0
        cluster.stop()
        print(f"PITR negative {case}: admission blocked")
    print("PITR negatives: damaged manifest; missing/stale ledger even after promote; repeat idempotent; pending/sent outbox identities preserved; no SMTP")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-synthetic-only", required=True, action="store_true")
    parser.add_argument("--pg-bin", required=True, type=Path)
    parser.add_argument("--lambda-bundle", required=True, type=Path)
    args = parser.parse_args()
    PG = args.pg_bin.resolve(strict=True)
    assert " 16." in require([PG / "postgres", "--version"])
    with tempfile.TemporaryDirectory(prefix="crm-pitr-", dir="/tmp") as workdir:
        lab = Path(workdir)
        shutil.copyfile(args.lambda_bundle.resolve(strict=True), lab / "lead-handler.mjs")
        asyncio.run(exercise(lab))
