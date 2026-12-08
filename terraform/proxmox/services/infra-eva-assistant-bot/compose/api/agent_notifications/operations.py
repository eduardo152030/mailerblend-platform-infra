"""Operational readiness and Prometheus metrics for the existing monitoring stack."""
from __future__ import annotations

from sqlalchemy import text
from .security import Settings


def operational_status(db, settings: Settings) -> dict:
    settings.require_ready()
    db.execute(text("SELECT 1"))
    schema = db.execute(text("""
        SELECT to_regclass('agent_notifications.requests') IS NOT NULL
           AND to_regclass('agent_notifications.worker_state') IS NOT NULL
    """)).scalar_one()
    if not schema:
        raise RuntimeError("agent notification schema is not ready")
    row = db.execute(text("""
        SELECT
          (SELECT count(*) FROM agent_notifications.requests
             WHERE status IN ('QUEUED','RETRYING','PROCESSING')) AS queue_depth,
          coalesce((SELECT extract(epoch FROM now()-min(created_at))
             FROM agent_notifications.requests
             WHERE status IN ('QUEUED','RETRYING','PROCESSING')),0) AS oldest_pending_age,
          (SELECT count(*) FROM agent_notifications.requests WHERE status='FAILED') AS failed,
          (SELECT count(*) FROM agent_notifications.requests WHERE status='DELIVERY_UNKNOWN') AS unknown,
          (SELECT extract(epoch FROM now()-heartbeat_at)
             FROM agent_notifications.worker_state WHERE id='worker') AS heartbeat_age
    """)).mappings().first()
    heartbeat_age = float(row["heartbeat_age"]) if row["heartbeat_age"] is not None else None
    ready = heartbeat_age is not None and heartbeat_age <= settings.heartbeat_stale_seconds
    return {
        "ok": ready, "status": "ready" if ready else "not_ready",
        "checks": {"postgresql": True, "schema": True, "worker_heartbeat": ready},
        "metrics": {
            "queue_depth": int(row["queue_depth"]),
            "oldest_pending_age_seconds": round(float(row["oldest_pending_age"]), 3),
            "failed": int(row["failed"]), "delivery_unknown": int(row["unknown"]),
            "worker_heartbeat_age_seconds": heartbeat_age,
        },
    }


def prometheus_text(status: dict) -> str:
    metrics = status["metrics"]
    heartbeat = metrics["worker_heartbeat_age_seconds"]
    heartbeat = -1 if heartbeat is None else heartbeat
    return "\n".join([
        "# HELP eva_agent_notifications_ready Operational readiness (DB, schema and fresh worker heartbeat).",
        "# TYPE eva_agent_notifications_ready gauge",
        f"eva_agent_notifications_ready {1 if status['ok'] else 0}",
        "# TYPE eva_agent_notifications_queue_depth gauge",
        f"eva_agent_notifications_queue_depth {metrics['queue_depth']}",
        "# TYPE eva_agent_notifications_oldest_pending_age_seconds gauge",
        f"eva_agent_notifications_oldest_pending_age_seconds {metrics['oldest_pending_age_seconds']}",
        "# TYPE eva_agent_notifications_failed gauge",
        f"eva_agent_notifications_failed {metrics['failed']}",
        "# TYPE eva_agent_notifications_delivery_unknown gauge",
        f"eva_agent_notifications_delivery_unknown {metrics['delivery_unknown']}",
        "# TYPE eva_agent_notifications_worker_heartbeat_age_seconds gauge",
        f"eva_agent_notifications_worker_heartbeat_age_seconds {heartbeat}",
        "",
    ])
