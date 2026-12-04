"""Atomic, canonical and idempotent LinkedIn lead ingestion."""
import hashlib
import json
import re
from typing import Any, Callable
from urllib.parse import urlsplit

from asyncpg import Connection
from fastapi import HTTPException


def canonical_linkedin_url(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError("linkedin_url must be a non-empty string of at most 500 characters")
    raw = value.strip()
    if not re.match(r"^https?://", raw, re.IGNORECASE):
        raw = "https://" + raw
    parsed = urlsplit(raw)
    host = (parsed.hostname or "").lower().rstrip(".")
    if (parsed.scheme.lower() not in {"http", "https"} or parsed.username or parsed.password
            or not (host == "linkedin.com" or host.endswith(".linkedin.com"))):
        raise ValueError("linkedin_url must use HTTP(S) and a LinkedIn host")
    path = re.sub(r"/{2,}", "/", parsed.path).rstrip("/").lower()
    if not re.fullmatch(r"/in/[^/]+", path):
        raise ValueError("linkedin_url must identify a public /in/ profile")
    return f"https://www.linkedin.com{path}"


def normalized_item(item: Any, index: int) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ValueError(f"Item {index} must be a JSON object")
    normalized = dict(item)
    normalized["linkedin_url"] = canonical_linkedin_url(item.get("linkedin_url"))
    full_name = item.get("full_name")
    if not isinstance(full_name, str) or not full_name.strip() or len(full_name) > 255:
        raise ValueError(f"Item {index} requires a full_name of at most 255 characters")
    normalized["full_name"] = full_name.strip()
    for field in ("title", "company", "location", "pack_candidate", "segment"):
        value = item.get(field)
        if value is not None and not isinstance(value, str):
            raise ValueError(f"Item {index} field {field} must be a string")
        if isinstance(value, str):
            normalized[field] = value.strip()
    return normalized


def stable_hash(value) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


def stored_json(value):
    return json.loads(value) if isinstance(value, str) else value


async def run_import(
    conn: Connection,
    *,
    leads: list[dict[str, Any]],
    auto_classify: bool,
    idempotency_key: str,
    actor_identity: str,
    calculate_score: Callable[[dict[str, Any], str], dict[str, Any]],
    auto_classify_pack: Callable[[dict[str, Any]], str],
) -> dict[str, Any]:
    """Commit the complete batch or preserve all prior state on any failure."""
    if not leads:
        raise HTTPException(400, "No leads provided")
    if len(leads) > 100:
        raise HTTPException(400, "Maximum 100 leads per import")
    try:
        items = [normalized_item(item, index) for index, item in enumerate(leads)]
    except ValueError as error:
        raise HTTPException(400, str(error)) from None
    request_hash = stable_hash({"auto_classify": auto_classify, "leads": items})
    results = {
        "batch_id": None, "contract": "ALL_OR_NOTHING", "atomic": True,
        "total_imported": len(items), "successful": 0, "failed": 0, "duplicates": 0,
        "errors": [], "imported_ids": [], "items": [], "replay": False,
    }

    async with conn.transaction():
        await conn.execute("SELECT pg_advisory_xact_lock(hashtext($1))", actor_identity + ":" + idempotency_key)
        existing_batch = await conn.fetchrow(
            """SELECT * FROM linkedin_import_batches
               WHERE actor_identity=$1 AND idempotency_key=$2""",
            actor_identity, idempotency_key,
        )
        if existing_batch:
            if existing_batch["request_hash"] != request_hash or existing_batch["status"] != "COMPLETED":
                raise HTTPException(409, "Idempotency key belongs to a different or incomplete import")
            replay = dict(stored_json(existing_batch["response"]))
            replay["replay"] = True
            return replay
        batch_id = await conn.fetchval(
            """INSERT INTO linkedin_import_batches(actor_identity,idempotency_key,request_hash)
               VALUES($1,$2,$3) RETURNING id""",
            actor_identity, idempotency_key, request_hash,
        )
        results["batch_id"] = str(batch_id)
        for identity in sorted({item["linkedin_url"] for item in items}):
            await conn.execute("SELECT pg_advisory_xact_lock(hashtext($1))", "lead:" + identity)

        for index, item in enumerate(items):
            identity = item["linkedin_url"]
            item_hash = stable_hash(item)
            existing = await conn.fetchrow(
                "SELECT * FROM linkedin_leads WHERE canonical_url=$1", identity,
            )
            if existing:
                if existing["source_payload_hash"] and existing["source_payload_hash"] != item_hash:
                    raise HTTPException(409, f"Item {index} conflicts with the existing canonical lead")
                lead_id = existing["id"]
                outcome = "DUPLICATE"
                results["duplicates"] += 1
            else:
                pack = item.get("pack_candidate")
                if auto_classify and not pack:
                    pack = auto_classify_pack(item)
                score = calculate_score(item, pack or "NONE")
                lead_id = await conn.fetchval(
                    """INSERT INTO linkedin_leads(
                        linkedin_url,full_name,title,company,location,pack_candidate,segment,
                        lead_score,score_breakdown,canonical_url,source_payload_hash,created_import_batch_id
                    ) VALUES($1,$2,$3,$4,$5,$6,$7,$8,$9::text::jsonb,$10,$11,$12) RETURNING id""",
                    identity, item["full_name"], item.get("title"), item.get("company"),
                    item.get("location"), pack, item.get("segment"), score["score"],
                    json.dumps(score["breakdown"]), identity, item_hash, batch_id,
                )
                await conn.execute(
                    "INSERT INTO linkedin_lead_lifecycle(linkedin_lead_id) VALUES($1)", lead_id,
                )
                outcome = "IMPORTED"
                results["successful"] += 1
                results["imported_ids"].append(str(lead_id))
            await conn.execute(
                """INSERT INTO linkedin_import_items(
                    batch_id,item_index,source_identity,payload_hash,linkedin_lead_id,outcome
                ) VALUES($1,$2,$3,$4,$5,$6)""",
                batch_id, index, identity, item_hash, lead_id, outcome,
            )
            results["items"].append({
                "index": index, "outcome": outcome, "lead_id": str(lead_id), "canonical_url": identity,
            })
        await conn.execute(
            """UPDATE linkedin_import_batches SET response=$2::text::jsonb,
               status='COMPLETED',completed_at=NOW() WHERE id=$1""",
            batch_id, json.dumps(results, separators=(",", ":")),
        )
    return results
