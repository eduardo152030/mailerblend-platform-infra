from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID, uuid4

from asyncpg import Connection, UniqueViolationError
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.core.crm_access import CRMAccess, require_linkedin_editor
from app.db import get_db
from app.linkedin_integrity import record_event, transition_lifecycle

router = APIRouter(prefix="/v1/linkedin-sourcing/actions", tags=["linkedin-sourcing-actions"])


class ManualActionReport(BaseModel):
    linkedin_lead_id: UUID
    approval_id: UUID
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    idempotency_key: str = Field(min_length=8, max_length=128)
    correlation_id: UUID = Field(default_factory=uuid4)
    notes: str | None = Field(default=None, max_length=2000)


class Correction(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)
    idempotency_key: str = Field(min_length=8, max_length=128)
    correlation_id: UUID = Field(default_factory=uuid4)


@router.post("/user-reported")
async def report_manual_action(data: ManualActionReport,
                               conn: Connection = Depends(get_db),
                               access: CRMAccess = Depends(require_linkedin_editor)):
    """Record a human assertion, never independent provider verification."""
    existing = await conn.fetchrow(
        """SELECT e.* FROM linkedin_action_events e
           WHERE e.actor_id=$1 AND e.idempotency_key=$2
             AND NOT EXISTS (SELECT 1 FROM linkedin_action_events c WHERE c.supersedes_event_id=e.id)""",
        access.subject, data.idempotency_key)
    if existing:
        return dict(existing)
    try:
        async with conn.transaction():
            approval = await conn.fetchrow("SELECT * FROM linkedin_approvals WHERE id=$1 FOR UPDATE", data.approval_id)
            if not approval or approval["linkedin_lead_id"] != data.linkedin_lead_id:
                raise HTTPException(404, "Matching lead/approval not found")
            if approval["approved"] is not True or approval["action_state"] != "AWAITING_MANUAL_ACTION":
                raise HTTPException(409, "An approved draft awaiting manual action is required")
            event = await record_event(
                conn, lead_id=data.linkedin_lead_id, approval_id=data.approval_id,
                actor_id=access.subject, event_type="USER_REPORTED_SENT", source="USER_REPORTED",
                verification_status="UNVERIFIED", idempotency_key=data.idempotency_key,
                correlation_id=str(data.correlation_id), occurred_at=data.occurred_at,
                payload={"notes": data.notes, "final_digest": approval["final_digest"]})
            await transition_lifecycle(
                conn, lead_id=data.linkedin_lead_id, dimension="manual_action",
                new_state="USER_REPORTED_SENT", authority="SYSTEM")
            return dict(event)
    except UniqueViolationError:
        existing = await conn.fetchrow(
            """SELECT * FROM linkedin_action_events e
               WHERE approval_id=$1 AND event_type='USER_REPORTED_SENT'
                 AND NOT EXISTS (SELECT 1 FROM linkedin_action_events c WHERE c.supersedes_event_id=e.id)""",
            data.approval_id)
        if existing:
            return dict(existing)
        raise


@router.post("/{event_id}/corrections")
async def correct_event(event_id: UUID, data: Correction,
                        conn: Connection = Depends(get_db),
                        access: CRMAccess = Depends(require_linkedin_editor)):
    existing = await conn.fetchrow(
        "SELECT * FROM linkedin_action_events WHERE actor_id=$1 AND idempotency_key=$2",
        access.subject, data.idempotency_key)
    if existing:
        return dict(existing)
    async with conn.transaction():
        original = await conn.fetchrow("SELECT * FROM linkedin_action_events WHERE id=$1 FOR UPDATE", event_id)
        if not original:
            raise HTTPException(404, "Event not found")
        already = await conn.fetchval(
            "SELECT EXISTS (SELECT 1 FROM linkedin_action_events WHERE supersedes_event_id=$1)", event_id)
        if already:
            raise HTTPException(409, "Event already corrected")
        if original["event_type"] == "USER_REPORTED_SENT":
            # A corrected false report returns the lead to AWAITING_MANUAL_ACTION
            # unless a later active send, acceptance or verified send already exists.
            progressed = await conn.fetchval("""
                SELECT EXISTS (
                    SELECT 1 FROM linkedin_action_events later
                    WHERE later.linkedin_lead_id=$1 AND later.recorded_at >= $2
                      AND (later.event_type IN ('ACCEPTED', 'REPLIED', 'EXTERNALLY_VERIFIED_SENT')
                           OR (later.event_type = 'USER_REPORTED_SENT' AND later.id <> $3))
                      AND NOT EXISTS (SELECT 1 FROM linkedin_action_events c WHERE c.supersedes_event_id=later.id)
                )""", original["linkedin_lead_id"], original["recorded_at"], original["id"])
            if not progressed:
                await conn.execute("""
                    UPDATE linkedin_lead_lifecycle
                    SET manual_action_status='AWAITING_MANUAL_ACTION', version=version+1, updated_at=NOW()
                    WHERE linkedin_lead_id=$1 AND manual_action_status='USER_REPORTED_SENT'""",
                    original["linkedin_lead_id"])
        event = await record_event(
            conn, lead_id=original["linkedin_lead_id"], approval_id=original["approval_id"],
            actor_id=access.subject, event_type="CORRECTION", source="USER_REPORTED",
            verification_status="UNVERIFIED", idempotency_key=data.idempotency_key,
            correlation_id=str(data.correlation_id), supersedes_event_id=event_id,
            payload={"reason": data.reason, "corrects_event_type": original["event_type"]})
        return dict(event)
