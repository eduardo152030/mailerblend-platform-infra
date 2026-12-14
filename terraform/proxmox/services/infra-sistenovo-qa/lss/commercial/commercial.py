"""QA-only service contract. Human decisions stay on the authenticated CRM UI."""
import os
from typing import Literal
from uuid import UUID, uuid5, NAMESPACE_URL

from fastapi import APIRouter, Depends, HTTPException

from app.db import get_db
from app.linkedin_integrity import content_digest, record_event
from app.main import app
from app.routers.v1.linkedin_leads import require_linkedin_import_token
from app.routers.v1.linkedin_rate_limits import get_current_status

if os.getenv("CRM_ATTRIBUTION_SCOPE") != "lss-integrated-qa":
    raise RuntimeError("QA only")

router = APIRouter(prefix="/v1/linkedin-sourcing/service",
                   dependencies=[Depends(require_linkedin_import_token)])
Pack = Literal["GUARDIAN", "MOTOR", "FORTALEZA"]
ACTOR = uuid5(NAMESPACE_URL, "urn:lss:ct637:proposal")


@router.get("/limits")
async def limits(db=Depends(get_db)):
    return await get_current_status(db)


@router.get("/context/{pack}")
async def context(pack: Pack, db=Depends(get_db)):
    row = await db.fetchrow("""
        SELECT q.query,k.title FROM linkedin_queries_kb q
        JOIN linkedin_knowledge_base k ON k.target_pack=q.pack
        WHERE q.pack=$1 AND q.is_active AND k.is_active
        AND q.meta->>'source'='lss-synthetic-v1'
        ORDER BY q.priority DESC,k.priority DESC,q.id,k.id LIMIT 1""", pack)
    if not row:
        raise HTTPException(409, "Missing QA query or knowledge")
    return dict(row, pack=pack)


@router.get("/people/{pack}")
async def people(pack: Pack, query: str, db=Depends(get_db)):
    """Read the pre-existing QA person only. Never infer a person from a business."""
    expected = await context(pack, db)
    if query != expected["query"]:
        raise HTTPException(409, "Stale pack query")
    rows = await db.fetch("""
        SELECT l.id,l.full_name,l.company,l.linkedin_url,l.pack_candidate AS pack
        FROM linkedin_leads l
        WHERE l.pack_candidate=$1 AND l.status='NEW'
          AND l.linkedin_url='https://www.linkedin.com/in/lss-research-synthetic-'||lower($1)
          AND l.full_name='LSS Research '||$1 AND length(trim(l.company))>0
        LIMIT 2""", pack)
    if len(rows) != 1:
        raise HTTPException(409, "Missing or ambiguous QA person")
    return dict(rows[0], source="SYNTHETIC", query=query)


@router.get("/lead/{lead_id}")
async def lead(lead_id: UUID, db=Depends(get_db)):
    row = await db.fetchrow("""
        SELECT l.id,l.full_name,l.company,l.pack_candidate AS pack,l.lead_score,
               s.relationship_status,s.manual_action_status,
               EXISTS(SELECT 1 FROM linkedin_action_events a
                      WHERE a.linkedin_lead_id=l.id AND a.event_type='ACCEPTED'
                      AND a.source IN ('HUMAN','AUTHORIZED_PROVIDER')
                      AND NOT EXISTS (SELECT FROM linkedin_action_events c
                                      WHERE c.supersedes_event_id=a.id)) AS acceptance,
               EXISTS(SELECT 1 FROM linkedin_approvals p WHERE p.linkedin_lead_id=l.id
                      AND p.action_type='MESSAGE') AS already_reviewed
        FROM linkedin_leads l JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        WHERE l.id=$1 AND l.status='NEW' AND s.qualification_status<>'DISQUALIFIED'
        AND l.linkedin_url='https://www.linkedin.com/in/lss-research-synthetic-'||lower(l.pack_candidate)
        AND l.full_name='LSS Research '||l.pack_candidate
        AND l.pack_candidate IN ('GUARDIAN','MOTOR','FORTALEZA')""", lead_id)
    if not row:
        raise HTTPException(409, "Ineligible QA lead")
    accepted = (row["acceptance"] and row["relationship_status"] in {"ACCEPTED", "REPLIED"}
                and row["manual_action_status"] in {"USER_REPORTED_SENT", "EXTERNALLY_VERIFIED_SENT"})
    return dict(row, research_allowed=accepted and not row["already_reviewed"])


@router.get("/templates/{pack}")
async def templates(pack: Pack, db=Depends(get_db)):
    return [dict(t) for t in await db.fetch("""
        SELECT template_name,template_text FROM linkedin_invite_templates
        WHERE target_pack=$1 AND is_active AND template_type='INVITE'
        AND template_name IN ('QA416_'||$1||'A','QA416_'||$1||'B') ORDER BY template_name""", pack)]


@router.post("/proposal/{lead_id}")
async def propose(lead_id: UUID, template: str, evidence: UUID | None = None, db=Depends(get_db)):
    async with db.transaction():
        await db.fetchval("SELECT id FROM linkedin_leads WHERE id=$1 FOR UPDATE", lead_id)
        await db.fetchval("SELECT version FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1 FOR UPDATE", lead_id)
        item = await lead(lead_id, db)
        pack = item["pack"]
        action = "INVITE" if item["relationship_status"] == "NONE" else "MESSAGE"
        existing = await db.fetchrow("""
            SELECT id,action_state FROM linkedin_approvals WHERE linkedin_lead_id=$1
            AND action_type=$2 ORDER BY created_at DESC LIMIT 1""", lead_id, action)
        if existing:
            return dict(existing, replay=True)
        if action == "INVITE" and (evidence or item["manual_action_status"] != "NOT_READY"):
            raise HTTPException(409, "Invitation no longer eligible")
        if action == "MESSAGE" and not item["research_allowed"]:
            raise HTTPException(409, "Confirmed relationship required")
        choice = next((t for t in await templates(pack, db) if t["template_name"] == template), None)
        if not choice:
            raise HTTPException(409, "Unknown QA template")
        topic = {"GUARDIAN": "reputación local", "MOTOR": "captación digital",
                 "FORTALEZA": "presencia digital"}[pack]
        text = choice["template_text"].replace("{nombre}", item["full_name"]).replace(
            "{empresa}", item["company"]).replace("{tema}", topic)
        rationale = f"QA · {template} · Invitación inicial sin investigación externa"
        if action == "MESSAGE":
            research = await db.fetchrow("""
                SELECT e.model,e.execution_id,e.qualification_hypothesis FROM linkedin_research_evidence e
                WHERE e.id=$1 AND e.linkedin_lead_id=$2 AND e.provider='QA_PLACES_MOCK'
                AND e.verification_status='HYPOTHESIS' AND EXISTS (
                    SELECT FROM linkedin_action_events a WHERE a.linkedin_lead_id=$2
                    AND a.event_type='ACCEPTED' AND a.recorded_at<=e.created_at)""", evidence, lead_id)
            if not research:
                raise HTTPException(409, "Evidence after acceptance required")
            rationale = f"QA · {research['model']} · {research['execution_id']} · Hipótesis: {research['qualification_hypothesis']}"
            text = (f"Gracias por conectar, {item['full_name']}. "
                    f"¿Qué prioridad tiene {topic} para el equipo de {item['company']}?")
        if not text.strip() or "{" in text or len(text)>4000:
            raise HTTPException(409, "Invalid draft")
        draft = await db.fetchval("""
            INSERT INTO linkedin_approvals(linkedin_lead_id,draft_message,ai_rationale,action_type,
              action_state,draft_version,draft_digest,created_at)
            VALUES($1,$2,$3,$4,'PENDING_REVIEW',1,$5,NOW()) RETURNING id""",
            lead_id, text, rationale, action, content_digest(text))
        await record_event(db, lead_id=lead_id, actor_id=ACTOR, event_type="PROPOSED", source="AI",
                           verification_status="NOT_APPLICABLE", approval_id=draft,
                           idempotency_key=f"approval:{draft}:proposed:v1",
                           payload={"evidence_id": str(evidence) if evidence else None, "template": template})
        return {"id": draft, "action_state": "PENDING_REVIEW", "replay": False}


app.include_router(router)
