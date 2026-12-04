"""Transactional claims in the existing webform receipt lock namespace."""

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import os
import re
import secrets
from urllib.parse import urlsplit

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from .validation import PROVIDERS, TOUCHES, TTL, consent_expiry, declared, instant, public_url, trim_expired

CAPABILITY = re.compile(r"[A-Za-z0-9_-]{43}")
CAPABILITY_TTL = timedelta(hours=1)
DIGEST = re.compile(r"[0-9a-f]{64}")


def qa_origin():
    origin = os.getenv("QA_WEB_ORIGIN")
    if (os.getenv("CRM_ATTRIBUTION_PROFILE") != "qa" or scope() != "sistenovo-qa" or
        not origin or not origin.startswith("https://") or public_url(origin, (), False) != origin):
        return None
    if urlsplit(origin).hostname in {"sistenovo.es", "www.sistenovo.es", "data.sistenovo.es"}:
        return None
    return origin


SNAPSHOT_SOURCE = "browser-snapshot:v1"
PRODUCTION_SCOPE = "sistenovo-production"
PRODUCTION_ORIGINS = frozenset({"https://www.sistenovo.es", "https://sistenovo.es"})


def consent_version():
    return "sistenovo-consent-v2" if scope() == PRODUCTION_SCOPE else "sistenovo-consent-v1"


def supported_origins():
    if os.getenv("CRM_ATTRIBUTION_PROFILE") == "production" and scope() == PRODUCTION_SCOPE:
        return PRODUCTION_ORIGINS
    origin = qa_origin()
    return frozenset({origin}) if origin else frozenset()


def enabled():
    return os.getenv("CRM_ATTRIBUTION_V1_ENABLED") == "1" and bool(supported_origins())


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
            key, trusted_scope, digest(capability), now + CAPABILITY_TTL,
        )
        if not inserted:
            raise HTTPException(409, "Attempt already reserved")
    return capability


async def record_evidence(conn, key, trusted_scope, provider, purpose, state, policy_version,
                          evidence_ref, operator, verified_at, expires_at):
    """Call only from the privileged QA evidence workflow."""
    if trusted_scope != "sistenovo-qa":
        return False
    async with conn.transaction():
        await lock(conn, key)
        if not await conn.fetchval(
            """SELECT 1 FROM webform_attribution_attempts a WHERE a.submission_id=$1 AND a.source_scope=$2
               AND NOT EXISTS (SELECT 1 FROM webform_ads_suppression s WHERE s.submission_id=a.submission_id)""",
            key, trusted_scope,
        ):
            return False
        if state in {"DENIED", "REVOKED", "SUPPRESSED"}:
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
           AND EXISTS (
             SELECT 1 FROM webform_attribution_attempts a WHERE a.submission_id=e.submission_id
             AND ((a.source_scope='sistenovo-qa' AND e.policy_version='sistenovo-consent-v1' AND e.state='VERIFIED' AND e.authority<>'browser-snapshot:v1')
               OR (a.source_scope='sistenovo-production' AND e.policy_version='sistenovo-consent-v2'
                   AND e.state='SNAPSHOT_VALIDATED'
                   AND e.authority='browser-snapshot:v1')))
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
    if row and row["capability_digest"] and row["source_scope"] == trusted_scope and row["expires_at"] > now and hmac.compare_digest(
        bytes(row["capability_digest"]), digest(capability)
    ):
        return row
    return None


async def receipt_status(conn, key, trusted_scope, capability, now):
    async with conn.transaction():
        await lock(conn, key)
        now = max(now, datetime.now(timezone.utc))
        row = await authorized_row(conn, key, trusted_scope, capability, now)
        if not row:
            return "NOT_CONCLUSIVE"
        if await conn.fetchval("SELECT 1 FROM webform_intake_receipts WHERE submission_id=$1", key):
            return "CONFIRMED"
        return "DEFINITIVELY_REJECTED" if row["rejected_at"] else "NOT_CONCLUSIVE"


def snapshot_purposes(snapshot, now):
    if not snapshot:
        return {}
    consent = snapshot["consent"]
    advertising = ("ad_storage", "ad_user_data", "microsoft_ad_storage")
    if (consent["policy_version"] != "sistenovo-consent-v2" or not consent["updated_at"]
        or any(consent[field] != "granted" for field in advertising)
        or consent["analytics_storage"] not in {"granted", "denied"}
        or consent["ad_personalization"] != "denied"
        or instant(consent["updated_at"]) > now or consent_expiry(consent["updated_at"]) <= now
        or any(consent["provider_permissions"][p] != ("granted" if p in {"google", "microsoft"} else "unknown")
               for p in PROVIDERS)):
        return {}
    for name in TOUCHES:
        touch = snapshot[name] or {}
        if any(touch.get(key, "").upper().startswith("TEST_") for key in ("gclid", "gbraid", "wbraid")):
            return {}
        if touch.get("msclkid", "").startswith("00000000"):
            return {}
    return {"google": ("ads_attribution", "ads_user_data"), "microsoft": ("ads_attribution",)}


async def bind_snapshot_evidence(conn, key, snapshot, now):
    purposes = snapshot_purposes(snapshot, now)
    if not purposes or await conn.fetchval(
        "SELECT EXISTS(SELECT 1 FROM webform_ads_suppression WHERE submission_id=$1)", key,
    ):
        return False
    expires = consent_expiry(snapshot["consent"]["updated_at"])
    for provider, entries in purposes.items():
        for purpose in entries:
            await conn.execute(
                """INSERT INTO webform_ads_evidence
                   (submission_id,provider,purpose,state,policy_version,evidence_ref,authority,verified_at,expires_at)
                   VALUES ($1,$2,$3,'SNAPSHOT_VALIDATED','sistenovo-consent-v2',$4,$5,$6,$7)
                   ON CONFLICT (submission_id,provider,purpose) DO NOTHING""",
                key, provider, purpose, str(key), SNAPSHOT_SOURCE, now, expires,
            )
    return True


async def withdraw_known(conn, key, trusted_scope, capability, now):
    if trusted_scope != PRODUCTION_SCOPE:
        return False
    async with conn.transaction():
        await lock(conn, key)
        now = max(now, datetime.now(timezone.utc))
        if not await authorized_row(conn, key, trusted_scope, capability, now):
            return False
        await suppress(conn, key, now)
        return True


async def reserve(conn, key, trusted_scope, capability, digests, commercial, attributed, now):
    """Bind the normalized CRM candidate as well as opaque Lambda digests."""
    if not all(DIGEST.fullmatch(v or "") for v in (digests["input"], digests["commercial"], digests["base"])):
        return {"kind": "NOT_CONCLUSIVE"}
    if digests["attributed"] and not DIGEST.fullmatch(digests["attributed"]):
        return {"kind": "NOT_CONCLUSIVE"}
    async with conn.transaction():
        await lock(conn, key)
        now = max(now, datetime.now(timezone.utc))
        row = await authorized_row(conn, key, trusted_scope, capability, now)
        if not row:
            return {"kind": "NOT_CONCLUSIVE"}
        commercial_fingerprint = fingerprint(commercial)
        if row["commercial_digest"] and (row["commercial_digest"] != digests["commercial"] or
                row["commercial_fingerprint"] != commercial_fingerprint):
            return {"kind": "CONFLICT"}
        receipt = await conn.fetchval(
            "SELECT response::text FROM webform_intake_receipts WHERE submission_id=$1", key,
        )
        if receipt is not None:
            if row["input_digest"] != digests["input"] or row["commercial_digest"] != digests["commercial"]:
                return {"kind": "NOT_CONCLUSIVE"}
            stored = json.loads(receipt)
            if not isinstance(stored.get("contact_id"), str) or not stored["contact_id"]:
                return {"kind": "NOT_CONCLUSIVE"}
            return {"kind": "CONFIRMED", "response": {
                "contact_id": stored["contact_id"], "triage": stored.get("triage"), "replayed": True,
            }}
        if row["rejected_at"]:
            return {"kind": "DEFINITIVELY_REJECTED"}
        snapshot = attributed.attribution if attributed else None
        permitted = trusted_scope != PRODUCTION_SCOPE or (
            not row["input_digest"] and await bind_snapshot_evidence(conn, key, snapshot, now)
            or bool(row["input_digest"]) and bool(snapshot_purposes(snapshot, now))
        )
        use_ads = bool(permitted and snapshot and digests["attributed"] and await may_store(conn, key, snapshot, now))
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
               attributed=$8, commercial_fingerprint=$9 WHERE submission_id=$1""",
            key, digests["input"], digests["commercial"], chosen_digest, body_fingerprint,
            digest(claim), expires_at, use_ads, commercial_fingerprint,
        )
        return {"kind": "REPLAY" if bound else "NEW", "ads": ads_state,
                "claim": claim, "payloadDigest": chosen_digest, "selection": "ATTRIBUTED" if use_ads else "COMMERCIAL"}


async def has_reservation(conn, key):
    # The current binary protects reserved keys even with the feature disabled.
    if await conn.fetchval("SELECT to_regclass('public.webform_attribution_attempts') IS NOT NULL"):
        return bool(await conn.fetchval("SELECT 1 FROM webform_attribution_attempts WHERE submission_id=$1", key))
    return False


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
    if row["attributed"] and (
        (row["source_scope"] == PRODUCTION_SCOPE and not snapshot_purposes(req.attribution, now))
        or not await may_store(conn, key, req.attribution, now)
    ):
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


def live_attribution(snapshot, now, limits, deadlines):
    result = trim_expired(snapshot, now, limits)
    for key in TOUCHES:
        touch = result[key]
        if touch:
            deadline = deadlines.get(touch["provider"] or "general")
            if not deadline or instant(deadline) <= now:
                result[key] = None
    general = deadlines.get("general")
    if not general or instant(general) <= now:
        result["paid_ambiguity_at"] = result["first_visit_at"] = None
    return result


def next_expiry(snapshot, fallback, limits=None, deadlines=None):
    limits, deadlines = limits or {}, deadlines or {}
    dates = []
    for key in TOUCHES:
        if snapshot[key]:
            provider = snapshot[key]["provider"]
            deadline = deadlines.get(provider or "general")
            due = instant(snapshot[key]["captured_at"]) + timedelta(days=limits.get(provider, 90))
            dates.append(min(due, instant(deadline)) if deadline else due)
    for key in ("paid_ambiguity_at", "first_visit_at"):
        if snapshot[key]:
            due = instant(snapshot[key]) + TTL
            dates.append(min(due, instant(deadlines["general"])) if "general" in deadlines else due)
    if snapshot["consent"].get("updated_at"):
        dates.append(consent_expiry(snapshot["consent"]["updated_at"]))
    return min(dates) if dates else fallback


async def evidence_deadlines(conn, key, snapshot, now):
    deadlines = {}
    for p in PROVIDERS:
        if declared(snapshot["consent"], p):
            until = await verified_evidence(conn, key, p, "ads_attribution", now)
            if until:
                deadlines[p] = until.isoformat(timespec="milliseconds")
    if deadlines:
        deadlines["general"] = min(deadlines.values(), key=instant)
    return deadlines


def identity_write_key():
    version = os.getenv("CRM_ATTRIBUTION_IDENTITY_KEY_VERSION", "v1")
    key = os.getenv("CRM_ATTRIBUTION_IDENTITY_KEY")
    if not key or not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", version):
        return None
    try:
        return version, Fernet(key.encode())
    except (ValueError, UnicodeError):
        return None


async def save_snapshot(conn, formulario_id, key, snapshot, email, now):
    limits = retention_limits()
    deadlines = await evidence_deadlines(conn, key, snapshot, now)
    await conn.execute(
        """INSERT INTO webform_attribution(formulario_id,submission_id,snapshot,created_at,next_expiry_at,
                  retention_days,evidence_deadlines)
           VALUES ($1,$2,$3::text::jsonb,$4,$5,$6::text::jsonb,$7::text::jsonb)""",
        formulario_id, key, json.dumps(snapshot), now, next_expiry(snapshot, now, limits, deadlines),
        json.dumps(limits), json.dumps(deadlines),
    )
    write_key = identity_write_key()
    google = any(snapshot[t] and snapshot[t]["provider"] == "google" for t in TOUCHES)
    if write_key and google and snapshot["consent"]["ad_user_data"] == "granted":
        expires = await verified_evidence(conn, key, "google", "ads_user_data", now)
        if expires:
            version, cipher = write_key
            await conn.execute(
                """INSERT INTO webform_original_identity(formulario_id,encrypted_email,expires_at,key_version)
                   VALUES ($1,$2,$3,$4)""", formulario_id, cipher.encrypt(email.encode()),
                min(expires, now + TTL, next_expiry(snapshot, now, limits, deadlines)), version,
            )


async def original_email(conn, formulario_id, identity_keys, now):
    """Private resolver. The authorized operation must recheck before any external use."""
    key = await conn.fetchval("SELECT submission_id FROM webform_attribution WHERE formulario_id=$1", formulario_id)
    if not key:
        return None
    async with conn.transaction():
        await lock(conn, key)
        row = await conn.fetchrow(
            """SELECT i.encrypted_email,i.key_version FROM webform_original_identity i
               WHERE i.formulario_id=$1 AND i.expires_at>$2""", formulario_id, now,
        )
        if not row or not await verified_evidence(conn, key, "google", "ads_user_data", now) or not await verified_evidence(
            conn, key, "google", "ads_attribution", now
        ):
            return None
        key_material = identity_keys.get(row["key_version"])
        if not key_material:
            return None
        try:
            return Fernet(key_material).decrypt(bytes(row["encrypted_email"])).decode()
        except (InvalidToken, ValueError, UnicodeError):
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
                   next_expiry_at='infinity',evidence_deadlines='{}' WHERE submission_id=$1""",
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
                """SELECT formulario_id,snapshot::text,retention_days::text,evidence_deadlines::text FROM webform_attribution
                   WHERE submission_id=$1 AND next_expiry_at <= $2""", key, now,
            )
            if row:
                previous = json.loads(row["snapshot"])
                limits = json.loads(row["retention_days"])
                deadlines = json.loads(row["evidence_deadlines"])
                consent_at = previous["consent"]["updated_at"]
                snapshot = (redacted(previous) if consent_at and consent_expiry(consent_at) <= now
                            else live_attribution(previous, now, limits, deadlines))
                keep = useful(snapshot)
                await conn.execute(
                    """UPDATE webform_attribution SET snapshot=$2::text::jsonb,redacted_at=COALESCE(redacted_at,$3),
                       next_expiry_at=COALESCE($4::timestamptz,'infinity') WHERE submission_id=$1""",
                    key, json.dumps(snapshot if keep else redacted(snapshot)), now,
                    next_expiry(snapshot, now, limits, deadlines) if keep else None,
                )
                if not any(snapshot[t] and snapshot[t]["provider"] == "google" for t in TOUCHES):
                    await conn.execute("DELETE FROM webform_original_identity WHERE formulario_id=$1", row["formulario_id"])
    await conn.execute("DELETE FROM webform_original_identity WHERE expires_at <= $1", now)
    return len(due)


async def close_expired_capabilities(conn, now, limit=100):
    """Bounded compaction preserves a minimal key tombstone against legacy fallback."""
    if not 1 <= limit <= 1000:
        raise ValueError("Invalid cleanup batch")
    rows = await conn.fetch(
        """SELECT submission_id FROM webform_attribution_attempts
          WHERE expires_at<=$1 AND capability_digest IS NOT NULL ORDER BY expires_at LIMIT $2""", now, limit,
    )
    closed = 0
    for row in rows:
        key = row["submission_id"]
        async with conn.transaction():
            await lock(conn, key)
            changed = await conn.fetchval(
                """UPDATE webform_attribution_attempts SET capability_digest=NULL, input_digest=NULL,
                    commercial_digest=NULL,payload_digest=NULL,crm_fingerprint=NULL,claim_digest=NULL,
                    claim_expires_at=NULL,commercial_fingerprint=NULL,capability_closed_at=$2
                   WHERE submission_id=$1 AND expires_at <= $2 AND capability_digest IS NOT NULL RETURNING true""",
                key, now,
            )
            if changed:
                closed += 1
    return closed
