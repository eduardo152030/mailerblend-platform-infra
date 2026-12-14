"""Wave 1 lifecycle and append-only commercial action primitives."""
import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import HTTPException

LIFECYCLE = {
    "research": ("research_status", {
        "RESEARCH_REQUIRED": {"RESEARCHING"}, "RESEARCHING": {"RESEARCHED", "RESEARCH_FAILED"},
        "RESEARCH_FAILED": {"RESEARCHING"}, "RESEARCHED": set(),
    }, {"SYSTEM"}),
    "manual_action": ("manual_action_status", {
        "NOT_READY": {"AWAITING_MANUAL_ACTION"},
        "AWAITING_MANUAL_ACTION": {"USER_REPORTED_SENT", "EXTERNALLY_VERIFIED_SENT"},
        "USER_REPORTED_SENT": {"EXTERNALLY_VERIFIED_SENT"}, "EXTERNALLY_VERIFIED_SENT": set(),
    }, {"SYSTEM", "AUTHORIZED_PROVIDER"}),
    "relationship": ("relationship_status", {
        "NONE": {"ACCEPTED"}, "ACCEPTED": {"REPLIED"}, "REPLIED": set(),
    }, {"HUMAN", "AUTHORIZED_PROVIDER"}),
    "qualification": ("qualification_status", {
        "UNQUALIFIED": {"QUALIFIED", "DISQUALIFIED"}, "QUALIFIED": {"DISQUALIFIED"},
        "DISQUALIFIED": {"UNQUALIFIED"},
    }, {"HUMAN"}),
    "meeting": ("meeting_status", {
        "NONE": {"BOOKED"}, "BOOKED": {"CANCELLED"}, "CANCELLED": {"BOOKED"},
    }, {"AUTHORIZED_PROVIDER"}),
    "opportunity": ("opportunity_status", {
        "NONE": {"CONVERTED"}, "CONVERTED": {"CLOSED"}, "CLOSED": set(),
    }, {"SYSTEM"}),
}
EVENTS = {
    "PROPOSED", "APPROVED", "REJECTED", "AWAITING_MANUAL_ACTION", "USER_REPORTED_SENT",
    "EXTERNALLY_VERIFIED_SENT", "ACCEPTED", "REPLIED", "QUALIFIED", "DISQUALIFIED",
    "MEETING_BOOKED", "CONVERTED", "CLOSED", "CORRECTION",
}
SOURCES = {"AI", "HUMAN", "USER_REPORTED", "AUTHORIZED_PROVIDER", "SYSTEM_MIGRATION"}
VERIFICATION = {"UNVERIFIED", "VERIFIED", "NOT_APPLICABLE"}


def content_digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


async def record_event(conn, *, lead_id: UUID, actor_id: UUID, event_type: str,
                       source: str, verification_status: str, idempotency_key: str,
                       approval_id: UUID | None = None, correlation_id: str | None = None,
                       occurred_at: datetime | None = None, payload: dict | None = None,
                       supersedes_event_id: UUID | None = None):
    if event_type not in EVENTS or source not in SOURCES or verification_status not in VERIFICATION:
        raise HTTPException(400, "Invalid action provenance")
    if source == "USER_REPORTED" and verification_status != "UNVERIFIED":
        raise HTTPException(400, "A user report cannot be independently verified")
    if source == "AUTHORIZED_PROVIDER" and verification_status != "VERIFIED":
        raise HTTPException(400, "Provider events require authorized verified evidence")
    if source != "AUTHORIZED_PROVIDER" and verification_status == "VERIFIED":
        raise HTTPException(400, "Verification requires an authorized evidence source")
    return await conn.fetchrow(
        """INSERT INTO linkedin_action_events (
            linkedin_lead_id, approval_id, actor_id, event_type, occurred_at,
            source, verification_status, correlation_id, idempotency_key, payload, supersedes_event_id
        ) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10::text::jsonb,$11) RETURNING *""",
        lead_id, approval_id, actor_id, event_type, occurred_at or datetime.now(timezone.utc),
        source, verification_status, correlation_id or str(uuid4()), idempotency_key,
        json.dumps(payload or {}, separators=(",", ":")), supersedes_event_id,
    )


async def transition_lifecycle(conn, *, lead_id: UUID, dimension: str, new_state: str,
                               authority: str, expected_version: int | None = None):
    if dimension not in LIFECYCLE:
        raise HTTPException(400, "Unsupported lifecycle dimension")
    column, transitions, authorities = LIFECYCLE[dimension]
    if authority not in authorities:
        raise HTTPException(403, "Transition authority forbidden")
    if dimension == "manual_action" and new_state == "EXTERNALLY_VERIFIED_SENT" and authority != "AUTHORIZED_PROVIDER":
        raise HTTPException(403, "External verification requires authorized provider evidence")
    if dimension == "manual_action" and authority == "AUTHORIZED_PROVIDER" and new_state != "EXTERNALLY_VERIFIED_SENT":
        raise HTTPException(403, "Provider evidence cannot create a manual-action approval")
    row = await conn.fetchrow(
        "SELECT * FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1 FOR UPDATE", lead_id)
    if not row:
        raise HTTPException(404, "Lifecycle not found")
    if expected_version is not None and row["version"] != expected_version:
        raise HTTPException(409, "Stale lifecycle version")
    if new_state not in transitions[row[column]]:
        raise HTTPException(409, f"Invalid {dimension} transition {row[column]} -> {new_state}")
    if dimension == "relationship" and new_state == "ACCEPTED":
        await require_pilot_invitation(conn, lead_id)
    if dimension == "qualification" and new_state == "QUALIFIED" and row["relationship_status"] != "REPLIED":
        raise HTTPException(409, "Qualification requires a replied relationship")
    if dimension == "meeting" and new_state == "BOOKED" and row["qualification_status"] != "QUALIFIED":
        raise HTTPException(409, "Meeting booking requires qualification")
    if dimension == "opportunity" and new_state == "CONVERTED" and (
        row["qualification_status"] != "QUALIFIED" or row["meeting_status"] != "BOOKED"
    ):
        raise HTTPException(409, "Conversion requires qualification and a booked meeting")
    return await conn.fetchrow(
        f"""UPDATE linkedin_lead_lifecycle SET {column}=$2, version=version+1, updated_at=NOW()
            WHERE linkedin_lead_id=$1 RETURNING *""", lead_id, new_state)


async def require_pilot_invitation(conn, lead_id: UUID):
    # Manual pilot only. A corrected report cannot unlock an acceptance.
    blocked = await conn.fetchval("""
        SELECT EXISTS (
            SELECT FROM linkedin_leads l
            JOIN linkedin_import_batches b ON b.id=l.created_import_batch_id
            WHERE l.id=$1 AND b.idempotency_key='pilot416-'||l.pack_candidate
            AND NOT EXISTS (
                SELECT FROM linkedin_action_events e
                JOIN linkedin_approvals p ON p.id=e.approval_id
                WHERE e.linkedin_lead_id=l.id AND p.linkedin_lead_id=l.id
                AND p.action_type='INVITE' AND p.approved IS TRUE
                AND e.event_type='USER_REPORTED_SENT' AND e.source='USER_REPORTED'
                AND NOT EXISTS (SELECT FROM linkedin_action_events c
                                WHERE c.supersedes_event_id=e.id)
            ))""", lead_id)
    if blocked:
        raise HTTPException(409, "Report the actual invitation before confirming acceptance")
