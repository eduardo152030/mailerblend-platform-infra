"""Transactional claims in the existing webform receipt lock namespace."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import re
import secrets

from cryptography.fernet import Fernet
from fastapi import HTTPException

from .validation import PROVIDERS, TOUCHES, TTL, consent_expiry, instant, trim_expired

CAPABILITY = re.compile(r"[A-Za-z0-9_-]{43}")
DIGEST = re.compile(r"[0-9a-f]{64}")


def enabled():
    return os.getenv("CRM_ATTRIBUTION_V1_ENABLED") == "1"


def scope():
    return os.getenv("CRM_ATTRIBUTION_SCOPE")


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def fingerprint(req):
    canonical = json.dumps(req.model_dump(mode="json", exclude_unset=True,
        exclude={"form": {"ip_address", "user_agent"}}), sort_keys=True)
    return digest(canonical).hex()


async def lock(conn, key):
    await conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended('crm:webform:submission:' || $1::text, 0))",
        str(key),
    )


async def issue_attempt(conn, key, trusted_scope, now):
    """Internal bootstrap primitive. An approved public caller is still required."""
    if not trusted_scope:
        raise ValueError("Trusted source scope required")
    capability = secrets.token_urlsafe(32)
    async with conn.transaction():
        await lock(conn, key)
        if await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key):
            raise HTTPException(409, "Attempt already recorded")
        inserted = await conn.fetchval(
            """INSERT INTO webform_attribution_attempts(submission_id,source_scope,capability_digest,expires_at)
               VALUES ($1,$2,$3,$4) ON CONFLICT (submission_id) DO NOTHING RETURNING true""",
            key, trusted_scope, digest(capability), now + timedelta(hours=1),
        )
        if not inserted:
            raise HTTPException(409, "Attempt already reserved")
    return capability


async def record_evidence(conn, key, trusted_scope, provider, purpose, state, policy_version,
                          evidence_ref, operator, verified_at, expires_at):
    """Call only from an approved, privileged evidence workflow."""
    async with conn.transaction():
        await lock(conn, key)
        if not await conn.fetchval(
            """SELECT 1 FROM webform_attribution_attempts a WHERE a.submission_id=$1 AND a.source_scope=$2
               AND NOT EXISTS (SELECT 1 FROM webform_ads_suppression s WHERE s.submission_id=a.submission_id)""",
            key, trusted_scope,
        ):
            return False
        if state in {"REVOKED", "SUPPRESSED"}:
            await suppress(conn, key, verified_at)
            return True
        result = await conn.fetchval(
            """INSERT INTO webform_ads_evidence (submission_id,provider,purpose,state,policy_version,
                   evidence_ref,authority,verified_at,expires_at)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9)
               ON CONFLICT(submission_id,provider,purpose) DO UPDATE SET
                 state=EXCLUDED.state,policy_version=EXCLUDED.policy_version,evidence_ref=EXCLUDED.evidence_ref,
                 authority=EXCLUDED.authority,verified_at=EXCLUDED.verified_at,expires_at=EXCLUDED.expires_at
               WHERE webform_ads_evidence.verified_at < EXCLUDED.verified_at
                 AND webform_ads_evidence.revoked_at IS NULL
               RETURNING true""",
            key, provider, purpose, state, policy_version, evidence_ref, operator, verified_at, expires_at,
        )
        return bool(result)


async def verified_evidence(conn, key, provider, purpose, now):
    return await conn.fetchval(
        """SELECT expires_at FROM webform_ads_evidence e
           WHERE e.submission_id=$1 AND e.provider=$2 AND e.purpose=$3
           AND state='VERIFIED' AND policy_version='sistenovo-consent-v1'
           AND verified_at <= $4 AND expires_at > $4 AND revoked_at IS NULL
           AND NOT EXISTS (SELECT 1 FROM webform_ads_suppression s WHERE s.submission_id=e.submission_id)""",
        key, provider, purpose, now,
    )


async def may_store(conn, key, snapshot, now):
    if not snapshot or not any(snapshot[name] for name in (*TOUCHES, "paid_ambiguity_at")):
        return False
    providers = {snapshot[name]["provider"] for name in TOUCHES if snapshot[name] and snapshot[name]["provider"]}
    # A redacted ambiguity or organic-only snapshot still requires scoped current evidence.
    if not providers:
        for p, status in snapshot["consent"]["provider_permissions"].items():
            if status == "granted" and await verified_evidence(conn, key, p, "ads_attribution", now):
                return True
        return False
    for p in providers:
        if not await verified_evidence(conn, key, p, "ads_attribution", now):
            return False
    return True


async def authorized_row(conn, key, trusted_scope, capability, now):
    if not trusted_scope or not CAPABILITY.fullmatch(capability or ""):
        return None
    row = await conn.fetchrow("SELECT * FROM webform_attribution_attempts WHERE submission_id=$1", key)
    if row and row["source_scope"] == trusted_scope and row["expires_at"] > now and hmac.compare_digest(
        bytes(row["capability_digest"]), digest(capability)
    ):
        return row
    return None


async def receipt_status(conn, key, trusted_scope, capability, now):
    async with conn.transaction():
        await lock(conn, key)
        row = await authorized_row(conn, key, trusted_scope, capability, now)
        if not row:
            return "NOT_CONCLUSIVE"
        if await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key):
            return "CONFIRMED"
        return "DEFINITIVELY_REJECTED" if row["rejected_at"] else "NOT_CONCLUSIVE"


async def reserve(conn, key, trusted_scope, capability, digests, commercial, attributed, now):
    """Bind the normalized CRM candidate as well as opaque Lambda digests."""
    if not all(DIGEST.fullmatch(v or "") for v in (digests["input"], digests["commercial"], digests["base"])):
        return {"kind": "NOT_CONCLUSIVE"}
    if digests["attributed"] and not DIGEST.fullmatch(digests["attributed"]):
        return {"kind": "NOT_CONCLUSIVE"}
    async with conn.transaction():
        await lock(conn, key)
        row = await authorized_row(conn, key, trusted_scope, capability, now)
        if not row:
            return {"kind": "NOT_CONCLUSIVE"}
        if row["commercial_digest"] and row["commercial_digest"] != digests["commercial"]:
            return {"kind": "CONFLICT"}
        if await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key):
            return {"kind": "CONFIRMED"}
        if row["rejected_at"]:
            return {"kind": "DEFINITIVELY_REJECTED"}
        snapshot = attributed.attribution if attributed else None
        use_ads = bool(snapshot and digests["attributed"] and await may_store(conn, key, snapshot, now))
        chosen_digest = digests["attributed"] if use_ads else digests["base"]
        ads_state = "AUTHORIZED" if use_ads else "UNAVAILABLE"
        if not use_ads and await conn.fetchval(
            """SELECT EXISTS(SELECT 1 FROM webform_ads_suppression WHERE submission_id=$1)
               OR EXISTS(SELECT 1 FROM webform_ads_evidence WHERE submission_id=$1
                         AND state IN ('DENIED','REVOKED','SUPPRESSED'))""", key,
        ):
            ads_state = "DENIED"
        body_fingerprint = fingerprint(attributed if use_ads else commercial)
        bound = row["input_digest"] is not None
        if bound and (row["input_digest"] != digests["input"] or row["payload_digest"] != chosen_digest or
                      row["crm_fingerprint"] != body_fingerprint):
            return {"kind": "NOT_CONCLUSIVE"}
        claim = secrets.token_urlsafe(32)
        expires_at = min(row["expires_at"], now + timedelta(seconds=30))
        await conn.execute(
            """UPDATE webform_attribution_attempts SET input_digest=$2, commercial_digest=$3,
               payload_digest=$4, crm_fingerprint=$5, claim_digest=$6, claim_expires_at=$7,
               attributed=$8 WHERE submission_id=$1""",
            key, digests["input"], digests["commercial"], chosen_digest, body_fingerprint,
            digest(claim), expires_at, use_ads,
        )
        return {"kind": "REPLAY" if bound else "NEW", "ads": ads_state,
                "claim": claim, "payloadDigest": chosen_digest, "selection": "ATTRIBUTED" if use_ads else "COMMERCIAL"}


async def accept_claim(conn, key, supplied, req, now):
    """Caller holds the final receipt lock inside the commercial transaction."""
    row = await conn.fetchrow("SELECT * FROM webform_attribution_attempts WHERE submission_id=$1", key)
    if not row and not supplied:
        if "attribution" in req.model_fields_set:
            req.attribution = None
        return False
    if (not row or not supplied or not CAPABILITY.fullmatch(supplied) or row["source_scope"] != scope() or
        row["expires_at"] <= now or row["rejected_at"] or not row["claim_digest"] or
        row["claim_expires_at"] <= now or not hmac.compare_digest(bytes(row["claim_digest"]), digest(supplied)) or
        row["crm_fingerprint"] != fingerprint(req)):
        raise HTTPException(409, "Reconciliation required")
    if row["attributed"] and not await may_store(conn, key, req.attribution, now):
        raise HTTPException(409, "Reconciliation required")
    return bool(row["attributed"])


def useful(snapshot):
    return any(snapshot[key] for key in (*TOUCHES, "paid_ambiguity_at", "first_visit_at"))


def retention_limits():
    value = json.loads(os.getenv("CRM_ATTRIBUTION_PROVIDER_DAYS", "{}"))
    if not isinstance(value, dict) or any(
        key not in PROVIDERS or type(days) is not int or not 1 <= days <= 90 for key, days in value.items()
    ):
        raise ValueError("Invalid attribution retention configuration")
    return value


def next_expiry(snapshot, fallback, limits=None):
    limits = limits or {}
    dates = [
        instant(snapshot[key]["captured_at"]) + timedelta(days=limits.get(snapshot[key]["provider"], 90))
        for key in TOUCHES if snapshot[key]
    ]
    dates += [instant(snapshot[key]) + TTL for key in ("paid_ambiguity_at", "first_visit_at") if snapshot[key]]
    if snapshot["consent"].get("updated_at"):
        dates.append(consent_expiry(snapshot["consent"]["updated_at"]))
    return min(dates) if dates else fallback

async def save_snapshot(conn, formulario_id, key, snapshot, email, now):
    limits = retention_limits()
    await conn.execute(
        """INSERT INTO webform_attribution(formulario_id,submission_id,snapshot,created_at,next_expiry_at,retention_days)
           VALUES ($1,$2,$3::text::jsonb,$4,$5,$6::text::jsonb)""",
        formulario_id, key, json.dumps(snapshot), now, next_expiry(snapshot, now, limits), json.dumps(limits),
    )
    identity_key = os.getenv("CRM_ATTRIBUTION_IDENTITY_KEY")
    google = any(snapshot[t] and snapshot[t]["provider"] == "google" for t in TOUCHES)
    if identity_key and google and snapshot["consent"]["ad_user_data"] == "granted":
        expires = await verified_evidence(conn, key, "google", "ads_user_data", now)
        if expires:
            encrypted = Fernet(identity_key.encode()).encrypt(email.encode())
            await conn.execute(
                "INSERT INTO webform_original_identity VALUES ($1,$2,$3)", formulario_id, encrypted,
                min(expires, next_expiry(snapshot, now, limits)),
            )


async def original_email(conn, formulario_id, identity_key, now):
    """Private, purpose-limited resolver. No handler exposes this function."""
    row = await conn.fetchrow(
        """SELECT i.encrypted_email,a.submission_id FROM webform_original_identity i
           JOIN webform_attribution a USING (formulario_id) WHERE i.formulario_id=$1 AND i.expires_at>$2""",
        formulario_id, now,
    )
    if row and await verified_evidence(conn, row["submission_id"], "google", "ads_user_data", now):
        return Fernet(identity_key).decrypt(bytes(row["encrypted_email"])).decode()
    return None


def redacted(snapshot):
    return {**snapshot, **dict.fromkeys((*TOUCHES, "paid_ambiguity_at", "first_visit_at")),
            "consent": {"ad_storage": "unknown", "analytics_storage": "unknown", "ad_user_data": "unknown",
                "ad_personalization": "unknown", "microsoft_ad_storage": "unknown",
                "updated_at": None, "policy_version": None,
                "provider_permissions": dict.fromkeys(snapshot["consent"]["provider_permissions"], "unknown")}}


async def suppress(conn, key, now):
    async with conn.transaction():
        await lock(conn, key)
        await conn.execute(
            "INSERT INTO webform_ads_suppression VALUES ($1,$2) ON CONFLICT DO NOTHING", key, now,
        )
        await conn.execute("DELETE FROM webform_ads_evidence WHERE submission_id=$1", key)
        row = await conn.fetchrow(
            "SELECT formulario_id,snapshot::text FROM webform_attribution WHERE submission_id=$1", key,
        )
        if row:
            await conn.execute(
                """UPDATE webform_attribution SET snapshot=$2::text::jsonb,redacted_at=COALESCE(redacted_at,$3),
                   next_expiry_at='infinity' WHERE submission_id=$1""",
                key, json.dumps(redacted(json.loads(row["snapshot"]))), now,
            )
            await conn.execute("DELETE FROM webform_original_identity WHERE formulario_id=$1", row["formulario_id"])


async def purge(conn, now, limit=100):
    """Finite job for future approved scheduling. One attempt lock per transaction."""
    due = await conn.fetch(
        "SELECT submission_id FROM webform_attribution WHERE next_expiry_at <= $1 ORDER BY next_expiry_at LIMIT $2",
        now, limit,
    )
    for entry in due:
        key = entry["submission_id"]
        async with conn.transaction():
            await lock(conn, key)
            row = await conn.fetchrow(
                """SELECT formulario_id,snapshot::text,retention_days::text FROM webform_attribution
                   WHERE submission_id=$1 AND next_expiry_at <= $2""", key, now,
            )
            if row:
                previous = json.loads(row["snapshot"])
                limits = json.loads(row["retention_days"])
                consent_at = previous["consent"]["updated_at"]
                snapshot = (redacted(previous) if consent_at and consent_expiry(consent_at) <= now
                            else trim_expired(previous, now, limits))
                keep = useful(snapshot)
                await conn.execute(
                    """UPDATE webform_attribution SET snapshot=$2::text::jsonb,redacted_at=COALESCE(redacted_at,$3),
                       next_expiry_at=COALESCE($4::timestamptz,'infinity') WHERE submission_id=$1""",
                    key, json.dumps(snapshot if keep else redacted(snapshot)), now,
                    next_expiry(snapshot, now, limits) if keep else None,
                )
                if not any(snapshot[t] and snapshot[t]["provider"] == "google" for t in TOUCHES):
                    await conn.execute("DELETE FROM webform_original_identity WHERE formulario_id=$1", row["formulario_id"])
    await conn.execute("DELETE FROM webform_original_identity WHERE expires_at <= $1", now)
    return len(due)
