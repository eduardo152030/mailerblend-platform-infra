"""Allowlisted CRM projection; never selects the original identity or raw IDs."""

from datetime import datetime, timedelta, timezone
import json

from app.core.crm_access import crm_auth_enabled

from . import authority
from .validation import TOUCHES, consent_expiry, instant


async def for_forms(conn, ids):
    if not ids or not authority.enabled() or not crm_auth_enabled():
        return {}
    rows = await conn.fetch(
        """SELECT a.formulario_id,a.submission_id,a.snapshot::text,a.retention_days::text,a.evidence_deadlines::text,a.redacted_at,
           EXISTS(SELECT 1 FROM webform_ads_suppression s WHERE s.submission_id=a.submission_id) AS suppressed
           FROM webform_attribution a WHERE formulario_id=ANY($1::uuid[])""", ids,
    )
    now = datetime.now(timezone.utc)
    result = {key: {"formulario_id": key, "status": "NONE"} for key in ids}
    for row in rows:
        snapshot = json.loads(row["snapshot"])
        limits = json.loads(row["retention_days"])
        deadlines = json.loads(row["evidence_deadlines"])
        declared_at = snapshot["consent"]["updated_at"]
        had_data = authority.useful(snapshot)
        live = authority.live_attribution(snapshot, now, limits, deadlines)
        if row["suppressed"] or not had_data and row["redacted_at"]:
            status = "REDACTED"
        elif not any(live[key] for key in (*TOUCHES, "paid_ambiguity_at")) or declared_at and consent_expiry(declared_at) <= now:
            status = "EXPIRED"
        elif not await authority.may_store(conn, row["submission_id"], live, now):
            status = "NOT_VERIFIABLE"
        elif live["paid_ambiguity_at"]:
            status = "AMBIGUOUS"
        else:
            status = "VERIFIED"
        output = {"formulario_id": row["formulario_id"], "status": status, "partially_redacted": bool(row["redacted_at"])}
        if status in {"VERIFIED", "AMBIGUOUS"}:
            for field in TOUCHES:
                touch = live[field]
                if touch:
                    output[field] = {
                        **{k: touch.get(k) for k in (
                            "provider", "acquisition", "utm_campaign", "utm_source", "utm_medium", "captured_at"
                        )},
                        "expires_at": min(instant(deadlines[touch["provider"] or "general"]),
                            instant(touch["captured_at"]) + timedelta(days=limits.get(touch["provider"], 90))),
                    }
        result[row["formulario_id"]] = output
    return result
