import asyncio
import importlib.util
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import asyncpg
import pytest
import pytest_asyncio
from fastapi import HTTPException
from pydantic import ValidationError

API = Path(__file__).resolve().parents[1]
PROXMOX = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(API))
from app.core.crm_access import CRMAccess, require_crm_access, require_linkedin_editor
from app.linkedin_integrity import content_digest, transition_lifecycle
from app.routers.v1.linkedin_actions import ManualActionReport, report_manual_action, Correction, correct_event
from app.routers.v1.linkedin_approvals import ApprovalDecision, ApprovalRequest, approve_draft, create_approval, reject_draft
from app.routers.v1.linkedin_leads import LinkedInImport, import_leads
from app.routers.v1.linkedin_lifecycle import TransitionRequest, transition
from app.routers.v1 import linkedin_knowledge_base as kb

BASE = Path(__file__).parent / "fixtures/linkedin_wave1_base.sql"
MIGRATION = PROXMOX / "services/infra-composable-crm/database-schemas/28_linkedin_wave1_integrity.sql"
ROLLBACK = PROXMOX / "services/infra-composable-crm/database-schemas/rollback/28_linkedin_wave1_integrity.sql"
ARTIFACTS = Path("/tmp/lss-wave1-test-artifacts")
KB_MUTATION = PROXMOX / "services/infra-composable-crm/database-schemas/29_knowledge_query_idempotency.sql"
KB_ROLLBACK = PROXMOX / "services/infra-composable-crm/database-schemas/rollback/29_knowledge_query_idempotency.sql"
PARITY_RUNNER = PROXMOX / "services/infra-sistenovo-qa/lss/reconcile_lss_parity.py"
IMPORT_MIGRATION = PROXMOX / "services/infra-composable-crm/database-schemas/30_linkedin_atomic_import.sql"


def parity_module():
    spec = importlib.util.spec_from_file_location("lss_parity_test", PARITY_RUNNER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def cluster():
    external_dsn = os.getenv("LSS_TEST_PG_DSN")
    if external_dsn:
        if os.getenv("LSS_TEST_PG_RESET_ACK") != "lss-migration-rehearsal:postgres:lss_test":
            raise RuntimeError("External PostgreSQL requires the exact disposable rehearsal acknowledgment")
        yield {"dsn": external_dsn}
        return
    pg_bin = os.getenv("LSS_TEST_PG_BIN")
    if not pg_bin:
        pytest.skip("Set LSS_TEST_PG_BIN to disposable PostgreSQL binaries")
    with tempfile.TemporaryDirectory(prefix="lss-wave1-pg-", dir="/tmp") as temporary:
        root = Path(temporary); data = root / "data"; sock = root / "socket"; sock.mkdir()
        subprocess.run([str(Path(pg_bin) / "initdb"), "-D", str(data), "--auth=trust", "--no-sync", "-U", "postgres"], check=True, capture_output=True)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0)); port = listener.getsockname()[1]
        log = (root / "postgres.log").open("w")
        process = subprocess.Popen([str(Path(pg_bin) / "postgres"), "-D", str(data), "-k", str(sock), "-p", str(port), "-h", ""], stdout=log, stderr=subprocess.STDOUT)
        for _ in range(50):
            ready = subprocess.run([str(Path(pg_bin) / "pg_isready"), "-h", str(sock), "-p", str(port), "-d", "postgres"], capture_output=True, timeout=2)
            if ready.returncode == 0:
                break
            import time
            time.sleep(0.1)
        else:
            process.terminate(); process.wait(timeout=10)
            raise RuntimeError("Disposable PostgreSQL did not become ready")
        try:
            yield {"socket": str(sock), "port": port}
        finally:
            process.terminate(); process.wait(timeout=15); log.close()


async def connect(cluster):
    if "dsn" in cluster:
        return await asyncpg.connect(cluster["dsn"])
    return await asyncpg.connect(
        host=cluster["socket"], port=cluster["port"], user="postgres", database="postgres"
    )


def validate_external_identity(identity):
    expected = ("lss_test", "postgres", "lss-migration-rehearsal", False, "127.0.0.1", 5432)
    if tuple(identity) != expected:
        raise RuntimeError("Refusing reset outside the restricted disposable rehearsal role/database/network")


@pytest_asyncio.fixture
async def conn(cluster):
    connection = await connect(cluster)
    if "dsn" in cluster:
        identity = await connection.fetchrow("""SELECT current_user, current_database(),
            current_setting('lss.cluster_identity', true),
            (SELECT rolsuper FROM pg_roles WHERE rolname=current_user),
            COALESCE(host(inet_server_addr()), ''), inet_server_port()""")
        try:
            validate_external_identity(identity)
        except RuntimeError:
            await connection.close()
            raise
    await connection.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public")
    try:
        yield connection
    finally:
        await connection.close()


def test_external_identity_rejects_wrong_target():
    with pytest.raises(RuntimeError):
        validate_external_identity(("postgres", "postgres", "lss-migration-rehearsal", True, "192.168.1.75", 5432))


@pytest.mark.asyncio
async def test_parity_validation_failure_rolls_back_all_schema_changes(conn):
    validation = parity_module().validation_sql({}, {"parity_probe"}, set(), False)
    with pytest.raises(asyncpg.PostgresError):
        async with conn.transaction():
            await conn.execute("CREATE TABLE public.parity_probe(id integer)")
            await conn.execute("INSERT INTO public.parity_probe VALUES (1)")
            await conn.execute(validation)
    assert await conn.fetchval("SELECT to_regclass('public.parity_probe')") is None


@pytest.mark.asyncio
async def test_parity_sequence_ownership_follows_new_table_and_column(conn):
    module = parity_module()
    accepted = [
        "CREATE SEQUENCE public.parity_serial_seq;",
        "ALTER SEQUENCE public.parity_serial_seq OWNED BY public.parity_serial.value;",
        "CREATE TABLE IF NOT EXISTS public.parity_serial(id uuid);",
    ]
    columns = ["ALTER TABLE public.parity_serial ADD COLUMN IF NOT EXISTS value bigint DEFAULT nextval('public.parity_serial_seq');"]
    ordered = module.ordered_statements(accepted, columns)
    assert [statement.split()[0] + " " + statement.split()[1] for statement in ordered] == [
        "CREATE SEQUENCE", "CREATE TABLE", "ALTER TABLE", "ALTER SEQUENCE"
    ]
    async with conn.transaction():
        for statement in ordered:
            await conn.execute(statement)
        assert await conn.fetchval("SELECT pg_get_serial_sequence('public.parity_serial', 'value')") == "public.parity_serial_seq"
        await conn.execute("GRANT USAGE ON public.parity_serial_seq TO lss_crm")
        assert await conn.fetchval("SELECT has_sequence_privilege('lss_crm', 'public.parity_serial_seq', 'USAGE')") is True
        assert await conn.fetchval("SELECT current_user <> 'lss_crm'") is True


def editor():
    return CRMAccess(uuid4(), False, {"linkedin_sourcing": "editor"}, frozenset())


async def prepare(conn):
    await conn.execute(BASE.read_text())
    await conn.execute(MIGRATION.read_text())


async def lead(conn, name="Synthetic"):
    lead_id = await conn.fetchval("INSERT INTO linkedin_leads(linkedin_url,full_name) VALUES($1,$2) RETURNING id", f"https://example.test/{uuid4()}", name)
    await conn.execute("INSERT INTO linkedin_lead_lifecycle(linkedin_lead_id) VALUES($1)", lead_id)
    return lead_id


async def approval(conn, access, lead_id, text="Synthetic proposal"):
    return await create_approval(ApprovalRequest(linkedin_lead_id=lead_id, draft_message=text), conn, access)


@pytest.mark.asyncio
async def test_import_persists_without_invitation_activity(conn):
    await prepare(conn)
    await conn.execute(IMPORT_MIGRATION.read_text())
    result = await import_leads(LinkedInImport(leads=[{"linkedin_url": "https://linkedin.com/in/synthetic-import", "full_name": "Synthetic Import"}], auto_classify=False), conn, editor(), "wave1-import-0001")
    assert result["successful"] == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_attempts") == 0
    assert await conn.fetchval("SELECT count(*) FROM linkedin_lead_lifecycle") == 1


@pytest.mark.asyncio
async def test_authenticated_atomic_approval_never_creates_sent_conversation(conn):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    created = await approval(conn, access, lead_id)
    approved = await approve_draft(created["id"], ApprovalDecision(expected_draft_digest=created["draft_digest"], approved_by="forged-actor"), conn, access)
    assert str(approved["approved_by_uuid"]) == str(access.subject)
    assert approved["approved_by"] != "forged-actor"
    assert approved["final_digest"] == content_digest(created["draft_message"])
    assert await conn.fetchval("SELECT count(*) FROM linkedin_conversations WHERE direction='SENT'") == 0
    assert await conn.fetchval("SELECT manual_action_status FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id) == "AWAITING_MANUAL_ACTION"
    assert await conn.fetchval("SELECT count(*) FROM linkedin_action_events WHERE approval_id=$1", created["id"]) == 3
    with pytest.raises(HTTPException) as duplicate:
        await approve_draft(created["id"], ApprovalDecision(expected_draft_digest=created["draft_digest"]), conn, access)
    assert duplicate.value.status_code == 409

@pytest.mark.asyncio
async def test_stale_and_concurrent_approval_are_safe(conn, cluster):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    stale = await approval(conn, access, lead_id)
    with pytest.raises(HTTPException) as error:
        await approve_draft(stale["id"], ApprovalDecision(expected_draft_digest="0" * 64), conn, access)
    assert error.value.status_code == 409
    created = await approval(conn, access, lead_id)
    second = await connect(cluster)
    async def decide(connection):
        try:
            return await approve_draft(created["id"], ApprovalDecision(expected_draft_digest=created["draft_digest"]), connection, access)
        except HTTPException as exc:
            return exc
    try:
        results = await asyncio.gather(decide(conn), decide(second))
    finally:
        await second.close()
    assert sum(isinstance(x, HTTPException) and x.status_code == 409 for x in results) == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_action_events WHERE approval_id=$1 AND event_type='APPROVED'", created["id"]) == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_conversations") == 0


@pytest.mark.asyncio
async def test_manual_report_is_idempotent_unverified_and_correctable(conn):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    created = await approval(conn, access, lead_id)
    await approve_draft(created["id"], ApprovalDecision(expected_draft_digest=created["draft_digest"]), conn, access)
    report = ManualActionReport(linkedin_lead_id=lead_id, approval_id=created["id"], idempotency_key="synthetic-report-0001")
    first = await report_manual_action(report, conn, access)
    second = await report_manual_action(report, conn, access)
    assert first["id"] == second["id"]
    assert first["source"] == "USER_REPORTED" and first["verification_status"] == "UNVERIFIED"
    assert await conn.fetchval("SELECT manual_action_status FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id) == "USER_REPORTED_SENT"
    correction = await correct_event(first["id"], Correction(reason="Synthetic timestamp correction", idempotency_key="synthetic-correction-1"), conn, access)
    assert correction["supersedes_event_id"] == first["id"]
    with pytest.raises(Exception):
        await conn.execute("UPDATE linkedin_action_events SET verification_status='VERIFIED' WHERE id=$1", first["id"])
    original = await conn.fetchrow("SELECT * FROM linkedin_action_events WHERE id=$1", first["id"])
    assert original["verification_status"] == "UNVERIFIED"
    # A corrected false send report restores AWAITING_MANUAL_ACTION and allows a new report.
    assert await conn.fetchval("SELECT manual_action_status FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id) == "AWAITING_MANUAL_ACTION"
    second_report = await report_manual_action(
        ManualActionReport(linkedin_lead_id=lead_id, approval_id=created["id"], idempotency_key="synthetic-report-0002"),
        conn, access)
    assert second_report["id"] != first["id"]
    with pytest.raises(Exception):
        await report_manual_action(
            ManualActionReport(linkedin_lead_id=lead_id, approval_id=created["id"], idempotency_key="synthetic-report-0003"),
            conn, access)


@pytest.mark.asyncio
async def test_rejection_never_enters_manual_action(conn):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    created = await approval(conn, access, lead_id)
    rejected = await reject_draft(created["id"], ApprovalDecision(expected_draft_digest=created["draft_digest"]), conn, access)
    assert rejected["action_state"] == "REJECTED"
    assert await conn.fetchval("SELECT manual_action_status FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id) == "NOT_READY"
    assert await conn.fetchval("SELECT count(*) FROM linkedin_conversations") == 0


@pytest.mark.asyncio
async def test_lifecycle_transitions_versions_and_authority(conn):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    with pytest.raises(HTTPException):
        await transition(lead_id, TransitionRequest(dimension="relationship", new_state="REPLIED", expected_version=1, idempotency_key="invalid-transition-1"), conn, access)
    changed = await transition(lead_id, TransitionRequest(dimension="relationship", new_state="ACCEPTED", expected_version=1, idempotency_key="valid-transition-1"), conn, access)
    assert changed["version"] == 2
    with pytest.raises(HTTPException) as stale:
        await transition(lead_id, TransitionRequest(dimension="relationship", new_state="REPLIED", expected_version=1, idempotency_key="stale-transition-1"), conn, access)
    assert stale.value.status_code == 409
    with pytest.raises(ValidationError):
        TransitionRequest(dimension="manual_action", new_state="AWAITING_MANUAL_ACTION", expected_version=2, idempotency_key="forbidden-authority-1")
    with pytest.raises(HTTPException) as authority:
        await transition_lifecycle(conn, lead_id=lead_id, dimension="meeting", new_state="BOOKED", authority="HUMAN")
    assert authority.value.status_code == 403


def test_anonymous_viewer_and_cross_project_authorization(monkeypatch):
    with pytest.raises(HTTPException) as anonymous:
        require_crm_access(None)
    assert anonymous.value.status_code == 401
    viewer = CRMAccess(uuid4(), False, {"linkedin_sourcing": "viewer"}, frozenset())
    other = CRMAccess(uuid4(), False, {"form_entries": "editor"}, frozenset())
    for access in (viewer, other):
        with pytest.raises(HTTPException) as forbidden:
            require_linkedin_editor(access)
        assert forbidden.value.status_code == 403
    assert require_linkedin_editor(editor()).allows_project("linkedin_sourcing", write=True)

@pytest.mark.asyncio
async def test_historical_67_reconciliation_is_repeatable_and_reversible(conn):
    await conn.execute(BASE.read_text())
    original_metadata = {"initial_score": 50, "auto_classified": True}
    for index in range(67):
        lead_id = await conn.fetchval(
            "INSERT INTO linkedin_leads(linkedin_url,full_name,status) VALUES($1,$2,'NEW') RETURNING id",
            f"https://example.test/historical-{index}", f"Synthetic {index}")
        await conn.execute(
            "INSERT INTO linkedin_attempts(linkedin_lead_id,attempt_type,result,metadata) VALUES($1,'INVITE','COMPLETED',$2::jsonb)",
            lead_id, json.dumps(original_metadata))
    legitimate = await conn.fetchval(
        "INSERT INTO linkedin_leads(linkedin_url,full_name,status,invite_sent_at) VALUES('https://example.test/legitimate','Legitimate control','INVITE_SENT',NOW()) RETURNING id")
    await conn.execute(
        "INSERT INTO linkedin_attempts(linkedin_lead_id,attempt_type,result,metadata) VALUES($1,'INVITE','COMPLETED',$2::jsonb)",
        legitimate, json.dumps(original_metadata))
    unrelated = await conn.fetchval("INSERT INTO linkedin_leads(linkedin_url,full_name) VALUES('https://example.test/unrelated','Unrelated control') RETURNING id")
    await conn.execute("INSERT INTO linkedin_attempts(linkedin_lead_id,attempt_type,result,metadata) VALUES($1,'INVITE','COMPLETED','{}')", unrelated)
    ambiguous = await conn.fetchval("INSERT INTO linkedin_leads(linkedin_url,full_name) VALUES('https://example.test/ambiguous','Ambiguous control') RETURNING id")
    await conn.execute(
        "INSERT INTO linkedin_attempts(linkedin_lead_id,attempt_type,result,metadata) VALUES($1,'INVITE','COMPLETED',$2::jsonb)",
        ambiguous, json.dumps({**original_metadata, "provider_event_id": "synthetic-evidence"}))
    corrected = await conn.fetchval("INSERT INTO linkedin_leads(linkedin_url,full_name) VALUES('https://example.test/corrected','Already corrected') RETURNING id")
    await conn.execute(
        "INSERT INTO linkedin_attempts(linkedin_lead_id,attempt_type,result,metadata) VALUES($1,'RESEARCH','COMPLETED',$2::jsonb)",
        corrected, json.dumps(original_metadata))
    before = {"legacy_candidates": await conn.fetchval("SELECT count(*) FROM linkedin_attempts a JOIN linkedin_leads l ON l.id=a.linkedin_lead_id WHERE a.attempt_type='INVITE' AND a.result='COMPLETED' AND l.invite_sent_at IS NULL AND a.metadata ? 'initial_score' AND NOT a.metadata ? 'provider_event_id'")}
    assert before["legacy_candidates"] == 67
    await conn.execute(MIGRATION.read_text())
    after = {
        "reconciled": await conn.fetchval("SELECT count(*) FROM linkedin_import_attempt_reconciliations"),
        "research_attempts": await conn.fetchval("SELECT count(*) FROM linkedin_attempts WHERE attempt_type='RESEARCH'"),
        "legitimate_invites": await conn.fetchval("SELECT count(*) FROM linkedin_attempts WHERE linkedin_lead_id=$1 AND attempt_type='INVITE' AND result='COMPLETED'", legitimate),
        "unrelated_invites": await conn.fetchval("SELECT count(*) FROM linkedin_attempts WHERE linkedin_lead_id=$1 AND attempt_type='INVITE'", unrelated),
        "ambiguous_invites": await conn.fetchval("SELECT count(*) FROM linkedin_attempts WHERE linkedin_lead_id=$1 AND attempt_type='INVITE'", ambiguous),
        "already_corrected": await conn.fetchval("SELECT count(*) FROM linkedin_attempts WHERE linkedin_lead_id=$1 AND attempt_type='RESEARCH'", corrected),
    }
    assert after == {"reconciled": 67, "research_attempts": 68, "legitimate_invites": 1,
                     "unrelated_invites": 1, "ambiguous_invites": 1, "already_corrected": 1}
    preserved = await conn.fetchval("SELECT count(*) FROM linkedin_import_attempt_reconciliations WHERE original_attempt_type='INVITE' AND original_result='COMPLETED' AND original_metadata->>'initial_score'='50'")
    assert preserved == 67
    with pytest.raises(asyncpg.PostgresError):
        await conn.execute("UPDATE linkedin_import_attempt_reconciliations SET reason='tamper'")
    await conn.execute(MIGRATION.read_text())
    assert await conn.fetchval("SELECT count(*) FROM linkedin_import_attempt_reconciliations") == 67
    await conn.execute(ROLLBACK.read_text())
    restored = await conn.fetchval("SELECT count(*) FROM linkedin_attempts a JOIN linkedin_leads l ON l.id=a.linkedin_lead_id WHERE l.invite_sent_at IS NULL AND a.attempt_type='INVITE' AND a.result='COMPLETED' AND a.metadata ? 'initial_score' AND NOT a.metadata ? 'provider_event_id'")
    assert restored == 67
    assert await conn.fetchval("SELECT count(*) FROM linkedin_attempts WHERE linkedin_lead_id=$1 AND attempt_type='INVITE'", legitimate) == 1
    assert not await conn.fetchval("SELECT to_regclass('linkedin_action_events') IS NOT NULL")
    await conn.execute(MIGRATION.read_text())
    assert await conn.fetchval("SELECT count(*) FROM linkedin_import_attempt_reconciliations") == 67
    ARTIFACTS.mkdir(exist_ok=True)
    evidence = {"synthetic_only": True, "before": before, "after": after, "repeat_reconciled": 67, "rollback_restored": 67, "reapply_reconciled": 67}
    (ARTIFACTS / "migration-reconciliation.json").write_text(json.dumps(evidence, indent=2))


@pytest.mark.asyncio
async def test_concurrent_manual_reports_have_one_ledger_effect(conn, cluster):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    created = await approval(conn, access, lead_id)
    await approve_draft(created["id"], ApprovalDecision(expected_draft_digest=created["draft_digest"]), conn, access)
    second = await connect(cluster)
    async def report(connection, suffix):
        data = ManualActionReport(linkedin_lead_id=lead_id, approval_id=created["id"], idempotency_key=f"concurrent-report-{suffix}")
        try:
            return await report_manual_action(data, connection, access)
        except Exception as exc:
            return exc
    try:
        results = await asyncio.gather(report(conn, "a"), report(second, "b"))
    finally:
        await second.close()
    assert not any(isinstance(x, Exception) for x in results), results
    assert len({x["id"] for x in results}) == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_action_events WHERE approval_id=$1 AND event_type='USER_REPORTED_SENT'", created["id"]) == 1


@pytest.mark.asyncio
async def test_cross_dimension_guards_and_lifecycle_replay(conn):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    with pytest.raises(HTTPException) as message:
        await create_approval(ApprovalRequest(linkedin_lead_id=lead_id, draft_message="Message", action_type="MESSAGE"), conn, access)
    assert message.value.status_code == 409
    request = TransitionRequest(dimension="relationship", new_state="ACCEPTED", expected_version=1, idempotency_key="replay-relationship-1")
    first = await transition(lead_id, request, conn, access)
    assert await conn.fetchval(
        "SELECT jsonb_typeof(payload) FROM linkedin_action_events WHERE idempotency_key='replay-relationship-1'"
    ) == "object"
    replay = await transition(lead_id, request, conn, access)
    assert first["version"] == replay["version"] == 2
    assert await conn.fetchval("SELECT count(*) FROM linkedin_action_events WHERE idempotency_key='replay-relationship-1'") == 1
    with pytest.raises(HTTPException):
        await transition(lead_id, TransitionRequest(dimension="qualification", new_state="QUALIFIED", expected_version=2, idempotency_key="synthetic-a"), conn, access)
    await transition(lead_id, TransitionRequest(dimension="relationship", new_state="REPLIED", expected_version=2, idempotency_key="synthetic-b"), conn, access)
    with pytest.raises(HTTPException):
        await create_approval(ApprovalRequest(linkedin_lead_id=lead_id, draft_message="Duplicate invite"), conn, access)
    qualified = await transition(lead_id, TransitionRequest(dimension="qualification", new_state="QUALIFIED", expected_version=3, idempotency_key="synthetic-c"), conn, access)
    assert qualified["qualification_status"] == "QUALIFIED"
    other = await lead(conn)
    with pytest.raises(HTTPException):
        await transition_lifecycle(conn, lead_id=other, dimension="meeting", new_state="BOOKED", authority="AUTHORIZED_PROVIDER")
    with pytest.raises(HTTPException):
        await transition_lifecycle(conn, lead_id=other, dimension="opportunity", new_state="CONVERTED", authority="SYSTEM")


@pytest.mark.asyncio
async def test_approve_reject_race_has_one_decision(conn, cluster):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    created = await approval(conn, access, lead_id)
    second = await connect(cluster)
    decision = ApprovalDecision(expected_draft_digest=created["draft_digest"])
    async def call(fn, connection):
        try:
            return await fn(created["id"], decision, connection, access)
        except HTTPException as exc:
            return exc
    try:
        results = await asyncio.gather(call(approve_draft, conn), call(reject_draft, second))
    finally:
        await second.close()
    assert sum(isinstance(x, HTTPException) and x.status_code == 409 for x in results) == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_conversations") == 0
    assert await conn.fetchval("SELECT count(*) FROM linkedin_action_events WHERE approval_id=$1 AND event_type IN ('APPROVED','REJECTED')", created["id"]) == 1


@pytest.mark.asyncio
async def test_rollback_refuses_to_discard_new_activity(conn):
    await prepare(conn); access = editor(); lead_id = await lead(conn)
    created = await approval(conn, access, lead_id)
    with pytest.raises(asyncpg.PostgresError, match="forward recovery"):
        await conn.execute(ROLLBACK.read_text())
    await conn.execute("ROLLBACK")
    assert await conn.fetchval("SELECT count(*) FROM linkedin_action_events WHERE approval_id=$1", created["id"]) == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id) == 1


@pytest.mark.asyncio
async def test_interrupted_and_unexpected_schema_migrations_are_atomic(conn):
    await conn.execute(BASE.read_text())
    lead_id = await conn.fetchval("INSERT INTO linkedin_leads(linkedin_url,full_name) VALUES('https://example.test/interruption','Interrupted') RETURNING id")
    await conn.execute("INSERT INTO linkedin_attempts(linkedin_lead_id,attempt_type,result,metadata) VALUES($1,'INVITE','COMPLETED','{\"initial_score\":50,\"auto_classified\":true}')", lead_id)
    interrupted = MIGRATION.read_text().rsplit("COMMIT;", 1)[0] + "SELECT 1/0;\nCOMMIT;"
    with pytest.raises(asyncpg.PostgresError):
        await conn.execute(interrupted)
    await conn.execute("ROLLBACK")
    assert await conn.fetchval("SELECT attempt_type FROM linkedin_attempts WHERE linkedin_lead_id=$1", lead_id) == "INVITE"
    assert not await conn.fetchval("SELECT to_regclass('linkedin_import_attempt_reconciliations') IS NOT NULL")
    await conn.execute("DROP TABLE linkedin_approvals")
    with pytest.raises(asyncpg.PostgresError):
        await conn.execute(MIGRATION.read_text())
    await conn.execute("ROLLBACK")
    assert await conn.fetchval("SELECT attempt_type FROM linkedin_attempts WHERE linkedin_lead_id=$1", lead_id) == "INVITE"
    assert not await conn.fetchval("SELECT to_regclass('linkedin_import_attempt_reconciliations') IS NOT NULL")


async def prepare_kb_mutation(conn):
    await conn.execute(KB_MUTATION.read_text())
    await conn.execute("""
        CREATE TABLE IF NOT EXISTS linkedin_query_history (
            id bigserial PRIMARY KEY, pack text NOT NULL, query text NOT NULL,
            query_hash text NOT NULL UNIQUE, used_at timestamptz NOT NULL DEFAULT NOW()
        )
    """)


@pytest.mark.asyncio
async def test_kb_get_is_side_effect_free_for_all_query_parameters():
    class MutationSpy:
        async def execute(self, *args):
            raise AssertionError("GET attempted a mutation")
        async def executemany(self, *args):
            raise AssertionError("GET attempted a mutation")

    item = {"query": "Synthetic preview", "query_hash": "a" * 32,
            "meta": {}, "source": "kb", "source_pack": "GUARDIAN"}
    with patch.object(kb, "_fetch_pool_queries", new=AsyncMock(return_value=[item])) as pool:
        result = await kb.get_queries_for_pack("GUARDIAN", 1, 30, False, False, MutationSpy())
        pool.assert_awaited_once()
        with pytest.raises(HTTPException) as rejected:
            await kb.get_queries_for_pack("GUARDIAN", 1, 30, True, True, MutationSpy())
    assert rejected.value.status_code == 400
    assert pool.await_count == 1
    assert result["reserved"] is False and result["persist_generated"] is False
    assert result["items"] == [item]


@pytest.mark.asyncio
async def test_kb_mutation_openapi_requires_editor_and_idempotency_key():
    from app.main import app
    for suffix in ("reserve", "generate"):
        path = f"/v1/linkedin-sourcing/knowledge-base/queries/{{pack}}/{suffix}"
        route = next(r for r in app.routes if getattr(r, "path", None) == path and "POST" in r.methods)
        assert any(dep.call is require_linkedin_editor for dep in route.dependant.dependencies)
        parameter = next(p for p in app.openapi()["paths"][path]["post"]["parameters"]
                         if p["name"] == "Idempotency-Key")
        assert parameter["required"] is True
    get_parameters = app.openapi()["paths"]["/v1/linkedin-sourcing/knowledge-base/queries/{pack}"]["get"]["parameters"]
    defaults = {p["name"]: p["schema"]["default"] for p in get_parameters if p["name"] in ("reserve", "persist_generated")}
    assert defaults == {"reserve": False, "persist_generated": False}


@pytest.mark.asyncio
async def test_kb_reservation_replay_and_key_misuse(conn):
    await prepare_kb_mutation(conn)
    access = editor()
    request = kb.QueryReservation(query="Synthetic knowledge query")
    first = await kb.reserve_query("GUARDIAN", request, conn, access, "kb-reserve-001")
    replay = await kb.reserve_query("GUARDIAN", request, conn, access, "kb-reserve-001")
    assert first["replay"] is False and replay["replay"] is True
    assert {k: v for k, v in first.items() if k != "replay"} == {k: v for k, v in replay.items() if k != "replay"}
    with pytest.raises(HTTPException) as conflict:
        await kb.reserve_query("GUARDIAN", kb.QueryReservation(query="Different query"), conn, access, "kb-reserve-001")
    assert conflict.value.status_code == 409
    assert await conn.fetchval("SELECT count(*) FROM linkedin_query_history") == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_query_mutation_requests") == 1


@pytest.mark.asyncio
async def test_kb_concurrent_reservation_has_one_history_row(conn, cluster):
    await prepare_kb_mutation(conn)
    access = editor()
    second = await connect(cluster)
    request = kb.QueryReservation(query="Concurrent synthetic query")
    try:
        results = await asyncio.gather(
            kb.reserve_query("MOTOR", request, conn, access, "kb-concurrent-001"),
            kb.reserve_query("MOTOR", request, second, access, "kb-concurrent-001"))
    finally:
        await second.close()
    assert [row["replay"] for row in results].count(False) == 1
    assert [row["replay"] for row in results].count(True) == 1
    assert results[0]["query_hash"] == results[1]["query_hash"]
    assert await conn.fetchval("SELECT count(*) FROM linkedin_query_history") == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_query_mutation_requests") == 1


@pytest.mark.asyncio
async def test_kb_generation_post_is_idempotent(conn):
    await prepare_kb_mutation(conn)
    access = editor()
    item = {"query": "Generated synthetic preview", "query_hash": "b" * 32,
            "meta": {}, "source": "kb", "source_pack": "FORTALEZA"}
    with patch.object(kb, "_fetch_pool_queries", new=AsyncMock(return_value=[item])) as pool:
        data = kb.QueryGenerationRequest(count=1, reserve=True, persist_generated=False)
        first = await kb.generate_queries_for_pack("FORTALEZA", data, conn, access, "kb-generate-001")
        replay = await kb.generate_queries_for_pack("FORTALEZA", data, conn, access, "kb-generate-001")
    assert pool.await_count == 1
    assert first["items"] == replay["items"] == [item]
    assert first["replay"] is False and replay["replay"] is True
    assert await conn.fetchval("SELECT count(*) FROM linkedin_query_history") == 1


@pytest.mark.asyncio
async def test_kb_migration_29_repeat_and_activity_guarded_rollback(conn):
    await prepare_kb_mutation(conn)
    await conn.execute(KB_MUTATION.read_text())
    await conn.execute(KB_ROLLBACK.read_text())
    assert await conn.fetchval("SELECT to_regclass('linkedin_query_mutation_requests')") is None
    await prepare_kb_mutation(conn)
    await kb.reserve_query("GUARDIAN", kb.QueryReservation(query="Protected mutation evidence"),
                           conn, editor(), "kb-rollback-001")
    with pytest.raises(asyncpg.PostgresError, match="forward recovery"):
        await conn.execute(KB_ROLLBACK.read_text())
    await conn.execute("ROLLBACK")
    assert await conn.fetchval("SELECT count(*) FROM linkedin_query_history") == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_query_mutation_requests") == 1
