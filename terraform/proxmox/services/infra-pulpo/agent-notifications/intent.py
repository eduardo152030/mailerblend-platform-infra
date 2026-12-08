"""Persistent opt-in notification intent inside existing Markdown plans/issues."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

BEGIN = "<!-- AGENT_NOTIFICATIONS_INTENT_BEGIN -->"
END = "<!-- AGENT_NOTIFICATIONS_INTENT_END -->"
TERMINAL = {"COMPLETED", "FAILED", "BLOCKED", "CANCELLED"}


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


def should_notify(intent: dict, event: str) -> bool:
    return intent["requested"] is True and intent["status"] not in TERMINAL and event in intent["events"]


def record_delivery(path: str | Path, event: str, notification_id: str, status: str, timestamp: str) -> None:
    intent = load_intent(path)
    intent.setdefault("deliveries", []).append({
        "event": event, "notification_id": notification_id, "status": status, "at": timestamp,
    })
    write_intent(path, intent)


def should_send_periodic(intent: dict, now: str) -> bool:
    periodic = intent.get("periodic") or {}
    return bool(
        periodic.get("enabled") and intent["status"] not in TERMINAL
        and parse_time(now) >= parse_time(periodic["next_due_at"])
    )


def mark_periodic_sent(path: str | Path, timestamp: str) -> None:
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
    intent["status"] = result
    intent["completed_at"] = timestamp
    if intent.get("periodic"):
        intent["periodic"]["enabled"] = False
    write_intent(path, intent)
