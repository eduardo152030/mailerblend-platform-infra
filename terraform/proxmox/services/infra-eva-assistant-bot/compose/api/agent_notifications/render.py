"""Human-readable Telegram rendering with safe fragmentation.

Agent display names come exclusively from the centrally managed identity
registry keyed by the authenticated agent ID; payload fields can never
override them (the contract already rejects unknown fields).
"""
from __future__ import annotations

from .identity import IdentityRegistry, default_registry

ICONS = {
    "TASK_STARTED": "🚀", "TASK_PROGRESS": "🔄", "TASK_COMPLETED": "✅",
    "TASK_FAILED": "❌", "TASK_BLOCKED": "⛔", "APPROVAL_REQUIRED": "🔐",
    "PR_CREATED": "🔀", "PR_MERGED": "🎉", "TEST_COMPLETED": "🧪",
    "CUSTOM_MESSAGE": "💬",
}


def resolve_display(payload: dict, registry: IdentityRegistry | None = None) -> str:
    """Display name of the authenticated emitting agent, never caller-supplied."""
    active = registry if registry is not None else default_registry()
    return active.display_name(str(payload.get("agent", "")))


def report_caption(payload: dict, registry: IdentityRegistry | None = None) -> str:
    """Caption for the separate full-report document, consistent with the message."""
    return f"EVA full report · {resolve_display(payload, registry)} · {payload['notification_id']}"


def render(payload: dict, include_full: bool = True, registry: IdentityRegistry | None = None) -> str:
    lines = [
        "🤖 EVA — AI Agent Notification",
        "",
        f"{ICONS[payload['event']]} {payload['event'].replace('_', ' ')}",
        f"Agent: {resolve_display(payload, registry)}",
        f"Project: {payload['project']}",
    ]
    optional = (
        ("Environment", "environment"), ("Task", "task_id"),
        ("Result", "task_status"), ("Severity", "severity"),
    )
    for label, key in optional:
        if payload.get(key):
            lines.append(f"{label}: {payload[key]}")
    lines.extend(["", payload["title"]])
    if payload.get("summary"):
        lines.extend(["", "Summary:", payload["summary"]])
    if include_full and payload.get("full_result") and (
        not payload.get("report") or payload["full_result"] != payload["report"]["content"]
    ):
        lines.extend(["", "Full result:", payload["full_result"]])
    for label, key in (
        ("Duration", "duration"), ("Pull Request", "pull_request_url"),
        ("GitHub Issue", "github_issue_url"), ("Started", "start_time"),
        ("Completed", "completion_time"),
    ):
        if payload.get(key):
            lines.append(f"{label}: {payload[key]}")
    if payload.get("evidence_links"):
        lines.append("Evidence:")
        lines.extend(f"- {link}" for link in payload["evidence_links"])
    lines.extend([f"Notification: {payload['notification_id']}", f"Timestamp: {payload['timestamp']}"])
    if payload.get("report"):
        lines.append(f"Full report: {payload['report']['name']} (separate document)")
    return "\n".join(lines)


def split_message(text: str, limit: int = 3900) -> list[str]:
    if not 256 <= limit <= 4096:
        raise ValueError("invalid Telegram message limit")
    if not text:
        return [""]
    chunks, remaining = [], text
    allowance = limit - 40
    while len(remaining) > allowance:
        newline = remaining.rfind("\n", 0, allowance)
        space = remaining.rfind(" ", 0, allowance)
        cut = max(newline, space)
        if cut < allowance // 2:
            cut = allowance
        else:
            cut += 1  # Preserve the separator exactly; never strip content.
        chunks.append(remaining[:cut])
        remaining = remaining[cut:]
    chunks.append(remaining)
    if len(chunks) == 1:
        return chunks
    width = len(str(len(chunks)))
    headers = [f"[Part {i + 1:0{width}d}/{len(chunks)}]\n" for i in range(len(chunks))]
    if any(len(header) + len(chunk) > 4096 for header, chunk in zip(headers, chunks)):
        return split_message(text, limit - 100)
    return [header + chunk for header, chunk in zip(headers, chunks)]


def unsplit_message(chunks: list[str]) -> str:
    """Test/audit helper proving lossless payload reconstruction."""
    import re
    return "".join(re.sub(r"^\[Part \d+/\d+\]\n", "", chunk, count=1) for chunk in chunks) if len(chunks) > 1 else (chunks[0] if chunks else "")
