import asyncio
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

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
    return imported["imported_ids"][0], imported["batch_id"]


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
async def test_research_evidence_persists_with_provenance_replay_and_no_verified_claim(conn):
    await prepare(conn)
    lead_id, batch_id = await lead(conn)
    first = await run_research(conn, lead_id=lead_id, evidence=evidence(batch_id),
                               actor_identity="service:linkedin-import", idempotency_key="research-first-key")
    replay = await run_research(conn, lead_id=lead_id, evidence=evidence(batch_id),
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
        await run_research(conn, lead_id=lead_id, evidence=evidence(batch_id).model_copy(update={"recommendation": "Changed"}),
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
    second = await connect(cluster)
    try:
        first, second_result = await asyncio.gather(
            run_research(conn, lead_id=lead_id, evidence=evidence(batch_id),
                         actor_identity="service:linkedin-import", idempotency_key="research-concurrent-key"),
            run_research(second, lead_id=lead_id, evidence=evidence(batch_id),
                         actor_identity="service:linkedin-import", idempotency_key="research-concurrent-key"),
        )
        assert first["id"] == second_result["id"]
        assert sorted([first["replay"], second_result["replay"]]) == [False, True]
        assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1
        await conn.execute("DROP TABLE linkedin_research_requests")
        with pytest.raises(Exception):
            await run_research(conn, lead_id=lead_id, evidence=evidence(batch_id),
                               actor_identity="service:linkedin-import", idempotency_key="research-atomic-failure")
        assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1
    finally:
@pytest.mark.asyncio
async def test_research_snapshot_pre31_fallback_and_rollback_guard(conn):
    await prepare(conn)
    lead_id, batch_id = await lead(conn)
    from app.routers.v1.linkedin_leads import lead_snapshot
    await conn.execute("DROP TABLE linkedin_research_evidence; DROP TABLE linkedin_research_requests;")
    before = await lead_snapshot(lead_id, conn)
    assert before["research_evidence"] == []
    await conn.execute(MIGRATION31.read_text())
    created = await run_research(conn, lead_id=lead_id, evidence=evidence(batch_id),
                                 actor_identity="human:editor", idempotency_key="research-snapshot-key")
    snapshot = await lead_snapshot(lead_id, conn)
    assert snapshot["research_evidence"][0]["id"] == created["id"]
    assert snapshot["research_evidence"][0]["verification_status"] == "HYPOTHESIS"
    with pytest.raises(Exception):
        await conn.execute(ROLLBACK31.read_text())
    await conn.execute("ROLLBACK")
    assert await conn.fetchval("SELECT count(*) FROM linkedin_research_evidence") == 1


def test_research_input_rejects_sensitive_payload_and_routes_require_identity():
    with pytest.raises(ValidationError):
        ResearchEvidence(evidence_id="places-001", signal_hash="026a080ea29b1872", execution_id="execution-1",
                         observed_at=datetime.now(timezone.utc), evidence_payload={"profile_html": "not allowed"})
    from app.main import app
    path = "/v1/linkedin-sourcing/leads/{lead_id}/research-evidence"
    for method in ("post", "get"):
        assert path in app.openapi()["paths"] and method in app.openapi()["paths"][path]
    post = app.openapi()["paths"][path]["post"]
    assert any(parameter["name"] == "Idempotency-Key" and parameter["required"] for parameter in post["parameters"])
    for route in app.routes:
        if getattr(route, "path", None) == path and "POST" in route.methods:
            names = {dep.call.__name__ for dep in route.dependant.dependencies}
            assert "require_linkedin_editor" in names or "require_linkedin_import_token" in names

        await second.close()
