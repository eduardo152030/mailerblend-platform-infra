"""Persistent opt-in notification intent inside existing Markdown plans/issues."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

BEGIN = "<!-- AGENT_NOTIFICATIONS_INTENT_BEGIN -->"
END = "<!-- AGENT_NOTIFICATIONS_INTENT_END -->"
TERMINAL = {"COMPLETED", "FAILED", "BLOCKED", "CANCELLED"}
RESULT_EVENTS = {"COMPLETED": "TASK_COMPLETED", "FAILED": "TASK_FAILED", "BLOCKED": "TASK_BLOCKED"}
RESULT_EVENT_NAMES = set(RESULT_EVENTS.values())
TERMINAL_EVENTS = RESULT_EVENT_NAMES | {"PR_CREATED", "PR_MERGED", "TEST_COMPLETED", "APPROVAL_REQUIRED", "CUSTOM_MESSAGE"}


def parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("intent timestamps require timezone")
    return parsed


def write_intent(path: str | Path, intent: dict) -> None:
    target = Path(path)
    required = {"requested", "events", "detail", "current_agent", "status"}
    if not required <= intent.keys() or intent["requested"] is not True:
        raise ValueError("explicit notification intent required")
    if not isinstance(intent["events"], list) or not intent["events"]:
        raise ValueError("at least one authorized event required")
    if intent["detail"] not in {"summary", "full_result"}:
        raise ValueError("invalid notification detail")
    intent.setdefault("work_status", intent["status"])
    intent.setdefault("notification_status", "PENDING")
    if not intent.get("task_id"):
        # Stable per plan, without sharing a global default between independent tasks.
        intent["task_id"] = "plan-" + sha256(str(target.resolve()).encode()).hexdigest()[:16]
    intent.setdefault("project", "default-project")
    if intent.get("notification_status") != "CANCELLED":
        intent["notification_status"] = derive_notification_status(intent)
    block = BEGIN + "\n" + json.dumps(intent, indent=2, ensure_ascii=False) + "\n" + END
    text = target.read_text(encoding="utf-8") if target.exists() else "# Task plan\n"
    if BEGIN in text or END in text:
        start, end = text.index(BEGIN), text.index(END) + len(END)
        text = text[:start] + block + text[end:]
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    temporary = target.with_suffix(target.suffix + ".tmp")
    temporary.write_text(text, encoding="utf-8")
    temporary.replace(target)


def load_intent(path: str | Path) -> dict:
    text = Path(path).read_text(encoding="utf-8")
    start, end = text.index(BEGIN) + len(BEGIN), text.index(END)
    intent = json.loads(text[start:end].strip())
    if intent.get("requested") is not True:
        raise ValueError("notifications were not explicitly requested")
    return intent


def compact_plan(path: str | Path) -> None:
    """Simulate context compaction while preserving the durable intent block."""
    target = Path(path)
    intent = load_intent(target)
    target.write_text("# Compacted task plan\n\n" + BEGIN + "\n" + json.dumps(intent, indent=2, ensure_ascii=False) + "\n" + END + "\n", encoding="utf-8")


def handoff_intent(path: str | Path, new_agent: str, timestamp: str) -> None:
    intent = load_intent(path)
    previous = intent["current_agent"]
    intent.setdefault("handoffs", []).append({"from": previous, "to": new_agent, "at": timestamp})
    intent["current_agent"] = new_agent
    write_intent(path, intent)


def occurrence_key(intent: dict, event: str, occurrence: str | None = None) -> str:
    if occurrence is None:
        occurrence = intent.get("occurrence_id", "")
    if event == "TASK_PROGRESS" and intent.get("periodic"):
        occurrence = occurrence or intent["periodic"]["next_due_at"]
    task_id = intent.get("task_id")
    if not task_id:
        raise ValueError("stable intent task_id required")
    identity = f"{intent.get('project','default-project')}:{task_id}:{event}:{occurrence}"
    return sha256(identity.encode()).hexdigest()


def latest_delivery(intent: dict, event: str, occurrence: str | None = None) -> dict | None:
    key = occurrence_key(intent, event, occurrence)
    for delivery in reversed(intent.get("deliveries", [])):
        if delivery.get("occurrence_key") == key or (not delivery.get("occurrence_key") and delivery.get("event") == event):
            return delivery
    return None


def derive_notification_status(intent: dict) -> str:
    """Aggregate applicable event obligations, never one terminal event globally."""
    events = intent.get("events", [])
    work_status = intent.get("work_status", intent.get("status"))
    expected_result = RESULT_EVENTS.get(work_status)
    non_result = [event for event in events if event not in RESULT_EVENT_NAMES and event != "TASK_PROGRESS"]
    applicable = non_result + [event for event in events if event in RESULT_EVENT_NAMES]
    for event in applicable:
        delivery = latest_delivery(intent, event)
        if delivery and delivery.get("status") == "DELIVERY_UNKNOWN":
            return "DELIVERY_UNKNOWN"
    for event in non_result:
        delivery = latest_delivery(intent, event)
        if not delivery or delivery.get("status") != "DELIVERED":
            return "PENDING"
    if any(event in RESULT_EVENT_NAMES for event in events):
        if not expected_result or expected_result not in events:
            return "PENDING" if work_status not in TERMINAL else "DELIVERED"
        delivery = latest_delivery(intent, expected_result)
        if not delivery or delivery.get("status") != "DELIVERED":
            return "PENDING"
    return "DELIVERED"


def notification_action(intent: dict, event: str, occurrence: str | None = None) -> str:
    if not intent.get("requested") or (
        event not in intent.get("events", [])
        and not (event == "TASK_PROGRESS" and (intent.get("periodic") or {}).get("enabled"))
    ):
        return "SKIP"
    previous = latest_delivery(intent, event, occurrence)
    if previous and previous.get("status") == "DELIVERY_UNKNOWN":
        return "RECONCILE"
    if intent.get("notification_status") == "CANCELLED":
        return "SKIP"
    work_status = intent.get("work_status", intent.get("status"))
    if event in RESULT_EVENT_NAMES and RESULT_EVENTS.get(work_status) != event:
        return "SKIP"
    if work_status in TERMINAL and event not in TERMINAL_EVENTS:
        return "SKIP"
    if previous is None:
        return "SEND"
    return "SKIP"


def should_notify(intent: dict, event: str) -> bool:
    return event in intent.get("events", []) and notification_action(intent, event) == "SEND"


def should_reconcile(intent: dict, event: str, occurrence: str | None = None) -> bool:
    return notification_action(intent, event, occurrence) == "RECONCILE"


def pending_notification(intent: dict, event: str, occurrence: str | None = None) -> dict | None:
    previous = latest_delivery(intent, event, occurrence)
    return previous if previous and previous["status"] not in {"DELIVERED", "DELIVERY_UNKNOWN"} else None


def record_delivery(path: str | Path, event: str, notification_id: str, status: str, timestamp: str, reconciled: bool = False) -> dict:
    intent = load_intent(path)
    key = occurrence_key(intent, event)
    existing = latest_delivery(intent, event)
    if existing and existing.get("notification_id") != notification_id and existing.get("status") == "DELIVERED":
        return existing  # Idempotent receipt replay; never duplicate a delivered occurrence.
    if existing and existing.get("status") == "DELIVERY_UNKNOWN" and not reconciled:
        raise ValueError("DELIVERY_UNKNOWN requires explicit reconciliation")
    receipt = {
        "event": event, "occurrence_key": key, "notification_id": notification_id,
        "status": status, "at": timestamp, "reconciled": reconciled,
    }
    if existing:
        if existing.get("status") == "DELIVERED":
            return existing
        existing.update(receipt)
    else:
        intent.setdefault("deliveries", []).append(receipt)
    write_intent(path, intent)
    return receipt


def should_send_periodic(intent: dict, now: str) -> bool:
    periodic = intent.get("periodic") or {}
    previous = latest_delivery(intent, "TASK_PROGRESS")
    if previous and previous.get("status") == "DELIVERY_UNKNOWN":
        return False
    occurrence = intent["periodic"]["next_due_at"]
    return bool(
        periodic.get("enabled") and intent.get("work_status", intent.get("status")) not in TERMINAL
        and notification_action(intent, "TASK_PROGRESS", occurrence) == "SEND"
        and parse_time(now) >= parse_time(periodic["next_due_at"])
    )


def mark_periodic_sent(path: str | Path, timestamp: str, notification_id: str, status: str = "DELIVERED", reconciled: bool = False) -> None:
    intent = load_intent(path)
    record_delivery(path, "TASK_PROGRESS", notification_id, status, timestamp, reconciled)
    if status == "DELIVERY_UNKNOWN":
        return  # Keep the same occurrence due until explicit reconciliation.
    intent = load_intent(path)
    periodic = intent["periodic"]
    interval = int(periodic["interval_seconds"])
    if interval < 60:
        raise ValueError("periodic interval must be at least 60 seconds")
    periodic["last_sent_at"] = timestamp
    periodic["next_due_at"] = (parse_time(timestamp) + timedelta(seconds=interval)).isoformat()
    write_intent(path, intent)


def complete_intent(path: str | Path, result: str, timestamp: str) -> None:
    if result not in TERMINAL:
        raise ValueError("invalid terminal notification state")
    intent = load_intent(path)
    intent["work_status"] = result
    intent["status"] = result  # Backward-compatible work status; notification obligation is separate.
    intent["completed_at"] = timestamp
    if intent.get("periodic"):
        intent["periodic"]["enabled"] = False
    write_intent(path, intent)
