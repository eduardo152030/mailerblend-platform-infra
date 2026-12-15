"""QA-only service contract. Human decisions stay on the authenticated CRM UI."""
import datetime
import os
import re
import json
from pathlib import Path
from zoneinfo import ZoneInfo
from discovery import matches, normalize
import hybrid_discovery
import conversation_rules
from app.linkedin_import import run_import
from pydantic import BaseModel, StrictBool
from app.linkedin_identity import canonical_linkedin_url
from app.routers.v1.linkedin_leads import LinkedInImport, import_leads, require_linkedin_editor, _calculate_lead_score
from typing import Literal
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL

from asyncpg import UniqueViolationError
from fastapi import APIRouter, Depends, HTTPException

from app.db import get_db
from app.linkedin_integrity import content_digest, record_event, transition_lifecycle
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
        SELECT q.query,k.title,k.content->>'tagline' AS profile,
               NOT EXISTS(SELECT FROM lss416_fixture WHERE expires_at>now()) AS pilot
        FROM linkedin_queries_kb q
        JOIN linkedin_knowledge_base k ON k.target_pack=q.pack
        WHERE q.pack=$1 AND q.is_active AND k.is_active
        AND q.meta->>'source'='sistenovo-416'
        AND k.subcategory='SISTENOVO_416' AND k.category='SERVICES'
        ORDER BY q.priority DESC,k.priority DESC,q.id,k.id LIMIT 1""", pack)
    if not row:
        raise HTTPException(409, "Missing QA query or knowledge")
    return dict(row, pack=pack)


@router.get("/people/{pack}")
async def people(pack: Pack, query: str, db=Depends(get_db)):
    """Read the pre-existing QA person only. Never infer a person from a business."""
    expected = await context(pack, db)
    if expected["pilot"] or query != expected["query"]:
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
               (SELECT accepted_at FROM lss416_fixture WHERE pack=l.pack_candidate
                AND accepted_at<=now() AND expires_at>now()) AS fixture_at,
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
    return dict(row, research_allowed=bool(accepted or row["fixture_at"]) and not row["already_reviewed"])


@router.get("/templates/{pack}")
async def templates(pack: Pack, db=Depends(get_db)):
    return [dict(t) for t in await db.fetch("""
        SELECT template_name,template_text FROM linkedin_invite_templates
        WHERE target_pack=$1 AND is_active AND template_type='INVITE'
        AND template_name IN ('S416_'||$1||'_B','S416_'||$1||'_C') ORDER BY template_name""", pack)]


@router.post("/proposal/{lead_id}")
async def propose(lead_id: UUID, template: str, evidence: UUID | None = None, db=Depends(get_db)):
    async with db.transaction():
        await db.fetchval("SELECT id FROM linkedin_leads WHERE id=$1 FOR UPDATE", lead_id)
        await db.fetchval("SELECT version FROM linkedin_lead_lifecycle WHERE linkedin_lead_id=$1 FOR UPDATE", lead_id)
        item = await lead(lead_id, db)
        # Synthetic profiles have no verified Barcelona entrepreneur status.
        if template != f"S416_{item['pack']}_B":
            raise HTTPException(409, "Unverified variant")
        action = "INVITE" if item["relationship_status"] == "NONE" and not item["fixture_at"] else "MESSAGE"
        existing = await db.fetchrow("""
            SELECT id,action_state,ai_rationale FROM linkedin_approvals WHERE linkedin_lead_id=$1
            AND action_type=$2 ORDER BY created_at DESC LIMIT 1""", lead_id, action)
        if existing:
            if (action == "INVITE" and existing["action_state"] == "PENDING_REVIEW"
                    and (existing["ai_rationale"] or "").startswith("QA · QA416_")):
                return await save_proposal(db, item, action, template, revise=existing["id"])
            return dict(id=existing["id"], action_state=existing["action_state"],
                        approved=existing["action_state"] == "AWAITING_MANUAL_ACTION", replay=True)
        if action == "INVITE" and (evidence or item["manual_action_status"] != "NOT_READY"):
            raise HTTPException(409, "Invitation no longer eligible")
        if action == "MESSAGE" and not item["research_allowed"]:
            raise HTTPException(409, "Confirmed relationship required")
        return await save_proposal(db, item, action, template, evidence)


async def save_proposal(db, item, action, template, evidence=None, revise=None, provenance=None):
    lead_id, pack = item["id"], item["pack"]
    choice = next((t for t in await templates(pack, db) if t["template_name"] == template), None)
    if not choice:
        raise HTTPException(409, "Unknown QA template")
    text = choice["template_text"].replace("{nombre}", item["full_name"].split()[0])
    rationale = f"QA · {template} · Invitación inicial sin investigación externa"
    if provenance:
        rationale += " · " + provenance
    if action == "MESSAGE":
        research = await db.fetchrow("""
            SELECT e.model,e.execution_id,e.qualification_hypothesis FROM linkedin_research_evidence e
            WHERE e.id=$1 AND e.linkedin_lead_id=$2 AND e.provider='QA_PLACES_MOCK'
            AND e.verification_status='HYPOTHESIS' AND (e.created_at >= $3::timestamptz OR EXISTS (
                SELECT FROM linkedin_action_events a WHERE a.linkedin_lead_id=$2
                AND a.event_type='ACCEPTED' AND a.recorded_at<=e.created_at AND NOT EXISTS (SELECT FROM linkedin_action_events c WHERE c.supersedes_event_id=a.id)))""", evidence, lead_id, item["fixture_at"])
        if not research:
            raise HTTPException(409, "Evidence after acceptance required")
        rationale = f"QA · {research['model']} · {research['execution_id']} · Hipótesis: {research['qualification_hypothesis']}"
        if item["fixture_at"]:
            rationale = "FIXTURE QA · " + rationale
        topic = {"GUARDIAN": "la continuidad del software de gestión",
                 "MOTOR": "la integración de herramientas",
                 "FORTALEZA": "la disponibilidad de los sistemas críticos"}[pack]
        text = (f"Gracias por conectar, {item['full_name']}. "
                f"¿Qué prioridad tiene {topic} para el equipo de {item['company']}?")
    if not text.strip() or "{" in text or len(text)>4000:
        raise HTTPException(409, "Invalid draft")
    digest = content_digest(text)
    # PO decision 2026-12-14: initial A/B/C connection notes are pre-approved by
    # commercial policy; human approval is only required for post-acceptance messages.
    auto_invite = action == "INVITE"
    if revise:
        updated = await db.fetchrow("""
            UPDATE linkedin_approvals SET draft_version=draft_version+1, draft_message=$2,
              draft_digest=$3,ai_rationale=$4,
              approved=CASE WHEN $5 THEN TRUE ELSE NULL END,
              final_message=CASE WHEN $5 THEN $2 ELSE NULL END,
              final_digest=CASE WHEN $5 THEN $3 ELSE NULL END,
              approved_at=CASE WHEN $5 THEN NOW() ELSE NULL END,
              approved_by=CASE WHEN $5 THEN 'PO_POLICY_AB' ELSE NULL END,
              approved_by_uuid=CASE WHEN $5 THEN $6::uuid ELSE NULL END,
              action_state=CASE WHEN $5 THEN 'AWAITING_MANUAL_ACTION' ELSE 'PENDING_REVIEW' END
            WHERE id=$1 AND approved IS NULL
              AND action_state='PENDING_REVIEW' RETURNING draft_version""",
            revise, text, digest, rationale, auto_invite, ACTOR)
        if not updated:
            raise HTTPException(409, "Concurrent review")
        draft_id, version = revise, updated["draft_version"]
    else:
        draft_id = await db.fetchval("""
            INSERT INTO linkedin_approvals(linkedin_lead_id,draft_message,ai_rationale,action_type,
              action_state,draft_version,draft_digest,created_at,approved,final_message,final_digest,
              approved_at,approved_by,approved_by_uuid)
            VALUES($1,$2,$3,$4,$5,1,$6,NOW(),$7,$8,$9,CASE WHEN $7 THEN NOW() ELSE NULL END,
              CASE WHEN $7 THEN 'PO_POLICY_AB' ELSE NULL END,CASE WHEN $7 THEN $10::uuid ELSE NULL END)
            RETURNING id""",
            lead_id, text, rationale, action,
            "AWAITING_MANUAL_ACTION" if auto_invite else "PENDING_REVIEW",
            digest, True if auto_invite else None,
            text if auto_invite else None, digest if auto_invite else None, ACTOR)
        version = 1
    await record_event(db, lead_id=lead_id, actor_id=ACTOR, event_type="PROPOSED", source="AI",
                       verification_status="NOT_APPLICABLE", approval_id=draft_id,
                       idempotency_key=f"approval:{draft_id}:proposed:v{version}",
                       payload={"evidence_id": str(evidence) if evidence else None, "template": template})
    if auto_invite:
        await record_event(db, lead_id=lead_id, actor_id=ACTOR, event_type="APPROVED", source="AI",
                           verification_status="NOT_APPLICABLE", approval_id=draft_id,
                           idempotency_key=f"approval:{draft_id}:approved",
                           payload={"final_digest": digest, "policy": "PO_PREAPPROVED_AB"})
        await record_event(db, lead_id=lead_id, actor_id=ACTOR, event_type="AWAITING_MANUAL_ACTION", source="AI",
                           verification_status="NOT_APPLICABLE", approval_id=draft_id,
                           idempotency_key=f"approval:{draft_id}:awaiting-manual", payload={})
        await transition_lifecycle(db, lead_id=lead_id, dimension="manual_action",
                                   new_state="AWAITING_MANUAL_ACTION", authority="SYSTEM")
    state = "AWAITING_MANUAL_ACTION" if auto_invite else "PENDING_REVIEW"
    return {"id": draft_id, "action_state": state, "approved": auto_invite, "replay": False}



@router.get("/pilot/{pack}")
async def pilot_status(pack: Pack, db=Depends(get_db)):
    """Keep identities inside the CRM. Never substitute fixtures for missing people."""
    row = await db.fetchrow("""
        SELECT s.relationship_status,s.manual_action_status,a.action_state,
               a.draft_digest,a.draft_message,
               s.qualification_status <> 'DISQUALIFIED' AND EXISTS (
                 SELECT FROM linkedin_action_events sent
                 JOIN linkedin_action_events accepted ON accepted.linkedin_lead_id=sent.linkedin_lead_id
                 WHERE sent.approval_id=a.id AND sent.linkedin_lead_id=l.id
                   AND sent.event_type='USER_REPORTED_SENT' AND sent.source='USER_REPORTED'
                   AND accepted.event_type='ACCEPTED'
                   AND accepted.source IN ('HUMAN','AUTHORIZED_PROVIDER')
                   AND accepted.recorded_at>=sent.recorded_at
                   AND NOT EXISTS (SELECT FROM linkedin_action_events correction
                                   WHERE correction.supersedes_event_id IN (sent.id,accepted.id))
               ) AS accepted
        FROM linkedin_import_batches b JOIN linkedin_leads l ON l.created_import_batch_id=b.id
        JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        JOIN linkedin_approvals a ON a.linkedin_lead_id=l.id AND a.action_type='INVITE'
        WHERE b.idempotency_key='pilot416-'||$1 AND l.pack_candidate=$1
          AND (b.actor_identity LIKE 'human:%' OR b.actor_identity='service:discovery416') AND b.status='COMPLETED'
        ORDER BY a.created_at DESC LIMIT 1""", pack)
    if not row:
        return dict(pack=pack, state="WAITING_FOR_PROFILE", manual_only=True)
    if row["draft_digest"] != content_digest(row["draft_message"]):
        raise HTTPException(409, "Draft integrity mismatch")
    return dict(pack=pack, state=row["action_state"], relationship=row["relationship_status"],
                reported=row["manual_action_status"], manual_only=True,
                ready_for_research=row["accepted"] and row["relationship_status"] in ("ACCEPTED", "REPLIED")
                and row["manual_action_status"] in ("USER_REPORTED_SENT", "EXTERNALLY_VERIFIED_SENT"))


async def exclusions(db):
    blocked = set()
    for row in await db.fetch("""
        SELECT linkedin_url FROM contactos WHERE linkedin_url IS NOT NULL AND
          (estado IS DISTINCT FROM 'ACTIVO' OR marketing_consent IS NOT TRUE OR gdpr_consent IS NOT TRUE)
    """):
        try:
            blocked.add(canonical_linkedin_url(row["linkedin_url"].strip()))
        except ValueError:
            continue
    return blocked


async def candidates(pack, query, db):
    rows = await db.fetch("""
        SELECT nombre AS full_name,company_name AS company,cargo AS title,industry,
               company_size,linkedin_url,id FROM contactos
        WHERE gdpr_consent IS TRUE AND marketing_consent IS TRUE AND estado='ACTIVO'
          AND lower(trim(ciudad))='barcelona' AND linkedin_url IS NOT NULL
          AND (pack_asignado IS NULL OR pack_asignado IN ('NO_ASIGNADO',$1))
          AND origen IN ('FORMULARIO_WEB','REFERIDO','EVENTO','IMPORTACION')
        ORDER BY updated_at DESC,id LIMIT 100""", pack)
    for r in rows:
        size = (r["company_size"] or "").strip()
        if not size.isdigit() or len(size)>7:
            continue
        yield dict(r, size=int(size), source="CRM")
    raw = await db.fetchval("""SELECT data::text FROM lss416_reference
        WHERE pack=$1 AND query=$2 AND expires_at>now()""", pack, query)
    if raw:
        yield json.loads(raw)


@router.post("/people/{pack}")
async def discover(pack: Pack, query: str, db=Depends(get_db)):
    """Select and import in one transaction. Only aggregate state goes to n8n."""
    async with db.transaction():
        await db.execute("SELECT pg_advisory_xact_lock(hashtext('manual-pilot-416'))")
        ctx = await context(pack, db)
        if not ctx["pilot"] or query != ctx["query"]:
            raise HTTPException(409, "Discovery mode or query changed")
        key = "pilot416-" + pack
        if await db.fetchval("SELECT EXISTS(SELECT FROM linkedin_import_batches WHERE idempotency_key=$1)", key):
            return await pilot_status(pack, db)
        await check_budget(db)
        blocked = await exclusions(db)
        async for row in candidates(pack, query, db):
            if not all(isinstance(row.get(k), str) and row[k].strip() and row[k].isprintable()
                       and len(row[k]) <= 100 and not set("{}<>").intersection(row[k])
                       for k in ("full_name", "title", "company", "industry")):
                continue
            if not matches(pack, query, row):
                continue
            try:
                url = canonical_linkedin_url(row["linkedin_url"])
            except ValueError:
                continue
            if url.endswith(('/.', '/..')) or '/lss-research-synthetic-' in url:
                continue
            if url in blocked or await db.fetchval(
                    "SELECT EXISTS(SELECT FROM linkedin_leads WHERE canonical_url=$1)", url):
                continue
            owner = row["source"] == "CRM" and normalize(row["title"]) in ("fundador", "fundadora")
            variant = "C" if owner else "B"
            score = {"source":row["source"], "role":True, "sector":True, "city":True,
                     "size":row["size"], "query":query}
            if row["source"] == "WIKIDATA":
                score.update(person=row["person"], organization=row["organization"])
            else:
                score.update(contact=str(row["id"]))
            data = dict(full_name=row["full_name"].strip(), title=row["title"], company=row["company"],
                        linkedin_url=url, pack_candidate=pack, segment="S416_"+variant)
            receipt = await run_import(db, leads=[data], auto_classify=False, idempotency_key=key,
                actor_identity="service:discovery416", auto_classify_pack=lambda _: pack,
                calculate_score=lambda *_: {"score": 75 if row["size"] is None else 100, "breakdown":score})
            if receipt["duplicates"]:
                raise HTTPException(409, "Concurrent duplicate")
            item = dict(data, id=UUID(receipt["imported_ids"][0]), pack=pack)
            source = "CRM con consentimiento" if owner or row["source"]=="CRM" else (
                "Wikidata · https://www.wikidata.org/wiki/" + row["person"] +
                " · https://www.wikidata.org/wiki/" + row["organization"])
            await save_proposal(db, item, "INVITE", f"S416_{pack}_{variant}",
                                provenance=source+" · Confirmar vigencia, tamaño y perfil antes de contactar")
            break
        return await pilot_status(pack, db)


async def check_budget(db):
    budget = (await limits(db))["invites"]
    reserved = await db.fetchval("""
        SELECT count(*) FROM linkedin_import_batches
        WHERE idempotency_key IN ('pilot416-GUARDIAN','pilot416-MOTOR','pilot416-FORTALEZA')""")
    if not budget["can_send"] or budget["remaining"] <= reserved:
        raise HTTPException(409, "Invitation budget unavailable")





class Professional(BaseModel):
    full_name: str
    linkedin_url: str
    company: str
    pack_candidate: Pack
    profile_confirmed: StrictBool
    entrepreneur_barcelona: StrictBool = False
    title: str = ""


PILOT = "/v1/linkedin-sourcing/manual-pilot"


@app.get(PILOT + "/criteria")
async def criteria(db=Depends(get_db), access=Depends(require_linkedin_editor)):
    return [await context(pack, db) for pack in ("GUARDIAN", "MOTOR", "FORTALEZA")]


@app.get(PILOT)
async def professionals(db=Depends(get_db), access=Depends(require_linkedin_editor)):
    return [dict(row) for row in await db.fetch("""
        SELECT l.id,l.full_name,l.company,l.pack_candidate,l.linkedin_url,l.title,
               l.score_breakdown->>'source' AS origin,l.score_breakdown->>'person' AS person_ref,
               l.score_breakdown->>'organization' AS org_ref,l.score_breakdown->>'size' AS employees,
               s.manual_action_status,s.relationship_status,a.id AS approval_id
        FROM linkedin_leads l
        JOIN linkedin_import_batches b ON b.id=l.created_import_batch_id
        JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        LEFT JOIN LATERAL (
            SELECT id FROM linkedin_approvals WHERE linkedin_lead_id=l.id AND action_type='INVITE'
            ORDER BY created_at DESC LIMIT 1
        ) a ON TRUE
        WHERE b.actor_identity IN ($1,'service:discovery416') AND b.idempotency_key='pilot416-'||l.pack_candidate
        ORDER BY l.pack_candidate""", f"human:{access.subject}")]


@app.post(PILOT)
async def add_professional(person: Professional, db=Depends(get_db), access=Depends(require_linkedin_editor)):
    pack = person.pack_candidate
    try:
        url = canonical_linkedin_url(person.linkedin_url.strip())
    except ValueError:
        raise HTTPException(400, "Invalid profile") from None
    name, company = person.full_name.strip(), person.company.strip()
    if (not person.profile_confirmed or url.endswith(('/.', '/..')) or '/lss-research-synthetic-' in url
            or not all(0 < len(v) <= 100 and v.isprintable() and not set('{}').intersection(v)
                       for v in (name, company))):
        raise HTTPException(400, "Confirm profile and check name and company")
    if url in await exclusions(db):
        raise HTTPException(409, "Excluded contact")
    title = person.title.strip()
    if not title or not title.isprintable() or len(title) > 100:
        raise HTTPException(400, "Check professional role")
    await context(pack, db)
    variant = "C" if person.entrepreneur_barcelona else "B"
    key = "pilot416-" + pack
    async with db.transaction():
        await db.execute("SELECT pg_advisory_xact_lock(hashtext('manual-pilot-416'))")
        if not await db.fetchval("SELECT EXISTS(SELECT FROM linkedin_import_batches WHERE idempotency_key=$1)", key):
            await check_budget(db)
        if await db.fetchval("""SELECT EXISTS(SELECT FROM linkedin_import_batches
                WHERE idempotency_key=$1 AND actor_identity<>$2)""", key, f"human:{access.subject}"):
            raise HTTPException(409, "Pack already reserved")
        receipt = await import_leads(LinkedInImport(auto_classify=False, leads=[dict(
            full_name=name, company=company, title=title, linkedin_url=url, pack_candidate=pack,
            segment="S416_" + variant)]), db, access, key)
        if receipt["duplicates"]:
            raise HTTPException(409, "Profile already exists")
        lead_id = UUID(receipt["imported_ids"][0])
        if not receipt.get("replay"):
            choices = await templates(pack, db)
            if not choices:
                raise HTTPException(409, "Missing invitation template")
            item = dict(id=lead_id, full_name=name, company=company, pack=pack)
            await save_proposal(db, item, "INVITE", f"S416_{pack}_{variant}")
        return {"id": lead_id}

@app.get(PILOT + "/ready/{approval_id}")
async def assisted_status(approval_id: UUID, db=Depends(get_db), access=Depends(require_linkedin_editor)):
    return await _assisted_status(db, approval_id)


async def _assisted_status(db, approval_id: UUID):
    """Read-only preflight. Approval and opening a profile never count as a send."""
    budget = (await limits(db))["invites"]
    row = await db.fetchrow("""
        SELECT l.canonical_url, p.final_message, p.final_digest, p.action_type,
               p.approved, p.action_state, s.relationship_status, s.manual_action_status,
               s.qualification_status, EXISTS (
                   SELECT FROM linkedin_action_events e WHERE e.linkedin_lead_id=l.id
                   AND e.event_type IN ('USER_REPORTED_SENT','EXTERNALLY_VERIFIED_SENT')
                   AND NOT EXISTS (SELECT FROM linkedin_action_events c WHERE c.supersedes_event_id=e.id)
               ) AS reported
        FROM linkedin_approvals p JOIN linkedin_leads l ON l.id=p.linkedin_lead_id
        JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        WHERE p.id=$1""", approval_id)
    if not row:
        raise HTTPException(404, "Unknown approval")
    allowed = (row["approved"] and row["action_state"] == "AWAITING_MANUAL_ACTION"
               and row["action_type"] == "INVITE" and row["relationship_status"] == "NONE"
               and row["manual_action_status"] == "AWAITING_MANUAL_ACTION" and not row["reported"]
               and row["qualification_status"] != "DISQUALIFIED" and row["canonical_url"]
               and "/lss-research-synthetic-" not in row["canonical_url"]
               and row["canonical_url"] not in await exclusions(db)
               and row["final_message"] and row["final_digest"] == content_digest(row["final_message"]))
    # Allocate the last slots deterministically among approved, unreported invitations.
    in_window = False
    if allowed and budget["can_send"]:
        in_window = await db.fetchval("""
            SELECT EXISTS (SELECT FROM (
                SELECT p.id FROM linkedin_approvals p
                JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=p.linkedin_lead_id
                JOIN linkedin_leads l ON l.id=p.linkedin_lead_id
                WHERE p.approved AND p.action_type='INVITE' AND p.action_state='AWAITING_MANUAL_ACTION'
                AND s.relationship_status='NONE' AND s.manual_action_status='AWAITING_MANUAL_ACTION'
                AND s.qualification_status<>'DISQUALIFIED'
                AND l.canonical_url NOT LIKE '%/lss-research-synthetic-%'
                AND NOT EXISTS (SELECT FROM linkedin_action_events e WHERE e.linkedin_lead_id=l.id
                    AND e.event_type IN ('USER_REPORTED_SENT','EXTERNALLY_VERIFIED_SENT')
                    AND NOT EXISTS (SELECT FROM linkedin_action_events c WHERE c.supersedes_event_id=e.id))
                ORDER BY p.approved_at, p.id LIMIT $2
            ) queue WHERE queue.id=$1)""", approval_id, budget["remaining"])
    return dict(budget=budget, reported=row["reported"], eligible=in_window,
                profile_url=row["canonical_url"] if allowed else None,
                message=row["final_message"] if allowed else None,
                digest=row["final_digest"] if allowed else None)


class AttendedResult(BaseModel):
    approval_id: UUID
    digest: str
    sent: bool
    pending_verified: bool
    evidence_ref: str = ""


@router.get("/attended-queue")
async def attended_queue(limit: int = 3, db=Depends(get_db)):
    """Service-authenticated queue for CT620/n8n; no human JWT required."""
    ids = await db.fetch("""
        SELECT p.id FROM linkedin_approvals p
        JOIN linkedin_leads l ON l.id=p.linkedin_lead_id
        JOIN linkedin_import_batches b ON b.id=l.created_import_batch_id
        JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        WHERE (b.idempotency_key LIKE 'pilot416-%' OR b.idempotency_key LIKE 'hybrid416-%')
          AND l.canonical_url LIKE 'https://www.linkedin.com/in/%' AND l.canonical_url NOT LIKE '%/lss-%'
          AND p.approved AND p.action_type='INVITE' AND p.action_state='AWAITING_MANUAL_ACTION'
          AND s.relationship_status='NONE' AND s.manual_action_status='AWAITING_MANUAL_ACTION'
          AND s.qualification_status<>'DISQUALIFIED'
        ORDER BY p.approved_at, p.id LIMIT 10""")
    items = []
    for row in ids:
        status = await _assisted_status(db, row["id"])
        if status["eligible"]:
            items.append(dict(approval_id=row["id"], eligible=True,
                              **{k: status[k] for k in ("profile_url", "message", "digest")}))
            if len(items) >= max(1, min(limit, 10)):
                break
    return dict(items=items, budget=(await limits(db))["invites"])


@router.post("/attended-result")
async def attended_result(result: AttendedResult, db=Depends(get_db)):
    """Record a send only when CT620 verified the Pending state on the profile."""
    if not (result.sent and result.pending_verified):
        raise HTTPException(409, "Pending state was not verified")
    async with db.transaction():
        await db.fetchval("SELECT id FROM linkedin_approvals WHERE id=$1 FOR UPDATE", result.approval_id)
        existing = await db.fetchrow("""
            SELECT id FROM linkedin_action_events e WHERE approval_id=$1 AND event_type='USER_REPORTED_SENT'
            AND NOT EXISTS (SELECT FROM linkedin_action_events c WHERE c.supersedes_event_id=e.id)""",
            result.approval_id)
        if existing:
            return {"id": existing["id"], "replay": True}
        status = await _assisted_status(db, result.approval_id)
        if not status["eligible"] or status["digest"] != result.digest:
            raise HTTPException(409, "Invitation is no longer eligible or digest mismatch")
        approval = await db.fetchrow("SELECT linkedin_lead_id FROM linkedin_approvals WHERE id=$1", result.approval_id)
        try:
            async with db.transaction():
                event = await record_event(
                    db, lead_id=approval["linkedin_lead_id"], actor_id=ACTOR, event_type="USER_REPORTED_SENT",
                    source="USER_REPORTED", verification_status="UNVERIFIED", approval_id=result.approval_id,
                    idempotency_key=f"ct620-attended:{result.approval_id}:{uuid4()}",
                    payload={"executor": "ct620-playwright", "pending_verified": True,
                             "digest": result.digest, "evidence_ref": result.evidence_ref})
        except UniqueViolationError:
            existing = await db.fetchrow("""
                SELECT id FROM linkedin_action_events e WHERE approval_id=$1 AND event_type='USER_REPORTED_SENT'
                AND NOT EXISTS (SELECT FROM linkedin_action_events c WHERE c.supersedes_event_id=e.id)""",
                result.approval_id)
            if existing:
                return {"id": existing["id"], "replay": True}
            raise
        await transition_lifecycle(db, lead_id=approval["linkedin_lead_id"], dimension="manual_action",
                                   new_state="USER_REPORTED_SENT", authority="SYSTEM")
    return {"id": event["id"], "replay": False}


@router.post("/hybrid-discover/{pack}")
async def hybrid_discover(pack: Pack, db=Depends(get_db)):
    """Bounded hybrid discovery from host-refreshed cache; serialized daily cap, no sends."""
    async with db.transaction():
        await db.execute("SELECT pg_advisory_xact_lock(hashtext('hybrid-discover-416'))")
        ctx = await context(pack, db)
        if not ctx["pilot"]:
            raise HTTPException(409, "Synthetic QA mode does not use hybrid discovery")
        daily_cap = min(50, max(1, int(os.getenv("LSS_HYBRID_DAILY_DISCOVERY_CAP", "3"))))
        today = datetime.datetime.now(ZoneInfo("Europe/Madrid")).date().isoformat()
        day_start = datetime.datetime.fromisoformat(today).replace(tzinfo=ZoneInfo("Europe/Madrid")).astimezone(datetime.timezone.utc)
        created_today = await db.fetchval("""
            SELECT count(*) FROM linkedin_leads WHERE score_breakdown->>'discovery'='hybrid'
            AND created_at >= $1""", day_start)
        reserve = await db.fetchval("""
            SELECT count(*) FROM linkedin_leads l
            JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
            WHERE l.pack_candidate IN ('GUARDIAN','MOTOR','FORTALEZA')
              AND s.relationship_status='NONE' AND s.qualification_status<>'DISQUALIFIED'
              AND l.lead_score >= 50 AND l.company IS NOT NULL AND l.title IS NOT NULL
              AND l.canonical_url NOT LIKE '%/lss-%'
              AND NOT EXISTS (SELECT FROM contactos ct WHERE ct.linkedin_url IS NOT NULL
                  AND substring(lower(ct.linkedin_url) from '/in/([a-z0-9._~-]+)') = substring(l.canonical_url from '/in/([a-z0-9._~-]+)')
                  AND (ct.estado IS DISTINCT FROM 'ACTIVO' OR ct.marketing_consent IS NOT TRUE OR ct.gdpr_consent IS NOT TRUE))
              AND NOT EXISTS (SELECT FROM linkedin_action_events e WHERE e.linkedin_lead_id=l.id
                  AND e.event_type IN ('USER_REPORTED_SENT','EXTERNALLY_VERIFIED_SENT')
                  AND NOT EXISTS (SELECT FROM linkedin_action_events c WHERE c.supersedes_event_id=e.id))""")
        target_reserve = int(os.getenv("LSS_RESERVE_TARGET", "100"))
        if reserve >= target_reserve:
            return {"pack": pack, "state": "RESERVE_TARGET_REACHED", "reserve": reserve, "target_reserve": target_reserve}
        effective_cap = daily_cap
        if created_today >= effective_cap:
            return {"pack": pack, "state": "DAILY_DISCOVERY_CAP", "created_today": created_today,
                    "daily_cap": effective_cap, "reserve": reserve, "target_reserve": target_reserve,
                    "needs_replenishment": reserve < int(os.getenv("LSS_RESERVE_REPLENISH_BELOW", "50")),
                    "expand_locations": reserve < int(os.getenv("LSS_RESERVE_EXPAND_BELOW", "20"))}
        cache_file = Path(f"/run/discovery-cache/{pack}.json")
        if not cache_file.exists():
            raise HTTPException(503, "Hybrid discovery cache not refreshed yet")
        try:
            cached = json.loads(cache_file.read_text(encoding="utf-8"))
            refreshed = datetime.datetime.fromisoformat(cached["refreshed_at"])
        except (ValueError, KeyError, TypeError):
            raise HTTPException(503, "Invalid hybrid discovery cache") from None
        now_utc = datetime.datetime.now(datetime.timezone.utc)
        icp_row = await db.fetchval("SELECT content->'decision_maker'->>'title' FROM linkedin_knowledge_base WHERE target_pack=$1 AND category='ICP_DEFINITION' AND subcategory='SISTENOVO_416' AND is_active LIMIT 1", pack)
        import hashlib
        expected_hash = hashlib.sha256((ctx["query"] + "|" + (icp_row or "")).encode()).hexdigest()[:16]
        if (cached.get("pack") != pack or cached.get("query") != ctx["query"] or cached.get("criteria_hash") != expected_hash
                or (cached.get("expand_locations") and reserve >= int(os.getenv("LSS_RESERVE_EXPAND_BELOW", "20")))
                or not isinstance(cached.get("candidates"), list) or not isinstance(cached.get("metrics"), dict)
                or refreshed.tzinfo is None
                or not datetime.timedelta(0) <= now_utc - refreshed.astimezone(datetime.timezone.utc) <= datetime.timedelta(hours=48)):
            raise HTTPException(503, "Stale or mismatched hybrid discovery cache")
        found, metrics = cached.get("candidates", [])[:10], cached.get("metrics", {})
        blocked = await exclusions(db)
        for row in found:
            if (not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k].strip()
                                                     for k in ("full_name", "title", "company", "industry", "linkedin_url", "source"))
                    or not isinstance(row.get("effective_query", ""), str)
                    or not isinstance(row.get("corroborations", 1), int)):
                continue
            eff_loc = (re.findall(r'"([^"]+)"$', row.get("effective_query", "")) or [None])[0]
            match_query = re.split(r"\s+and\s+", ctx["query"], flags=re.I)[0] + " AND " + re.split(r"\s+and\s+", ctx["query"], flags=re.I)[1] + " AND " + eff_loc if eff_loc and len(re.split(r"\s+and\s+", ctx["query"], flags=re.I)) == 3 else ctx["query"]
            base_loc = re.split(r"\s+and\s+", ctx["query"], flags=re.I)[2].strip().casefold()
            if eff_loc and (eff_loc.casefold() not in ("barcelona", "girona", "tarragona", "lleida")
                            or (eff_loc.casefold() != base_loc and not cached.get("expand_locations"))):
                continue
            icp_words = [w.strip() for w in re.split(r"[,/]|\s+o\s+", icp_row or "")]
            if any(normalize(w) == normalize(row["title"]) or normalize(w) in normalize(row["title"]) for w in icp_words if len(w) > 2):
                role_grp, rest = re.split(r"\s+and\s+", match_query, maxsplit=1, flags=re.I)
                match_query = f"({row['title']}) AND {rest}"
            if not matches(pack, match_query, row):
                continue
            try:
                url = canonical_linkedin_url(row["linkedin_url"])
            except (ValueError, KeyError, TypeError):
                continue
            if url.endswith(("/.", "/..")) or "/lss-" in url or url in blocked:
                continue
            if await db.fetchval("SELECT EXISTS(SELECT 1 FROM linkedin_leads WHERE canonical_url=$1)", url):
                continue
            if not all(isinstance(row.get(k), str) and 1 < len(row[k].strip()) <= 100 and not set("{}<>").intersection(row[k])
                       for k in ("full_name", "title", "company", "industry")):
                continue
            if row.get("corporate_url") and not str(row["corporate_url"]).startswith("https://"):
                continue
            if not row.get("corporate_url") and not row.get("place_id") and row.get("corroborations", 0) < 2:
                continue
            variant = "C" if normalize(row["title"]) in ("fundador", "fundadora", "socio", "socia") else "B"
            data = dict(full_name=row["full_name"].strip(), title=row["title"], company=row["company"].strip(),
                        linkedin_url=url, pack_candidate=pack, segment="S416_" + variant)
            scored = _calculate_lead_score(data, pack)
            if scored.get("score", 0) < 50:
                continue
            breakdown = dict(scored.get("breakdown") or {}, discovery="hybrid", source=row["source"], corroborations=row.get("corroborations", 1),
                             query=ctx["query"], effective_query=row.get("effective_query", ""),
                             place_id=row.get("place_id"), corporate_url=row.get("corporate_url", ""),
                             replenishment_mode=reserve < int(os.getenv("LSS_RESERVE_REPLENISH_BELOW", "50")),
                             brave_queries=metrics.get("brave_queries", 0),
                             places_calls=metrics.get("places_calls", 0), verified_at=today)
            receipt = await run_import(db, leads=[data], auto_classify=False,
                idempotency_key=f"hybrid416-{pack}-{today}-{url.rsplit('/', 1)[-1][:40]}",
                actor_identity="service:hybrid416", auto_classify_pack=lambda _: pack,
                calculate_score=lambda *_: {"score": scored["score"], "breakdown": breakdown})
            if receipt["duplicates"]:
                continue
            item = dict(data, id=UUID(receipt["imported_ids"][0]), pack=pack)
            await save_proposal(db, item, "INVITE", f"S416_{pack}_{variant}",
                                provenance=f"Hybrid · {row['source']} · {row.get('corporate_url') or 'web pública'}")
            return {"pack": pack, "state": "DISCOVERED", "lead_id": str(item["id"]), "variant": variant,
                    "source": row["source"], "metrics": metrics, "reserve": reserve + 1, "target_reserve": target_reserve,
                    "needs_replenishment": (reserve + 1) < int(os.getenv("LSS_RESERVE_REPLENISH_BELOW", "50"))}
        return {"pack": pack, "state": "NO_MATCH", "candidates_evaluated": len(found), "metrics": metrics,
                "reserve": reserve, "target_reserve": target_reserve,
                "needs_replenishment": reserve < int(os.getenv("LSS_RESERVE_REPLENISH_BELOW", "50"))}


class ConversationCheck(BaseModel):
    lead_id: UUID
    inbound_text: str = ""


_ACCEPTED_SQL = """
    l.accepted_at IS NOT NULL AND s.relationship_status IN ('ACCEPTED','REPLIED')
    AND s.manual_action_status <> 'STOPPED' AND s.qualification_status <> 'DISQUALIFIED'
    AND l.canonical_url NOT LIKE '%/lss-%' AND l.canonical_url NOT LIKE '%/lss-research-synthetic-%'
    AND EXISTS (
      SELECT FROM linkedin_action_events sent
      JOIN linkedin_action_events acc ON acc.linkedin_lead_id=sent.linkedin_lead_id
      WHERE sent.linkedin_lead_id=l.id AND sent.event_type = 'USER_REPORTED_SENT'
        AND sent.source IN ('USER_REPORTED','HUMAN','AUTHORIZED_PROVIDER')
        AND acc.event_type='ACCEPTED' AND acc.source IN ('HUMAN','AUTHORIZED_PROVIDER')
        AND acc.recorded_at >= sent.recorded_at
        AND NOT EXISTS (SELECT FROM linkedin_action_events c WHERE c.supersedes_event_id IN (sent.id, acc.id))
    )
"""


@router.get("/enrichment-queue")
async def enrichment_queue(db=Depends(get_db)):
    """Only verified post-acceptance leads without research; never synthetic or pre-acceptance."""
    ctx = await context("GUARDIAN", db)
    if not ctx["pilot"]:
        raise HTTPException(409, "Synthetic QA mode does not use enrichment")
    rows = await db.fetch(f"""
        SELECT l.id AS lead_id, l.pack_candidate AS pack, l.full_name, l.company, l.company, l.accepted_at,
               v.content->>'ejemplo' AS example_message, v.content->>'instruccion' AS instructions,
               svc.content->'what_includes' AS services_included
        FROM linkedin_leads l
        JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        JOIN linkedin_knowledge_base v ON v.target_pack=l.pack_candidate AND v.category='VALUE_PROPS'
          AND v.subcategory='SISTENOVO_416' AND v.is_active
        JOIN linkedin_knowledge_base svc ON svc.target_pack=l.pack_candidate AND svc.category='SERVICES'
          AND svc.subcategory='SISTENOVO_416' AND svc.is_active
        WHERE {_ACCEPTED_SQL}
          AND l.research_depth IS NULL
          AND l.canonical_url NOT LIKE '%/lss-research-synthetic-%'
          AND l.canonical_url NOT LIKE '%/lss-%'
        ORDER BY l.accepted_at ASC LIMIT 3""")
    return {"items": [dict(r, accepted_at=r["accepted_at"].isoformat()) for r in rows],
            "count": len(rows), "in_window": conversation_rules.in_commercial_window()}


@router.post("/conversation-check")
async def conversation_check(payload: ConversationCheck, db=Depends(get_db)):
    """Guard post-acceptance replies: opt-out, 5-min cooldown, Madrid windows and buying intent."""
    row = await db.fetchrow(f"""
        SELECT l.id, s.relationship_status,
               (SELECT max(c.sent_at) FROM linkedin_conversations c WHERE c.linkedin_lead_id=l.id) AS last_sent_at
        FROM linkedin_leads l JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        WHERE l.id=$1 AND {_ACCEPTED_SQL}""", payload.lead_id)
    if not row:
        raise HTTPException(409, "Conversation requires a verified acceptance")
    if conversation_rules.is_disinterest(payload.inbound_text):
        await db.execute("""
            INSERT INTO linkedin_conversations(linkedin_lead_id,message_text,direction,sent_by,intent,requires_response)
            VALUES($1,$2,'INBOUND','PROSPECT','DISINTEREST',false)""", payload.lead_id, payload.inbound_text[:2000])
        await db.execute("""
            UPDATE linkedin_lead_lifecycle SET qualification_status='DISQUALIFIED',
                   manual_action_status='STOPPED', updated_at=now() WHERE linkedin_lead_id=$1""", payload.lead_id)
        return {"lead_id": str(payload.lead_id), "action": "STOPPED", "notify_owner": False}
    wait = conversation_rules.cooldown_remaining(row["last_sent_at"])
    if wait > 0:
        return {"lead_id": str(payload.lead_id), "action": "WAIT_COOLDOWN", "wait_seconds": wait}
    if not conversation_rules.in_commercial_window():
        return {"lead_id": str(payload.lead_id), "action": "OUTSIDE_WINDOW"}
    intent = conversation_rules.has_buying_intent(payload.inbound_text)
    return {"lead_id": str(payload.lead_id), "action": "PREPARE_REPLY",
            "intent": "BUYING_INTENT" if intent else "GENERAL", "notify_owner": intent}


@router.get("/conversation-queue")
async def conversation_queue(db=Depends(get_db)):
    """Accepted leads awaiting reply/follow-up, independent of research_depth."""
    rows = await db.fetch(f"""
        SELECT l.id AS lead_id, l.pack_candidate AS pack, l.full_name, l.company,
               (SELECT c.message_text FROM linkedin_conversations c WHERE c.linkedin_lead_id=l.id
                AND c.direction='INBOUND' ORDER BY c.sent_at DESC LIMIT 1) AS last_inbound,
               (SELECT max(c.sent_at) FROM linkedin_conversations c WHERE c.linkedin_lead_id=l.id) AS last_sent_at
        FROM linkedin_leads l JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        WHERE {_ACCEPTED_SQL}
          AND EXISTS (
              SELECT FROM linkedin_conversations c WHERE c.linkedin_lead_id=l.id AND c.direction='INBOUND'
                AND c.sent_at > COALESCE((SELECT max(c2.sent_at) FROM linkedin_conversations c2
                    WHERE c2.linkedin_lead_id=l.id AND c2.direction='OUTBOUND'), '-infinity'::timestamptz))
        ORDER BY COALESCE((SELECT max(a.executed_at) FROM linkedin_activity_log a
              WHERE a.activity_type='CONVERSATION_DRAFT_PREPARED' AND a.metadata->>'lead_id'=l.id::text),
              '-infinity'::timestamptz) ASC LIMIT 5""")
    items = []
    for r in rows:
        wait = conversation_rules.cooldown_remaining(r["last_sent_at"])
        items.append({"lead_id": str(r["lead_id"]), "pack": r["pack"], "full_name": r["full_name"], "company": r["company"],
                      "inbound_text": r["last_inbound"] or "", "wait_seconds": wait})
    return {"items": items, "count": len(items), "in_window": conversation_rules.in_commercial_window()}


class OwnerNotification(BaseModel):
    lead_id: UUID
    intent: str = "BUYING_INTENT"


@router.post("/owner-notification")
async def owner_notification(payload: OwnerNotification, db=Depends(get_db)):
    """Record a durable, idempotent owner-alert request for EVA dispatch from the QA host."""
    row = await db.fetchrow(f"""
        SELECT l.id FROM linkedin_leads l JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
        WHERE l.id=$1 AND {_ACCEPTED_SQL}""", payload.lead_id)
    if not row:
        raise HTTPException(409, "Owner notification requires a verified acceptance")
    key = f"owner-alert:{payload.lead_id}:{payload.intent}"
    existing = await db.fetchval("SELECT id FROM linkedin_activity_log WHERE metadata->>'idempotency_key'=$1", key)
    if existing:
        return {"id": str(existing), "replay": True}
    rec = await db.fetchrow("""
        INSERT INTO linkedin_activity_log(activity_type,metadata,risk_level,cooldown_triggered)
        VALUES('OWNER_NOTIFICATION_REQUESTED',$1::text::jsonb,'MEDIUM',false) RETURNING id""",
        json.dumps({"idempotency_key": key, "lead_id": str(payload.lead_id), "intent": payload.intent, "state": "PENDING_EVA"}))
    return {"id": str(rec["id"]), "replay": False}


class ConversationDraft(BaseModel):
    lead_id: UUID
    draft_message: str
    intent: str = "GENERAL"


@router.post("/save-conversation-draft")
async def save_conversation_draft(payload: ConversationDraft, db=Depends(get_db)):
    """Persist a post-acceptance message draft for human review; revalidates guards atomically."""
    text = payload.draft_message.strip()
    if not (10 <= len(text) <= 2000) or "{" in text:
        raise HTTPException(422, "Invalid draft message")
    async with db.transaction():
        row = await db.fetchrow(f"""
            SELECT l.id, l.pack_candidate AS pack,
                   (SELECT max(c.sent_at) FROM linkedin_conversations c WHERE c.linkedin_lead_id=l.id) AS last_sent_at,
                   (SELECT c.message_text FROM linkedin_conversations c WHERE c.linkedin_lead_id=l.id
                    AND c.direction='INBOUND' ORDER BY c.sent_at DESC LIMIT 1) AS last_inbound
            FROM linkedin_leads l JOIN linkedin_lead_lifecycle s ON s.linkedin_lead_id=l.id
            WHERE l.id=$1 AND {_ACCEPTED_SQL}""", payload.lead_id)
        if not row:
            raise HTTPException(409, "Draft requires a verified acceptance")
        if (row["last_sent_at"] and conversation_rules.cooldown_remaining(row["last_sent_at"]) > 0) \
                or not conversation_rules.in_commercial_window() or conversation_rules.is_disinterest(row["last_inbound"] or ""):
            raise HTTPException(409, "Conversation guards block draft preparation")
        last_in = await db.fetchval("SELECT max(sent_at) FROM linkedin_conversations WHERE linkedin_lead_id=$1 AND direction='INBOUND'", payload.lead_id)
        idem = f"reply:{payload.lead_id}:{last_in.isoformat() if last_in else 'none'}"
        await db.execute("SELECT pg_advisory_xact_lock(hashtext($1))", idem)
        existing = await db.fetchval("SELECT id FROM linkedin_activity_log WHERE activity_type='CONVERSATION_DRAFT_PREPARED' AND metadata->>'idempotency_key'=$1", idem)
        if existing:
            return {"approval_id": None, "action_state": "AWAITING_MANUAL_ACTION", "sent": False, "replay": True}
        rec = await db.fetchrow("""
            INSERT INTO linkedin_approvals(linkedin_lead_id,action_type,draft_message,draft_digest,
                                           approved,action_state,ai_rationale)
            VALUES($1,'MESSAGE',$2,$3,NULL,'AWAITING_MANUAL_ACTION',$4) RETURNING id""",
            payload.lead_id, text, content_digest(text), f"QA · Gemma CT630 + KB · intent={payload.intent}")
        await db.execute("""
            INSERT INTO linkedin_activity_log(activity_type,metadata,risk_level,cooldown_triggered)
            VALUES('CONVERSATION_DRAFT_PREPARED',$1::text::jsonb,'LOW',false)""",
            json.dumps({"lead_id": str(payload.lead_id), "approval_id": str(rec["id"]), "intent": payload.intent, "idempotency_key": idem}))
        return {"approval_id": str(rec["id"]), "action_state": "AWAITING_MANUAL_ACTION", "sent": False}


app.include_router(router)
