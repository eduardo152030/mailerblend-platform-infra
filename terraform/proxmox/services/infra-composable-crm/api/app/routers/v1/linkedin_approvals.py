from __future__ import annotations

from typing import Optional, Dict, Any, List, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, HTTPException
from asyncpg import Connection
from pydantic import BaseModel, Field

from app.core.crm_access import CRMAccess, require_linkedin_editor
from app.db import get_db
from app.linkedin_integrity import content_digest, record_event, transition_lifecycle

router = APIRouter(prefix="/v1/linkedin-sourcing/approvals", tags=["linkedin-sourcing-approvals"])


class ApprovalRequest(BaseModel):
    linkedin_lead_id: UUID
    draft_message: str = Field(min_length=1, max_length=4000)
    ai_rationale: str | None = Field(default=None, max_length=4000)
    action_type: Literal["INVITE", "MESSAGE"] = "INVITE"


class ApprovalDecision(BaseModel):
    expected_draft_digest: str = Field(pattern="^[0-9a-f]{64}$")
    angle: str | None = None
    approved_by: str | None = None  # Legacy input only; never trusted.
    final_message: str | None = Field(default=None, max_length=4000)
    human_note: str | None = None
    pain_assessment: str | None = None


def _clamp_limit(limit: int) -> int:
    if limit < 1:
        return 1
    if limit > 200:
        return 200
    return limit


@router.post("")
async def create_approval(
    data: ApprovalRequest,
    conn: Connection = Depends(get_db),
    access: CRMAccess = Depends(require_linkedin_editor),
) -> Dict[str, Any]:
    """Create a reviewable draft; proposal is not approval or delivery."""
    async with conn.transaction():
        lead = await conn.fetchrow("SELECT id,status FROM linkedin_leads WHERE id=$1", data.linkedin_lead_id)
        if not lead:
            raise HTTPException(404, "Lead not found")
        if lead["status"] == "ARCHIVED":
            raise HTTPException(409, "Archived lead cannot receive a new draft")
        await conn.execute("INSERT INTO linkedin_lead_lifecycle(linkedin_lead_id) VALUES($1) ON CONFLICT DO NOTHING", data.linkedin_lead_id)
        lifecycle = await conn.fetchrow(
            "SELECT relationship_status FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1 FOR UPDATE",
            data.linkedin_lead_id,
        )
        if data.action_type == "MESSAGE" and lifecycle["relationship_status"] not in {"ACCEPTED", "REPLIED"}:
            raise HTTPException(409, "Message drafts require an accepted relationship")
        if data.action_type == "INVITE" and lifecycle["relationship_status"] != "NONE":
            raise HTTPException(409, "Invitation drafts require an unconnected relationship")
        new_id = await conn.fetchval(
            """INSERT INTO linkedin_approvals (
                linkedin_lead_id,draft_message,ai_rationale,action_type,action_state,
                draft_version,draft_digest,created_at
            ) VALUES($1,$2,$3,$4,'PENDING_REVIEW',1,$5,NOW()) RETURNING id""",
            data.linkedin_lead_id, data.draft_message, data.ai_rationale,
            data.action_type, content_digest(data.draft_message),
        )
        await record_event(
            conn, lead_id=data.linkedin_lead_id, actor_id=access.subject, event_type="PROPOSED",
            source="HUMAN", verification_status="NOT_APPLICABLE", approval_id=new_id,
            idempotency_key=f"approval:{new_id}:proposed:v1", payload={"action_type": data.action_type},
        )
        return dict(await conn.fetchrow("SELECT * FROM linkedin_approvals WHERE id=$1", new_id))


@router.get("")
async def list_approvals(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    pending_only: bool = Query(True),
    lead_id: Optional[str] = Query(None),
    conn: Connection = Depends(get_db),
) -> Dict[str, Any]:
    """
    Listar approvals.
    
    Filtros:
    - pending_only: Solo mostrar pendientes (approved IS NULL)
    - lead_id: Filtrar por lead específico
    """
    limit = _clamp_limit(limit)
    
    where: List[str] = []
    args: List[Any] = []
    i = 1
    
    if pending_only:
        where.append("approved IS NULL")
    
    if lead_id:
        where.append(f"linkedin_lead_id = ${i}")
        args.append(UUID(lead_id))
        i += 1
    
    where_sql = ("WHERE " + " AND ".join(where)) if where else ""
    
    rows = await conn.fetch(
        f"""
        SELECT *
        FROM linkedin_approvals
        {where_sql}
        ORDER BY created_at DESC
        LIMIT ${i} OFFSET ${i+1}
        """,
        *args,
        limit,
        offset
    )
    
    total = await conn.fetchval(
        f"SELECT count(*)::int FROM linkedin_approvals {where_sql}",
        *args
    )
    
    items = [dict(r) for r in rows]
    return {
        "items": items,
        "limit": limit,
        "offset": offset,
        "count": len(items),
        "total": int(total or 0)
    }


@router.get("/{approval_id}")
async def get_approval(
    approval_id: UUID,
    conn: Connection = Depends(get_db),
) -> Dict[str, Any]:
    """Obtener detalle de una approval"""
    row = await conn.fetchrow(
        "SELECT * FROM linkedin_approvals WHERE id = $1",
        approval_id
    )
    if not row:
        raise HTTPException(status_code=404, detail="Approval not found")
    return dict(row)


@router.post("/{approval_id}/approve")
async def approve_draft(
    approval_id: UUID,
    data: ApprovalDecision,
    conn: Connection = Depends(get_db),
    access: CRMAccess = Depends(require_linkedin_editor),
) -> Dict[str, Any]:
    """Atomically approve exact content for a later human manual action."""
    async with conn.transaction():
        approval = await conn.fetchrow("SELECT * FROM linkedin_approvals WHERE id=$1 FOR UPDATE", approval_id)
        if not approval:
            raise HTTPException(404, "Approval not found")
        if approval["approved"] is not None:
            raise HTTPException(409, "Approval already processed")
        if approval["draft_digest"] != data.expected_draft_digest:
            raise HTTPException(409, "Stale draft content")
        final_message = data.final_message if data.final_message is not None else approval["draft_message"]
        if not final_message.strip():
            raise HTTPException(400, "Final message cannot be empty")
        await conn.execute(
            """UPDATE linkedin_approvals SET approved=TRUE, final_message=$1,
                final_digest=$2, angle=$3, pain_assessment=$4, human_note=$5,
                approved_at=NOW(), approved_by=$6, approved_by_uuid=$7,
                action_state='AWAITING_MANUAL_ACTION' WHERE id=$8""",
            final_message, content_digest(final_message), data.angle, data.pain_assessment,
            data.human_note, str(access.subject), access.subject, approval_id,
        )
        await transition_lifecycle(conn, lead_id=approval["linkedin_lead_id"], dimension="manual_action",
                                   new_state="AWAITING_MANUAL_ACTION", authority="SYSTEM")
        await record_event(conn, lead_id=approval["linkedin_lead_id"], actor_id=access.subject,
            event_type="APPROVED", source="HUMAN", verification_status="NOT_APPLICABLE",
            approval_id=approval_id, idempotency_key=f"approval:{approval_id}:approved",
            payload={"final_digest": content_digest(final_message)})
        await record_event(conn, lead_id=approval["linkedin_lead_id"], actor_id=access.subject,
            event_type="AWAITING_MANUAL_ACTION", source="HUMAN", verification_status="NOT_APPLICABLE",
            approval_id=approval_id, idempotency_key=f"approval:{approval_id}:awaiting-manual")
        return dict(await conn.fetchrow("SELECT * FROM linkedin_approvals WHERE id=$1", approval_id))


@router.post("/{approval_id}/reject")
async def reject_draft(
    approval_id: UUID,
    data: ApprovalDecision,
    conn: Connection = Depends(get_db),
    access: CRMAccess = Depends(require_linkedin_editor),
) -> Dict[str, Any]:
    """Reject exact content without delivery or manual-action transition."""
    async with conn.transaction():
        approval = await conn.fetchrow("SELECT * FROM linkedin_approvals WHERE id=$1 FOR UPDATE", approval_id)
        if not approval:
            raise HTTPException(404, "Approval not found")
        if approval["approved"] is not None:
            raise HTTPException(409, "Approval already processed")
        if approval["draft_digest"] != data.expected_draft_digest:
            raise HTTPException(409, "Stale draft content")
        final_digest = content_digest(data.final_message) if data.final_message else None
        await conn.execute(
            """UPDATE linkedin_approvals SET approved=FALSE, final_digest=$1,
                angle=$2, pain_assessment=$3, human_note=$4, approved_at=NOW(),
                approved_by=$5, approved_by_uuid=$6, action_state='REJECTED' WHERE id=$7""",
            final_digest, data.angle, data.pain_assessment, data.human_note,
            str(access.subject), access.subject, approval_id,
        )
        await record_event(conn, lead_id=approval["linkedin_lead_id"], actor_id=access.subject,
            event_type="REJECTED", source="HUMAN", verification_status="NOT_APPLICABLE",
            approval_id=approval_id, idempotency_key=f"approval:{approval_id}:rejected")
        return dict(await conn.fetchrow("SELECT * FROM linkedin_approvals WHERE id=$1", approval_id))


@router.get("/stats/feedback")
async def get_approval_feedback_stats(
    days: int = Query(30, ge=1, le=365),
    conn: Connection = Depends(get_db),
) -> Dict[str, Any]:
    """
    Estadísticas de feedback de approvals.
    Útil para mejorar la generación de drafts de la IA.
    """
    
    
    # Total approvals
    total = await conn.fetchval(
        "SELECT count(*)::int FROM linkedin_approvals WHERE created_at >= NOW() - $1::int * INTERVAL '1 day'", days
    )
    
    # Approved vs rejected
    approved = await conn.fetchval(
        "SELECT count(*)::int FROM linkedin_approvals WHERE approved = TRUE AND created_at >= NOW() - $1::int * INTERVAL '1 day'", days
    )
    rejected = await conn.fetchval(
        "SELECT count(*)::int FROM linkedin_approvals WHERE approved = FALSE AND created_at >= NOW() - $1::int * INTERVAL '1 day'", days
    )
    
    # By angle
    angle_stats = await conn.fetch(
        """
        SELECT angle, count(*)::int as count
        FROM linkedin_approvals
        WHERE created_at >= NOW() - $1::int * INTERVAL '1 day' AND angle IS NOT NULL
        GROUP BY angle
        """, days
    )
    
    # By pain_assessment
    pain_stats = await conn.fetch(
        """
        SELECT pain_assessment, count(*)::int as count
        FROM linkedin_approvals
        WHERE created_at >= NOW() - $1::int * INTERVAL '1 day' AND pain_assessment IS NOT NULL
        GROUP BY pain_assessment
        """, days
    )
    
    by_angle = {row["angle"]: row["count"] for row in angle_stats}
    by_pain = {row["pain_assessment"]: row["count"] for row in pain_stats}
    
    approval_rate = (approved / total * 100) if total > 0 else 0.0
    
    return {
        "total_approvals": int(total or 0),
        "approved": int(approved or 0),
        "rejected": int(rejected or 0),
        "approval_rate": round(approval_rate, 2),
        "by_angle": by_angle,
        "by_pain": by_pain
    }