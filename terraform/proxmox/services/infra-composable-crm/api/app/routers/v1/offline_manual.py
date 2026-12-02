"""Authenticated, locally enabled Phase 4a export lifecycle."""
import asyncio
from contextlib import asynccontextmanager
from datetime import timedelta
import hashlib
import logging
import os
from typing import Literal
from uuid import UUID, uuid4

import asyncpg
from cryptography.fernet import Fernet, InvalidToken
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel

from app.attribution.authority import lock, original_email
from app.attribution.offline_csv import VERSION, serialize
from app.core.crm_access import CRMAccess, require_crm_access

router = APIRouter(prefix="/v1/conversiones-offline/manual")
Provider = Literal["google", "microsoft"]


def export_profile():
    qa = os.getenv("CRM_OFFLINE_MANUAL_SYNTHETIC") == "1"
    production = os.getenv("CRM_OFFLINE_MANUAL_PRODUCTION") == "1"
    return "qa" if qa and not production else "production" if production and not qa else None


def evidence_context():
    if export_profile() == "qa":
        return "sistenovo-qa", "synthetic"
    issuer = os.getenv("CRM_OFFLINE_VERIFIED_AUTHORITY", "")
    if export_profile() != "production" or not issuer.startswith("verified:") or not issuer[9:].strip():
        raise HTTPException(503, "Production consent authority unavailable")
    return "sistenovo-production", issuer


def operator(access: CRMAccess = Depends(require_crm_access)):
    if not access.allows_project("form_entries", write=True):
        raise HTTPException(403, "Offline export forbidden")
    if export_profile() is None:
        raise HTTPException(404, "Offline export unavailable")
    return access


@asynccontextmanager
async def database():
    profile = export_profile()
    if profile is None:
        raise HTTPException(503, "Offline export unavailable")
    evidence_context()
    dsn = os.getenv("CRM_OFFLINE_MANUAL_DSN")
    if not dsn:
        raise HTTPException(503, "Offline export unavailable")
    db, role = (
        (["sistenovo_qa", "sistenovo_offline_test"], "crm_offline_export")
        if profile == "qa" else
        ([os.getenv("CRM_OFFLINE_PRODUCTION_DATABASE", "")], "crm_offline_export_production")
    )
    if profile == "production" and any(name in {"", "sistenovo_qa", "sistenovo_offline_test"} for name in db):
        raise HTTPException(503, "Production database not configured")
    conn = await asyncpg.connect(dsn)
    try:
        if not await conn.fetchval(
            """SELECT current_database()::text = ANY($1::text[])
               AND pg_has_role(current_user, to_regrole($2), 'MEMBER')
               AND NOT (SELECT rolsuper FROM pg_roles WHERE rolname=current_user)""", db, role,
        ):
            raise HTTPException(503, "Offline database or role does not match profile")
        yield conn
    finally:
        await conn.close()


def box():
    try:
        key = os.environ["CRM_OFFLINE_ARTIFACT_KEY"]
        if key == os.getenv("CRM_ATTRIBUTION_IDENTITY_KEY"):
            raise ValueError("Separate keys required")
        return Fernet(key.encode())
    except (KeyError, ValueError):
        raise HTTPException(503, "Offline artifact custody unavailable") from None


async def locked_candidates(conn, ids):
    # Consistent lock order across claims; lock evidence before its revalidation.
    evidence = await conn.fetch(
        """SELECT DISTINCT evidence_reference FROM offline_conversion_eligibility
           WHERE id=ANY($1::uuid[]) AND evidence_reference IS NOT NULL ORDER BY evidence_reference""", ids,
    )
    for row in evidence:
        await lock(conn, row["evidence_reference"])
    opportunities = await conn.fetch(
        """SELECT DISTINCT oportunidad_id FROM conversiones_offline
           WHERE id=ANY($1::uuid[]) ORDER BY oportunidad_id""", ids,
    )
    for row in opportunities:
        await conn.execute("SELECT offline_lock_opportunity($1)", row["oportunidad_id"])
    await conn.fetch("SELECT id FROM conversiones_offline WHERE id=ANY($1::uuid[]) ORDER BY id FOR UPDATE", ids)


async def candidates(conn, ids, provider, batch=None):
    scope, issuer = evidence_context()
    rows = await conn.fetch(
        """SELECT v.*, m.destination_name, c.export_batch_id,
                  a.snapshot->'last_paid_touch'->>'gclid' AS gclid,
                  a.snapshot->'last_paid_touch'->>'msclkid' AS msclkid
           FROM offline_conversion_eligibility v
           JOIN conversiones_offline c ON c.id=v.id
           JOIN offline_manual_actions m ON (m.project,m.provider,m.action)=(v.project,v.provider,v.event_name)
           JOIN webform_attribution a ON a.formulario_id=v.source_form_id
           JOIN webform_attribution_attempts t ON t.submission_id=a.submission_id
           WHERE v.id=ANY($1::uuid[]) AND v.provider=$2 AND t.source_scope=$3
             AND EXISTS (SELECT 1 FROM webform_ads_evidence e WHERE e.submission_id=t.submission_id
                         AND e.provider=v.provider AND e.authority=$4 AND e.purpose='ads_attribution')
             AND (v.provider <> 'google' OR EXISTS (
                 SELECT 1 FROM webform_ads_evidence u WHERE u.submission_id=t.submission_id
                   AND u.provider='google' AND u.authority=$4 AND u.purpose='ads_user_data'))
           ORDER BY v.id""", ids, provider, scope, issuer,
    )
    if len(rows) != len(ids):
        raise HTTPException(409, "Batch is no longer eligible")
    now = await conn.fetchval("SELECT clock_timestamp()")
    items = []
    for row in rows:
        if row["reason"] != ("ALREADY_EXPORTED" if batch else None) or row["export_batch_id"] != batch:
            raise HTTPException(409, "Batch is no longer eligible")
        item = dict(row)
        if provider == "google":
            identity_key = os.getenv("CRM_ATTRIBUTION_IDENTITY_KEY")
            if not identity_key:
                raise HTTPException(503, "Offline identity custody unavailable")
            email = await original_email(conn, row["source_form_id"], {
                os.getenv("CRM_ATTRIBUTION_IDENTITY_KEY_VERSION", "v1"): identity_key,
            }, now)
            domain = email.strip().lower().rpartition("@")[2] if email else ""
            synthetic_email = domain == "example.test"
            forbidden_domain = (domain in {"example.com", "example.net", "example.org", "localhost"}
                                or domain.endswith((".test", ".invalid", ".example", ".localhost")))
            if not email or (not synthetic_email if export_profile() == "qa" else forbidden_domain):
                raise HTTPException(409, "Identifier does not match release profile")
            item["original_email"] = email
        elif (row["msclkid"] or "").startswith("00000000") != (export_profile() == "qa"):
            raise HTTPException(409, "Identifier does not match release profile")
        items.append(item)
    return items


class BatchRequest(BaseModel):
    provider: Provider
    ids: list[UUID]


class ConfirmValue(BaseModel):
    quote_id: UUID
    net_committed_without_tax: Literal[True]


@router.get("/preview")
async def preview(provider: Provider, _access=Depends(operator)):
    scope, issuer = evidence_context()
    async with database() as conn:
        rows = await conn.fetch(
            """SELECT v.id, project, oportunidad_id, source_form_id, event_name, conversion_time, provider,
                      conversion_value::text AS conversion_value, currency,
                      CASE WHEN unsupported.profile_mismatch THEN 'excluded' ELSE status END AS status,
                      CASE WHEN unsupported.profile_mismatch THEN 'CONSENT_NOT_VERIFIABLE' ELSE reason END AS reason,
                      evidence_reference
               FROM offline_conversion_eligibility v
               LEFT JOIN webform_attribution_attempts t ON t.submission_id=v.evidence_reference
               CROSS JOIN LATERAL (
                 SELECT $2='sistenovo-production' AND v.status='pending' AND (
                   t.source_scope IS DISTINCT FROM $2 OR NOT EXISTS (
                     SELECT 1 FROM webform_ads_evidence e WHERE e.submission_id=t.submission_id
                       AND e.provider=v.provider AND e.authority=$3 AND e.purpose='ads_attribution')
                   OR (v.provider='google' AND NOT EXISTS (
                     SELECT 1 FROM webform_ads_evidence u WHERE u.submission_id=t.submission_id
                       AND u.provider='google' AND u.authority=$3 AND u.purpose='ads_user_data'))
                 ) AS profile_mismatch
               ) unsupported
               WHERE provider=$1 OR provider IS NULL
               ORDER BY conversion_time DESC, v.id LIMIT 200""", provider, scope, issuer,
        )
        return {"items": [dict(row) for row in rows]}


async def purge_expired(conn):
    return await conn.fetchval(
        """WITH due AS (
               SELECT id FROM offline_manual_batches
               WHERE expires_at <= clock_timestamp() AND ciphertext IS NOT NULL
               ORDER BY expires_at, id LIMIT 100 FOR UPDATE SKIP LOCKED
           ), cleaned AS (
               UPDATE offline_manual_batches b SET ciphertext=NULL, purged_at=clock_timestamp()
               FROM due WHERE b.id=due.id RETURNING b.id
           ) SELECT count(*) FROM cleaned"""
    )


async def maintain():
    while True:
        try:
            async with database() as conn:
                await purge_expired(conn)
        except (HTTPException, asyncpg.PostgresError, OSError) as exc:
            logging.getLogger(__name__).warning("Offline retention pass failed: %s", type(exc).__name__)
        await asyncio.sleep(30)


@router.get("/batches")
async def history(access=Depends(operator)):
    async with database() as conn:
        return {"items": [dict(row) for row in await conn.fetch(
            """SELECT id, actor, provider, mapping_version, created_at, expires_at, checksum, row_count,
                      delivered_at, blocked_at, released_at, purged_at,
                      CASE WHEN released_at IS NOT NULL THEN 'released'
                           WHEN delivered_at IS NOT NULL AND (blocked_at IS NOT NULL OR revoked OR expires_at <= clock_timestamp())
                             THEN 'reconciliation_required'
                           WHEN revoked THEN 'blocked_revocation'
                           WHEN blocked_at IS NOT NULL THEN 'blocked'
                           WHEN delivered_at IS NOT NULL THEN 'delivery_possible'
                           WHEN expires_at <= clock_timestamp() THEN 'expired_undelivered'
                           ELSE 'generated' END AS delivery_state
               FROM offline_manual_batches b
               CROSS JOIN LATERAL (
                 SELECT EXISTS (SELECT 1 FROM offline_conversion_eligibility v
                                WHERE v.id=ANY(b.conversion_ids) AND v.reason='CONSENT_REVOKED') AS revoked
               ) lifecycle
               WHERE actor=$1 ORDER BY created_at DESC LIMIT 100""", access.subject,
        )]}


async def owned_batch(conn, batch_id, actor):
    batch = await conn.fetchrow("SELECT * FROM offline_manual_batches WHERE id=$1 FOR UPDATE", batch_id)
    if not batch or batch["actor"] != actor:
        raise HTTPException(404, "Batch not found")
    return batch


@router.post("/batches/{batch_id}/recover")
async def recover(batch_id: UUID, access=Depends(operator)):
    async with database() as conn, conn.transaction():
        batch = await owned_batch(conn, batch_id, access.subject)
        if batch["released_at"] or batch["blocked_at"] or batch["delivered_at"]:
            raise HTTPException(409, "Batch cannot be recovered; reconcile any possible delivery")
        if batch["expires_at"] > await conn.fetchval("SELECT clock_timestamp()"):
            raise HTTPException(409, "Batch has not expired")
        ids = batch["conversion_ids"]
        await locked_candidates(conn, ids)
        await candidates(conn, ids, batch["provider"], batch_id)
        await conn.execute("UPDATE conversiones_offline SET export_batch_id=NULL WHERE export_batch_id=$1", batch_id)
        await conn.execute(
            """UPDATE offline_manual_batches SET ciphertext=NULL, released_at=clock_timestamp(),
               purged_at=COALESCE(purged_at,clock_timestamp()) WHERE id=$1""", batch_id,
        )
    return {"id": batch_id, "released": len(ids)}


@router.post("/confirmed-value/{conversion_id}")
async def confirm_value(conversion_id: UUID, body: ConfirmValue, access=Depends(operator)):
    async with database() as conn, conn.transaction():
        await locked_candidates(conn, [conversion_id])
        confirmed = await conn.fetchval(
            """UPDATE conversiones_offline c SET conversion_value=q.quote_value, currency=q.currency,
                      committed_quote_id=q.id, committed_quote_revision=q.offline_value_revision, value_confirmed_by=$3, value_confirmed_at=clock_timestamp()
               FROM presupuestos q
               WHERE c.id=$1 AND c.offline_project='sistenovo' AND c.event_name='Lead_Won'
                 AND c.committed_quote_id IS NULL AND c.export_batch_id IS NULL
                 AND q.id=$2 AND q.oportunidad_id=c.oportunidad_id AND q.status='Accepted'
                 AND q.accepted_at IS NOT NULL AND q.accepted_at <= clock_timestamp()
                 AND q.quote_value >= 0 AND q.currency IN ('EUR','USD')
                 AND to_jsonb(q)->>'is_deleted' IS DISTINCT FROM 'true' AND to_jsonb(q)->>'deleted_at' IS NULL
                 AND EXISTS (SELECT 1 FROM offline_conversion_eligibility v
                             WHERE v.id=c.id AND v.reason IS DISTINCT FROM 'INVALID_COMMERCIAL_EVENT')
                 AND EXISTS (SELECT 1 FROM oportunidades o WHERE o.id=c.oportunidad_id AND o.estado='Ganado')
               RETURNING c.id""", conversion_id, body.quote_id, access.subject,
        )
        if not confirmed:
            raise HTTPException(409, "Accepted committed net quote required")
    return {"id": confirmed}


@router.post("/batches", status_code=201)
async def claim(body: BatchRequest, access=Depends(operator)):
    ids = sorted(set(body.ids))
    if not 1 <= len(ids) <= 100 or len(ids) != len(body.ids):
        raise HTTPException(422, "Invalid conversion selection")
    cipher = box()
    async with database() as conn, conn.transaction():
        await locked_candidates(conn, ids)
        items = await candidates(conn, ids, body.provider)
        try:
            content = serialize(body.provider, items, synthetic=export_profile() == "qa")
        except ValueError:
            raise HTTPException(409, "Unsupported CSV mapping") from None
        batch = uuid4()
        checksum = hashlib.sha256(content).hexdigest()
        now = await conn.fetchval("SELECT clock_timestamp()")
        await conn.execute(
            """INSERT INTO offline_manual_batches
               (id,actor,provider,mapping_version,created_at,expires_at,checksum,row_count,ciphertext,conversion_ids)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)""",
            batch, access.subject, body.provider, VERSION, now, now + timedelta(minutes=15),
            checksum, len(ids), cipher.encrypt(content), ids,
        )
        await conn.execute("UPDATE conversiones_offline SET export_batch_id=$1 WHERE id=ANY($2::uuid[])", batch, ids)
    return {"id": batch, "checksum": checksum, "row_count": len(ids)}


@router.get("/batches/{batch_id}/download")
async def download(batch_id: UUID, access=Depends(operator)):
    cipher = box()
    allowed = False
    async with database() as conn, conn.transaction():
        batch = await owned_batch(conn, batch_id, access.subject)
        if batch["ciphertext"] and not batch["blocked_at"]:
            ids = batch["conversion_ids"]
            await locked_candidates(conn, ids)
            expired = batch["expires_at"] <= await conn.fetchval("SELECT clock_timestamp()")
            if not expired:
                try:
                    items = await candidates(conn, ids, batch["provider"], batch_id)
                    content = cipher.decrypt(batch["ciphertext"])
                    allowed = (batch["mapping_version"] == VERSION
                               and hashlib.sha256(content).hexdigest() == batch["checksum"]
                               and content == serialize(batch["provider"], items, synthetic=export_profile() == "qa"))
                except HTTPException as error:
                    if error.status_code != 409:
                        raise
                except (InvalidToken, ValueError):
                    pass
                expired = batch["expires_at"] <= await conn.fetchval("SELECT clock_timestamp()")
                allowed = allowed and not expired
            if allowed:
                # Record possible delivery before releasing the transaction and handing off bytes.
                await conn.execute(
                    "UPDATE offline_manual_batches SET delivered_at=COALESCE(delivered_at,clock_timestamp()) WHERE id=$1", batch_id,
                )
            else:
                await conn.execute(
                    """UPDATE offline_manual_batches SET ciphertext=NULL, purged_at=clock_timestamp(),
                       blocked_at=CASE WHEN $2 THEN NULL ELSE clock_timestamp() END WHERE id=$1""",
                    batch_id, expired,
                )
    if not allowed:
        raise HTTPException(410, "Artifact unavailable; consult batch delivery history")
    return Response(content, media_type="text/csv", headers={
        "Cache-Control": "no-store",
        "Content-Disposition": f'attachment; filename="sistenovo-{batch_id}.csv"',
        "X-Content-Type-Options": "nosniff",
    })
