"""Authenticated human and service research evidence endpoints."""
from typing import Any
from uuid import UUID

from asyncpg import Connection
from fastapi import APIRouter, Depends, Header

from app.core.crm_access import CRMAccess, require_linkedin_editor
from app.db import get_db
from app.linkedin_research import ResearchEvidence, run_research
from app.routers.v1.linkedin_leads import require_linkedin_import_token

router = APIRouter(prefix="/v1/linkedin-sourcing/leads", tags=["linkedin-research"])
service_router = APIRouter(prefix=router.prefix, tags=["linkedin-research-service"])


@router.post("/{lead_id}/research-evidence")
async def create_research_evidence(
    lead_id: UUID,
    evidence: ResearchEvidence,
    conn: Connection = Depends(get_db),
    access: CRMAccess = Depends(require_linkedin_editor),
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=128),
) -> dict[str, Any]:
    return await run_research(conn, lead_id=lead_id, evidence=evidence,
                              actor_identity=f"human:{access.subject}", idempotency_key=idempotency_key)


@service_router.post("/{lead_id}/research-evidence/service")
async def create_research_evidence_service(
    lead_id: UUID,
    evidence: ResearchEvidence,
    conn: Connection = Depends(get_db),
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=128),
    _token: None = Depends(require_linkedin_import_token),
) -> dict[str, Any]:
    return await run_research(conn, lead_id=lead_id, evidence=evidence,
                              actor_identity="service:linkedin-import", idempotency_key=idempotency_key)


@router.get("/{lead_id}/research-evidence")
async def list_research_evidence(lead_id: UUID, conn: Connection = Depends(get_db)) -> dict[str, Any]:
    rows = await conn.fetch("""SELECT id,evidence_type,evidence_id,signal_hash,provider,model,prompt_version,
        schema_version,recommendation,qualification_hypothesis,verification_status,execution_id,correlation_id,
        observed_at,evidence_payload,created_at,import_batch_id
        FROM linkedin_research_evidence WHERE linkedin_lead_id=$1 ORDER BY created_at DESC""", lead_id)
    return {"items": [dict(row) for row in rows], "count": len(rows)}
