from __future__ import annotations

from uuid import UUID

from asyncpg import Connection
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.core.crm_access import CRMAccess, require_linkedin_editor
from app.db import get_db
from app.linkedin_integrity import record_event, transition_lifecycle

router = APIRouter(prefix="/v1/linkedin-sourcing/lifecycle", tags=["linkedin-sourcing-lifecycle"])


class TransitionRequest(BaseModel):
    dimension: str
    new_state: str
    expected_version: int = Field(ge=1)
    idempotency_key: str = Field(min_length=8, max_length=128)

    @field_validator("dimension")
    @classmethod
    def human_dimension(cls, value):
        if value not in {"relationship", "qualification"}:
            raise ValueError("Only relationship and qualification have human transition authority")
        return value


@router.get("/{lead_id}")
async def get_lifecycle(lead_id: UUID, conn: Connection = Depends(get_db)):
    row = await conn.fetchrow("SELECT * FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id)
    if not row:
        raise HTTPException(404, "Lifecycle not found")
    return dict(row)


@router.post("/{lead_id}/transitions")
async def transition(lead_id: UUID, data: TransitionRequest,
                     conn: Connection = Depends(get_db),
                     access: CRMAccess = Depends(require_linkedin_editor)):
    existing = await conn.fetchrow(
        "SELECT payload->>'dimension' AS dimension FROM linkedin_action_events WHERE actor_id=$1 AND idempotency_key=$2",
        access.subject, data.idempotency_key)
    if existing:
        if existing["dimension"] != data.dimension:
            raise HTTPException(409, "Idempotency key belongs to another lifecycle dimension")
        current = await conn.fetchrow("SELECT * FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1", lead_id)
        return dict(current)
    async with conn.transaction():
        row = await transition_lifecycle(
            conn, lead_id=lead_id, dimension=data.dimension, new_state=data.new_state,
            authority="HUMAN", expected_version=data.expected_version)
        await record_event(
            conn, lead_id=lead_id, actor_id=access.subject, event_type=data.new_state,
            source="HUMAN", verification_status="NOT_APPLICABLE",
            idempotency_key=data.idempotency_key, payload={"dimension": data.dimension})
        return dict(row)
