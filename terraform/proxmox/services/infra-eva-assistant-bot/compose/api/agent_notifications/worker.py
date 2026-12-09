"""Persistent outbox worker. No notification content or credentials are logged."""
from __future__ import annotations

import asyncio
import json
import logging
import time
from uuid import uuid4

from sqlalchemy import text

from db import SessionLocal
from integrations import telegram_client as telegram
from .contract import redact
from .identity import IdentityRegistry
from .render import render, report_caption, split_message
from .security import Settings, require_pinned_image_if_configured

LOG = logging.getLogger("agent-notifications")


class LeaseLost(RuntimeError):
    """Another worker recovered/replaced this lease; do not overwrite its state."""


def heartbeat(db, instance_id: str) -> None:
    db.execute(text("""
        INSERT INTO agent_notifications.worker_state(id,instance_id,heartbeat_at,updated_at)
        VALUES ('worker',:instance,now(),now())
        ON CONFLICT (id) DO UPDATE SET instance_id=EXCLUDED.instance_id,
            heartbeat_at=EXCLUDED.heartbeat_at,updated_at=EXCLUDED.updated_at
    """), {"instance": instance_id})
    db.commit()


def owner_chat_id(db, settings: Settings) -> int:
    value = db.execute(text(
        "SELECT telegram_chat_id FROM public.users WHERE telegram_username=:username"
    ), {"username": settings.owner_username}).scalar_one_or_none()
    if value is None:
        raise RuntimeError("configured Telegram owner is not registered")
    return int(value)


def recover_interrupted(db) -> dict:
    unknown = db.execute(text("""
        UPDATE agent_notifications.requests AS r
        SET status='DELIVERY_UNKNOWN', leased_until=NULL, lease_token=NULL,
            last_error='Interrupted while Telegram delivery outcome was unknown', updated_at=now()
        WHERE r.status='PROCESSING' AND r.leased_until < now()
          AND (SELECT a.outcome FROM agent_notifications.attempts a
               WHERE a.notification_id=r.notification_id ORDER BY a.id DESC LIMIT 1)='SENDING'
    """)).rowcount
    retry = db.execute(text("""
        UPDATE agent_notifications.requests
        SET status='RETRYING', leased_until=NULL, lease_token=NULL, next_attempt_at=now(),
            last_error='Recovered interrupted queue item', updated_at=now()
        WHERE status='PROCESSING' AND leased_until < now()
    """)).rowcount
    db.commit()
    return {"unknown": unknown, "retrying": retry}


def claim(db, settings: Settings):
    return db.execute(text("""
        WITH candidate AS (
            SELECT notification_id FROM agent_notifications.requests
            WHERE status IN ('QUEUED','RETRYING') AND next_attempt_at <= now()
              AND failure_count < :max_attempts
            ORDER BY created_at LIMIT 1
            FOR UPDATE SKIP LOCKED
        )
        UPDATE agent_notifications.requests AS r
        SET status='PROCESSING', leased_until=now() + interval '90 seconds',
            lease_token=:lease, updated_at=now()
        FROM candidate WHERE r.notification_id=candidate.notification_id
        RETURNING r.*
    """), {"max_attempts": settings.max_attempts, "lease": str(uuid4())}).mappings().first()


def begin_attempt(db, row, operation: str) -> int:
    result = db.execute(text("""
        UPDATE agent_notifications.requests
        SET attempt_count=attempt_count+1, updated_at=now()
        WHERE notification_id=:id AND lease_token=:lease
        RETURNING attempt_count
    """), {"id": row["notification_id"], "lease": row["lease_token"]})
    if result.rowcount != 1:
        db.rollback()
        raise LeaseLost(row["notification_id"])
    number = result.scalar_one()
    db.execute(text("""
        INSERT INTO agent_notifications.attempts(notification_id,attempt_number,operation,outcome)
        VALUES (:id,:number,:operation,'SENDING')
    """), {"id": row["notification_id"], "number": number, "operation": operation, "lease": row["lease_token"]})
    db.commit()
    return number


def safe_error(response: dict) -> str:
    raw = f"{response.get('error_type','telegram_error')}: {response.get('error','delivery failed')}"
    return redact(raw)[0][:300]


def finish_success(db, row, operation: str, number: int, message_id: str, more: bool):
    if operation == "MESSAGE":
        result = db.execute(text("""
            UPDATE agent_notifications.requests
            SET status=:status, next_chunk_index=next_chunk_index+1,
                message_ids=message_ids || CAST(:ids AS jsonb), failure_count=0,
                leased_until=NULL, lease_token=NULL, last_error=NULL, updated_at=now(),
                delivered_at=CASE WHEN :done THEN now() ELSE delivered_at END
            WHERE notification_id=:id AND lease_token=:lease
        """), {"id": row["notification_id"], "ids": json.dumps([message_id]),
               "status": "QUEUED" if more else "DELIVERED", "done": not more,
               "lease": row["lease_token"]})
    else:
        result = db.execute(text("""
            UPDATE agent_notifications.requests
            SET status='DELIVERED', document_message_id=:message_id, failure_count=0,
                leased_until=NULL, lease_token=NULL, last_error=NULL, updated_at=now(), delivered_at=now()
            WHERE notification_id=:id AND lease_token=:lease
        """), {"id": row["notification_id"], "message_id": message_id,
               "lease": row["lease_token"]})
    if result.rowcount != 1:
        db.rollback()
        raise LeaseLost(row["notification_id"])
    db.execute(text("""
        INSERT INTO agent_notifications.attempts(
            notification_id,attempt_number,operation,outcome,telegram_message_id
        ) VALUES (:id,:number,:operation,'DELIVERED',:message_id)
    """), {"id": row["notification_id"], "number": number, "operation": operation, "message_id": message_id})
    db.commit()


def finish_failure(db, row, operation: str, number: int, response: dict, settings: Settings):
    unknown = response.get("unknown_result") is True
    failures = row["failure_count"] + 1
    retry = response.get("retryable") is True and failures < settings.max_attempts and not unknown
    outcome = "UNKNOWN" if unknown else ("RETRYABLE" if retry else "PERMANENT")
    status = "DELIVERY_UNKNOWN" if unknown else ("RETRYING" if retry else "FAILED")
    delay = response.get("retry_after") or min(300, 5 * 2 ** (failures - 1))
    try:
        delay = max(1, min(3600, int(delay)))
    except (TypeError, ValueError):
        delay = 30
    message = safe_error(response)
    result = db.execute(text("""
        UPDATE agent_notifications.requests
        SET status=:status, failure_count=:failures, leased_until=NULL, lease_token=NULL,
            last_error=:message,
            next_attempt_at=CASE WHEN :retry THEN now() + make_interval(secs => :delay)
                                 ELSE next_attempt_at END,
            updated_at=now()
        WHERE notification_id=:id AND lease_token=:lease
    """), {"id": row["notification_id"], "status": status, "failures": failures,
           "message": message, "retry": retry, "delay": delay, "lease": row["lease_token"]})
    if result.rowcount != 1:
        db.rollback()
        raise LeaseLost(row["notification_id"])
    db.execute(text("""
        INSERT INTO agent_notifications.attempts(
            notification_id,attempt_number,operation,outcome,error_type,error_message,retry_after_seconds
        ) VALUES (:id,:number,:operation,:outcome,:error_type,:message,:delay)
    """), {"id": row["notification_id"], "number": number, "operation": operation,
           "outcome": outcome, "error_type": response.get("error_type", "telegram_error")[:80],
           "message": message, "delay": delay if retry else None})
    db.commit()
    return status


async def process_one(settings: Settings, registry) -> bool:
    db = SessionLocal()
    try:
        row = claim(db, settings)
        if row is None:
            db.rollback()
            return False
        db.commit()
        chat_id = owner_chat_id(db, settings)
        payload = dict(row["payload"])
        chunks = split_message(render(payload, registry=registry))
        index = row["next_chunk_index"]
        operation = "MESSAGE" if index < len(chunks) else "DOCUMENT"
        number = begin_attempt(db, row, operation)
        if operation == "MESSAGE":
            response = await telegram.send_message(chat_id, chunks[index])
        else:
            report = payload.get("report")
            if not report:
                response = {"ok": False, "error_type": "missing_report", "error": "Report payload missing"}
            else:
                response = await telegram.send_document(
                    chat_id, report["name"], report["content"].encode("utf-8"),
                    report_caption(payload, registry),
                )
        result = response.get("result") or {}
        message_id = result.get("message_id")
        if response.get("ok") is True and message_id is not None:
            if operation == "MESSAGE":
                more = index + 1 < len(chunks) or bool(payload.get("report"))
            else:
                more = False
            finish_success(db, row, operation, number, str(message_id), more)
        else:
            if response.get("ok") is True:
                response = {"ok": False, "unknown_result": True, "error_type": "invalid_telegram_response"}
            finish_failure(db, row, operation, number, response, settings)
        await asyncio.sleep(settings.send_interval_seconds)
        return True
    finally:
        db.close()


def cleanup_retention(db, settings: Settings) -> dict:
    purged = db.execute(text("""
        UPDATE agent_notifications.requests
        SET payload=payload - 'summary' - 'full_result' - 'report' - 'title' - 'evidence_links',
            content_purged_at=now(), updated_at=now()
        WHERE content_purged_at IS NULL
          AND status IN ('DELIVERED','FAILED','DELIVERY_UNKNOWN')
          AND created_at < now() - make_interval(days => :days)
    """), {"days": settings.content_retention_days}).rowcount
    deleted = db.execute(text("""
        DELETE FROM agent_notifications.requests
        WHERE status IN ('DELIVERED','FAILED','DELIVERY_UNKNOWN')
          AND created_at < now() - make_interval(days => :days)
    """), {"days": settings.metadata_retention_days}).rowcount
    db.commit()
    return {"content_purged": purged, "metadata_deleted": deleted}


async def delivery_loop(settings: Settings, instance_id: str, registry: IdentityRegistry) -> None:
    db = SessionLocal()
    try:
        recovered = recover_interrupted(db)
        cleanup_retention(db, settings)
    finally:
        db.close()
    LOG.info("agent notification delivery loop started; recovery=%s", recovered)
    last_maintenance = 0.0
    loops = 0
    while True:
        try:
            now = time.monotonic()
            if now - last_maintenance >= settings.recovery_interval_seconds:
                db = SessionLocal()
                try:
                    recovered = recover_interrupted(db)
                    if any(recovered.values()):
                        LOG.info("periodic lease recovery=%s", recovered)
                finally:
                    db.close()
                last_maintenance = now
            worked = await process_one(settings, registry)
            loops += 1
            if loops % 1800 == 0:
                db = SessionLocal()
                try:
                    cleanup_retention(db, settings)
                finally:
                    db.close()
            if not worked:
                await asyncio.sleep(settings.poll_seconds)
        except Exception as exc:
            LOG.error("worker cycle failed: %s", type(exc).__name__)
            await asyncio.sleep(max(5, settings.poll_seconds))


async def heartbeat_loop(settings: Settings, instance_id: str) -> None:
    """Independent of slow Telegram I/O so healthy workers never look stale."""
    while True:
        try:
            db = SessionLocal()
            try:
                heartbeat(db, instance_id)
            finally:
                db.close()
        except Exception as exc:
            LOG.error("worker heartbeat failed: %s", type(exc).__name__)
        await asyncio.sleep(settings.heartbeat_interval_seconds)


async def run() -> None:
    require_pinned_image_if_configured()
    settings = Settings.load()
    settings.require_ready()
    registry = IdentityRegistry.load()
    LOG.info("agent identity registry loaded: %s (version %s)", registry.source, registry.version)
    instance_id = str(uuid4())
    await asyncio.gather(
        delivery_loop(settings, instance_id, registry),
        heartbeat_loop(settings, instance_id),
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(run())
