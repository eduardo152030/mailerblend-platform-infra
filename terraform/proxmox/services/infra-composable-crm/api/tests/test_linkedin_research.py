import asyncio
import base64
from datetime import datetime, timezone
import hashlib
import hmac
import json
from pathlib import Path
import runpy
import time
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from test_linkedin_wave1 import cluster, conn, connect, editor  # noqa: F401
from app.linkedin_research import ResearchEvidence, run_research
from app.routers.v1.linkedin_leads import LinkedInImport, import_leads

PROXMOX = Path(__file__).resolve().parents[4]
MIGRATION30 = PROXMOX / "services/infra-composable-crm/database-schemas/30_linkedin_atomic_import.sql"
MIGRATION31 = PROXMOX / "services/infra-composable-crm/database-schemas/31_linkedin_research_evidence.sql"
ROLLBACK31 = PROXMOX / "services/infra-composable-crm/database-schemas/rollback/31_linkedin_research_evidence.sql"


async def prepare(conn):
    base = PROXMOX / "services/infra-composable-crm/api/tests/fixtures/linkedin_wave1_base.sql"
    wave1 = PROXMOX / "services/infra-composable-crm/database-schemas/28_linkedin_wave1_integrity.sql"
    kb = PROXMOX / "services/infra-composable-crm/database-schemas/29_knowledge_query_idempotency.sql"
    await conn.execute(base.read_text())
    await conn.execute(wave1.read_text())
    await conn.execute(kb.read_text())
    await conn.execute(MIGRATION30.read_text())
    await conn.execute(MIGRATION31.read_text())


async def lead(conn):
    imported = await import_leads(LinkedInImport(auto_classify=False, leads=[{
        "linkedin_url": f"https://www.linkedin.com/in/research-{uuid4().hex}",
        "full_name": "Research Synthetic", "company": "Synthetic QA", "pack_candidate": "GUARDIAN",
    }]), conn, editor(), "research-import-" + uuid4().hex)
    return UUID(imported["imported_ids"][0]), UUID(imported["batch_id"])


async def duplicate_batch(conn, original_batch):
    row = await conn.fetchrow("SELECT linkedin_url,full_name,company,pack_candidate FROM linkedin_leads WHERE created_import_batch_id=$1", original_batch)
    imported = await import_leads(LinkedInImport(auto_classify=False, leads=[{
        "linkedin_url": row["linkedin_url"], "full_name": row["full_name"],
        "company": row["company"], "pack_candidate": row["pack_candidate"],
    }]), conn, editor(), "research-duplicate-" + uuid4().hex)
    assert imported["items"][0]["outcome"] == "DUPLICATE"
    assert UUID(imported["batch_id"]) != original_batch
    return UUID(imported["batch_id"])


def evidence(batch_id=None):
    return ResearchEvidence(
        evidence_id="places-001", signal_hash="026a080ea29b1872", provider="QA_PLACES_MOCK",
        model="gemma-4-26b", prompt_version="research-v1", schema_version="research-evidence-v1",
        recommendation="Synthetic recommendation hypothesis", qualification_hypothesis="REPUTATION_REVIEW",
        execution_id="execution-synthetic-001", correlation_id="correlation-synthetic-001",
        observed_at=datetime.now(timezone.utc), evidence_payload={"place_id": "synthetic-place-001", "rating": 4.2},
        import_batch_id=batch_id,
    )


@pytest.mark.asyncio
async def test_research_accepts_original_and_completed_duplicate_batches(conn):
    await prepare(conn)
    lead_id, original_batch = await lead(conn)
    duplicate = await duplicate_batch(conn, original_batch)
    original = evidence(original_batch).model_copy(update={"execution_id": "original-execution"})
    duplicate_item = evidence(duplicate).model_copy(update={"execution_id": "duplicate-execution"})
    first = await run_research(conn, lead_id=lead_id, evidence=original,
                               actor_identity="service:linkedin-import", idempotency_key="original-batch-key")
    second = await run_research(conn, lead_id=lead_id, evidence=duplicate_item,
                                actor_identity="service:linkedin-import", idempotency_key="duplicate-batch-key")
    replay = await run_research(conn, lead_id=lead_id, evidence=duplicate_item,
                                actor_identity="service:linkedin-import", idempotency_key="duplicate-batch-key")
    assert first["batch_id"] == str(original_batch)
    assert second["batch_id"] == str(duplicate) and replay["id"] == second["id"]
    assert replay["replay"] is True
    other_lead, other_batch = await lead(conn)
    with pytest.raises(HTTPException) as unrelated:
        await run_research(conn, lead_id=lead_id, evidence=evidence(other_batch).model_copy(update={"execution_id": "unrelated-execution"}),
                           actor_identity="service:linkedin-import", idempotency_key="unrelated-batch-key")
    assert unrelated.value.status_code == 409
    assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence WHERE linkedin_lead_id=$1", lead_id) == 2


def jwt_token(role):
    def encode(value):
        return base64.urlsafe_b64encode(value).decode().rstrip("=")
    claims = {"sub": str(uuid4()), "role": "authenticated", "aud": "authenticated", "iss": "test-issuer",
              "exp": int(time.time()) + 300, "app_metadata": {"project_roles": {"linkedin_sourcing": role}}}
    data = encode(b'{"alg":"HS256","typ":"JWT"}') + "." + encode(json.dumps(claims).encode())
    return data + "." + encode(hmac.digest(b"0123456789abcdef0123456789abcdef", data.encode(), hashlib.sha256))


@pytest.mark.asyncio
async def test_research_http_human_and_service_authentication(conn, monkeypatch):
    await prepare(conn)
    lead_id, batch_id = await lead(conn)
    item = evidence(batch_id).model_dump(mode="json")
    jwt_value = "0123456789abcdef" * 2
    monkeypatch.setenv("CRM_AUTH_JWT_SECRET", jwt_value)
    monkeypatch.setenv("CRM_AUTH_ISSUER", "test-issuer")
    monkeypatch.setenv("CRM_AUTH_ENABLED", "1")
    dedicated_token = "dedicated-" + "test-token"
    monkeypatch.setenv("CRM_LINKEDIN_IMPORT_TOKEN", dedicated_token)
    monkeypatch.setenv("CRM_INGEST_SECRET", "generic-test-token")
    from app.main import app
    from app.db import get_db
    async def database():
        yield conn
    app.dependency_overrides[get_db] = database
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            human = f"/v1/linkedin-sourcing/leads/{lead_id}/research-evidence"
            service = human + "/service"
            editor_headers = {"Authorization": "Bearer " + jwt_token("editor"), "Idempotency-Key": "http-editor-key"}
            response = await client.post(human, json=item, headers=editor_headers)
            assert response.status_code == 200
            assert response.json()["verification_status"] == "HYPOTHESIS"
            viewer_headers = {"Authorization": "Bearer " + jwt_token("viewer"), "Idempotency-Key": "http-viewer-key"}
            assert (await client.post(human, json=item, headers=viewer_headers)).status_code == 403
            assert (await client.post(human, json=item)).status_code == 401
            dedicated = {"X-LinkedIn-Import-Token": dedicated_token, "Idempotency-Key": "http-service-key"}
            assert (await client.post(service, json=item, headers=dedicated)).status_code == 200
            generic = {"X-LinkedIn-Import-Token": "generic-test-token", "Idempotency-Key": "http-generic-key"}
            assert (await client.post(service, json=item, headers=generic)).status_code == 401
            assert (await client.post(service, json=item, headers={"Idempotency-Key": "http-missing-key"})).status_code == 401
            assert (await client.get(human, headers={"Authorization": "Bearer " + jwt_token("viewer")})).status_code == 200
            assert (await client.get(human)).status_code == 401
            assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1
            assert await conn.fetchval("SELECT count(*) FROM linkedin_research_requests") == 2
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_research_evidence_persists_with_provenance_replay_and_no_verified_claim(conn):
    await prepare(conn)
    lead_id, batch_id = await lead(conn)
    item = evidence(batch_id)
    first = await run_research(conn, lead_id=lead_id, evidence=item,
                               actor_identity="service:linkedin-import", idempotency_key="research-first-key")
    replay = await run_research(conn, lead_id=lead_id, evidence=item,
                                actor_identity="service:linkedin-import", idempotency_key="research-first-key")
    assert first["replay"] is False and replay["replay"] is True
    assert first["id"] == replay["id"]
    assert first["verification_status"] == "HYPOTHESIS"
    row = await conn.fetchrow("SELECT * FROM linkedin_research_evidence WHERE id=$1", first["id"])
    assert row["provider"] == "QA_PLACES_MOCK" and row["model"] == "gemma-4-26b"
    assert row["import_batch_id"] == batch_id and row["signal_hash"] == "026a080ea29b1872"
    assert row["execution_id"] == "execution-synthetic-001"
    assert await conn.fetchval("SELECT count(*) FROM linkedin_research_requests") == 1
    with pytest.raises(HTTPException) as conflict:
        await run_research(conn, lead_id=lead_id, evidence=item.model_copy(update={"recommendation": "Changed"}),
                           actor_identity="service:linkedin-import", idempotency_key="research-first-key")
    assert conflict.value.status_code == 409
    with pytest.raises(HTTPException) as wrong_batch:
        await run_research(conn, lead_id=lead_id, evidence=evidence(uuid4()),
                           actor_identity="service:linkedin-import", idempotency_key="research-wrong-batch")
    assert wrong_batch.value.status_code == 409
    assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1


@pytest.mark.asyncio
async def test_research_concurrent_replay_and_atomic_failure(conn, cluster):
    await prepare(conn)
    lead_id, batch_id = await lead(conn)
    item = evidence(batch_id)
    second = await connect(cluster)
    try:
        first, second_result = await asyncio.gather(
            run_research(conn, lead_id=lead_id, evidence=item,
                         actor_identity="service:linkedin-import", idempotency_key="research-concurrent-key"),
            run_research(second, lead_id=lead_id, evidence=item,
                         actor_identity="service:linkedin-import", idempotency_key="research-concurrent-key"),
        )
        assert first["id"] == second_result["id"]
        assert sorted([first["replay"], second_result["replay"]]) == [False, True]
        third, fourth = await asyncio.gather(
            run_research(conn, lead_id=lead_id, evidence=item,
                         actor_identity="service:linkedin-import", idempotency_key="research-different-a"),
            run_research(second, lead_id=lead_id, evidence=item,
                         actor_identity="service:linkedin-import", idempotency_key="research-different-b"),
        )
        assert first["id"] == third["id"] == fourth["id"]
        assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1
        assert await conn.fetchval("SELECT count(*) FROM linkedin_research_requests") == 3
        changed = item.model_copy(update={"recommendation": "Conflicting hypothesis"})
        outcomes = await asyncio.gather(
            run_research(conn, lead_id=lead_id, evidence=changed,
                         actor_identity="service:linkedin-import", idempotency_key="research-conflict-a"),
            run_research(second, lead_id=lead_id, evidence=changed,
                         actor_identity="service:linkedin-import", idempotency_key="research-conflict-b"),
            return_exceptions=True,
        )
        assert all(isinstance(result, HTTPException) and result.status_code == 409 for result in outcomes)
        await conn.execute("DROP TABLE linkedin_research_requests")
        with pytest.raises(Exception):
            await run_research(conn, lead_id=lead_id, evidence=item,
                               actor_identity="service:linkedin-import", idempotency_key="research-atomic-failure")
        assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1
    finally:
        await second.close()


@pytest.mark.asyncio
async def test_research_grants_are_scoped_and_append_only(conn):
    await prepare(conn)
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_evidence','SELECT')") is True
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_evidence','INSERT')") is True
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_evidence','UPDATE')") is False
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_evidence','DELETE')") is False
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_requests','UPDATE')") is True
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_requests','DELETE')") is False


@pytest.mark.asyncio
async def test_research_grants_survive_generic_reconciliation(conn):
    await prepare(conn)
    await conn.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO lss_crm")
    privileges = runpy.run_path(str(PROXMOX / "services/infra-sistenovo-qa/lss/research_privileges.py"))["RESEARCH_PRIVILEGES"]
    await conn.execute(privileges)
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_evidence','UPDATE')") is False
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_evidence','DELETE')") is False
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_research_requests','DELETE')") is False
    assert await conn.fetchval("SELECT has_table_privilege('lss_crm','linkedin_leads','UPDATE')") is True


@pytest.mark.asyncio
async def test_research_rollback_waits_for_writer_and_preserves_evidence(conn, cluster):
    await prepare(conn)
    lead_id, batch_id = await lead(conn)
    await run_research(conn, lead_id=lead_id, evidence=evidence(batch_id),
                       actor_identity="service:linkedin-import", idempotency_key="research-rollback-writer")
    writer = await connect(cluster)
    monitor = await connect(cluster)
    rollback = None
    try:
        await writer.execute("BEGIN")
        await writer.execute("""INSERT INTO linkedin_research_requests(actor_identity,idempotency_key,request_hash)
            VALUES('rollback-writer','rollback-writer-key',repeat('a',64))""")
        rollback = asyncio.create_task(conn.execute(ROLLBACK31.read_text()))
        blocked = False
        for _ in range(50):
            if rollback.done():
                break
            blocked = await monitor.fetchval("""SELECT EXISTS(SELECT 1 FROM pg_stat_activity
                WHERE wait_event_type='Lock' AND query LIKE '%LOCK TABLE public.linkedin_research_evidence%')""")
            if blocked:
                break
            await asyncio.sleep(0.1)
        assert blocked and not rollback.done()
        await writer.execute("ROLLBACK")
        with pytest.raises(Exception):
            await rollback
        await conn.execute("ROLLBACK")
        assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1
    finally:
        if rollback is not None and not rollback.done():
            rollback.cancel()
        await writer.close()
        await monitor.close()


@pytest.mark.asyncio
async def test_research_snapshot_pre31_fallback_and_rollback_guard(conn):
    await prepare(conn)
    lead_id, batch_id = await lead(conn)
    from app.routers.v1.linkedin_leads import lead_snapshot
    await conn.execute("DROP TABLE linkedin_research_evidence; DROP TABLE linkedin_research_requests;")
    before = await lead_snapshot(lead_id, conn)
    assert before["research_evidence"] == []
    assert before["lead"]["id"] == lead_id
    await conn.execute(MIGRATION31.read_text())
    created = await run_research(conn, lead_id=lead_id, evidence=evidence(batch_id),
                                 actor_identity="human:editor", idempotency_key="research-snapshot-key")
    snapshot = await lead_snapshot(lead_id, conn)
    assert str(snapshot["research_evidence"][0]["id"]) == created["id"]
    assert snapshot["research_evidence"][0]["verification_status"] == "HYPOTHESIS"
    assert snapshot["lead"]["id"] == lead_id
    with pytest.raises(Exception):
        await conn.execute(ROLLBACK31.read_text())
    await conn.execute("ROLLBACK")
    assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1


def test_research_input_rejects_sensitive_payload_and_routes_require_identity():
    for payload in ({"profile_html": "not allowed"}, {"company": {"html": "nested"}},
                    {"types": [{"html": "nested"}]}, {"company": "<script>"}, {"url": "http://example.test"}):
        with pytest.raises(ValidationError):
            ResearchEvidence(evidence_id="places-001", signal_hash="026a080ea29b1872", execution_id="execution-1",
                             observed_at=datetime.now(timezone.utc), evidence_payload=payload)
    from app.main import app
    path = "/v1/linkedin-sourcing/leads/{lead_id}/research-evidence"
    service_path = path + "/service"
    for method in ("post", "get"):
        assert path in app.openapi()["paths"] and method in app.openapi()["paths"][path]
    assert "post" in app.openapi()["paths"][service_path]
    post = app.openapi()["paths"][path]["post"]
    assert any(parameter["name"] == "Idempotency-Key" and parameter["required"] for parameter in post["parameters"])
    for route in app.routes:
        if getattr(route, "path", None) == path and "POST" in route.methods:
            names = {dep.call.__name__ for dep in route.dependant.dependencies}
            assert "require_linkedin_editor" in names or "require_linkedin_import_token" in names
