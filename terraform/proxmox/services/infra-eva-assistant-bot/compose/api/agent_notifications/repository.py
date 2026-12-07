"""Transactional request persistence and idempotency."""
from __future__ import annotations

import json
from sqlalchemy import text


class RateLimitExceeded(RuntimeError):
    pass


class IdempotencyConflict(RuntimeError):
    pass


def public_view(row) -> dict:
    if row is None:
        return {}
    return {
        "notification_id": row["notification_id"], "agent": row["agent_name"],
        "project": row["project_name"], "task_id": row["task_id"],
        "event": row["event_type"], "status": row["status"],
        "attempt_count": row["attempt_count"],
        "telegram_message_ids": row["message_ids"],
        "document_message_id": row["document_message_id"],
        "last_error": row["last_error"], "redaction_count": row["redaction_count"],
        "created_at": row["created_at"].isoformat() if row["created_at"] else None,
        "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
        "delivered_at": row["delivered_at"].isoformat() if row["delivered_at"] else None,
    }


def get_for_agent(db, notification_id: str, agent: str):
    return db.execute(text("""
        SELECT * FROM agent_notifications.requests
        WHERE notification_id=:id AND agent_name=:agent
    """), {"id": notification_id, "agent": agent}).mappings().first()


def _existing(db, agent: str, key: str):
    return db.execute(text("""
        SELECT * FROM agent_notifications.requests
        WHERE agent_name=:agent AND idempotency_key=:key
    """), {"agent": agent, "key": key}).mappings().first()


def enqueue(db, payload: dict, digest: str, redactions: int, per_minute: int):
    existing = _existing(db, payload["agent"], payload["idempotency_key"])
    if existing:
        if existing["request_hash"] != digest:
            raise IdempotencyConflict("idempotency key already has a different payload")
        return existing, True
    count = db.execute(text("""
        SELECT count(*) FROM agent_notifications.requests
        WHERE agent_name=:agent AND created_at >= now() - interval '1 minute'
    """), {"agent": payload["agent"]}).scalar_one()
    if count >= per_minute:
        db.rollback()
        raise RateLimitExceeded("agent request rate exceeded")
    row = db.execute(text("""
        INSERT INTO agent_notifications.requests (
            notification_id, agent_name, idempotency_key, request_hash,
            project_name, task_id, event_type, payload, redaction_count
        ) VALUES (
            :id, :agent, :key, :hash, :project, :task, :event,
            CAST(:payload AS jsonb), :redactions
        )
        ON CONFLICT (agent_name, idempotency_key) DO NOTHING
        RETURNING *
    """), {
        "id": payload["notification_id"], "agent": payload["agent"],
        "key": payload["idempotency_key"], "hash": digest,
        "project": payload["project"], "task": payload["task_id"],
        "event": payload["event"], "payload": json.dumps(payload),
        "redactions": redactions,
    }).mappings().first()
    if row is None:
        existing = _existing(db, payload["agent"], payload["idempotency_key"])
        if existing and existing["request_hash"] == digest:
            db.commit()
            return existing, True
        db.rollback()
        raise IdempotencyConflict("idempotency key already has a different payload")
    db.commit()
    return row, False
