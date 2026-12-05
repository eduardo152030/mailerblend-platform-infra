"""Atomic persistence of research evidence and explicitly unverified recommendations."""
from datetime import datetime
import hashlib
import json
from typing import Any
from uuid import UUID

from asyncpg import Connection
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator


class ResearchPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")
    place_id: str | None = Field(default=None, max_length=160)
    rating: float | None = Field(default=None, ge=0, le=5, allow_inf_nan=False)
    user_ratings_total: int | None = Field(default=None, ge=0, le=10000000)
    company: str | None = Field(default=None, max_length=255)
    types: list[str] | None = Field(default=None, max_length=10)
    formatted_address: str | None = Field(default=None, max_length=500)
    url: str | None = Field(default=None, max_length=500)

    @field_validator("company", "formatted_address")
    @classmethod
    def no_markup(cls, value):
        if value is not None and any(char in value for char in "<>\x00"):
            raise ValueError("Markup or control characters are not allowed")
        return value

    @field_validator("types")
    @classmethod
    def bounded_types(cls, value):
        if value is not None and any(not item or len(item) > 40 or not item.replace("_", "").isalnum() for item in value):
            raise ValueError("Invalid evidence type")
        return value

    @field_validator("url")
    @classmethod
    def https_only(cls, value):
        if value is not None:
            from urllib.parse import urlsplit
            parsed = urlsplit(value)
            if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError("Evidence URL must be HTTPS without credentials")
        return value


class ResearchEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_type: str = "PLACES"
    evidence_id: str = Field(min_length=1, max_length=160)
    signal_hash: str = Field(pattern=r"^[a-f0-9]{16,64}$")
    provider: str | None = Field(default=None, max_length=100)
    model: str | None = Field(default=None, max_length=100)
    prompt_version: str | None = Field(default=None, max_length=100)
    schema_version: str | None = Field(default=None, max_length=100)
    recommendation: str | None = Field(default=None, max_length=4000)
    qualification_hypothesis: str | None = Field(default=None, max_length=100)
    execution_id: str = Field(min_length=1, max_length=128)
    correlation_id: str | None = Field(default=None, max_length=128)
    observed_at: datetime
    evidence_payload: ResearchPayload = Field(default_factory=ResearchPayload)
    import_batch_id: UUID | None = None

    @field_validator("evidence_type")
    @classmethod
    def only_places(cls, value):
        if value != "PLACES":
            raise ValueError("Only PLACES evidence is supported")
        return value

    @field_validator("observed_at")
    @classmethod
    def aware_time(cls, value):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must be timezone-aware")
        return value

def stable_hash(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


def payload_json(value):
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, sort_keys=True)

async def run_research(conn: Connection, *, lead_id: UUID, evidence: ResearchEvidence,
                       actor_identity: str, idempotency_key: str) -> dict[str, Any]:
    request_hash = stable_hash({"lead_id": str(lead_id), "evidence": evidence.model_dump(mode="json")})
    async with conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext($1))", actor_identity + ":" + idempotency_key)
        existing = await conn.fetchrow("SELECT * FROM linkedin_research_requests WHERE actor_identity=$1 AND idempotency_key=$2",
                                       actor_identity, idempotency_key)
        if existing:
            if existing["request_hash"] != request_hash or existing["status"] != "COMPLETED":
                raise HTTPException(409, "Idempotency key belongs to a different or incomplete research request")
            return {**json.loads(existing["response"]), "replay": True}
        lead = await conn.fetchrow("SELECT id,created_import_batch_id FROM linkedin_leads WHERE id=$1", lead_id)
        if not lead:
            raise HTTPException(404, "Lead not found")
        batch_id = evidence.import_batch_id or lead["created_import_batch_id"]
        if evidence.import_batch_id:
            membership = await conn.fetchval("""SELECT b.id FROM linkedin_import_batches b
                JOIN linkedin_import_items i ON i.batch_id=b.id
                WHERE b.id=$1 AND i.linkedin_lead_id=$2 AND b.status='COMPLETED'""",
                evidence.import_batch_id, lead_id)
            if membership != evidence.import_batch_id:
                raise HTTPException(409, "Evidence batch is not a completed audited batch for the lead")
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext($1))",
                           f"evidence:{lead_id}:{evidence.evidence_id}:{evidence.execution_id}")
        request_id = await conn.fetchval("""INSERT INTO linkedin_research_requests(
            actor_identity,idempotency_key,request_hash) VALUES($1,$2,$3) RETURNING id""",
            actor_identity, idempotency_key, request_hash)
        payload = evidence.model_dump(mode="json")
        evidence_hash = stable_hash(payload)
        current = await conn.fetchrow("""SELECT * FROM linkedin_research_evidence
            WHERE linkedin_lead_id=$1 AND evidence_id=$2 AND execution_id=$3""",
            lead_id, evidence.evidence_id, evidence.execution_id)
        if current and current["source_payload_hash"] != evidence_hash:
            raise HTTPException(409, "Existing research evidence differs; create a new execution instead")
        if current:
            evidence_id = current["id"]
        else:
            evidence_id = await conn.fetchval("""INSERT INTO linkedin_research_evidence(
                linkedin_lead_id,import_batch_id,evidence_type,evidence_id,signal_hash,provider,model,
                prompt_version,schema_version,recommendation,qualification_hypothesis,verification_status,
                execution_id,correlation_id,observed_at,evidence_payload,source_payload_hash
            ) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,'HYPOTHESIS',$12,$13,$14,$15::jsonb,$16) RETURNING id""",
                lead_id, batch_id, evidence.evidence_type, evidence.evidence_id, evidence.signal_hash,
                evidence.provider, evidence.model, evidence.prompt_version, evidence.schema_version,
                evidence.recommendation, evidence.qualification_hypothesis, evidence.execution_id,
                evidence.correlation_id or evidence.execution_id, evidence.observed_at,
                payload_json(evidence.evidence_payload), evidence_hash)
        response = {"id": str(evidence_id), "lead_id": str(lead_id), "batch_id": str(batch_id) if batch_id else None,
                    "execution_id": evidence.execution_id, "verification_status": "HYPOTHESIS", "replay": False}
        await conn.execute("""UPDATE linkedin_research_requests SET response=$2::jsonb,status='COMPLETED',completed_at=NOW()
            WHERE id=$1""", request_id, json.dumps(response))
        return response
