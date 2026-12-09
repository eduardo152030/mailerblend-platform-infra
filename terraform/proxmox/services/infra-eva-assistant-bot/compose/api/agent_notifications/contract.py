"""Validation and secret redaction for the agent notification contract."""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

EVENTS = {
    "TASK_STARTED", "TASK_PROGRESS", "TASK_COMPLETED", "TASK_FAILED",
    "TASK_BLOCKED", "APPROVAL_REQUIRED", "PR_CREATED", "PR_MERGED",
    "TEST_COMPLETED", "CUSTOM_MESSAGE",
}
SEVERITIES = {"INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"}
DESTINATION_FIELDS = {"chat_id", "recipient", "destination", "telegram_chat_id"}
STRING_LIMITS = {
    "notification_id": 64, "task_id": 128, "agent": 64, "project": 128,
    "environment": 64, "title": 300, "summary": 12000,
    "full_result": 1_000_000, "task_status": 64, "duration": 64,
    "github_issue_url": 2048, "pull_request_url": 2048,
}
URL_FIELDS = {"github_issue_url", "pull_request_url"}
PRIVATE_KEY = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S)
CONNECTION_STRING = re.compile(
    r"(?i)\b(?P<scheme>postgres(?:ql)?(?:\+[a-z0-9]+)?|mysql|mongodb(?:\+srv)?|redis|rediss|amqp|https?)://[^\s:/@]+:[^\s/@]+@"
)
SECRET_PATTERNS = [
    re.compile(r"(?i)(?P<prefix>[\"'](?:password|passwd|token|secret|api[_-]?key|access_token|refresh_token|client_secret|private_key|authorization|cookie|set-cookie|accountkey)[\"']\s*:\s*[\"'])(?P<value>[^\"']*)(?P<suffix>[\"'])"),
    re.compile(r"(?i)(?P<prefix>\b(?:password|passwd|token|secret|secret_key|api[_-]?key|access_token|refresh_token|client_secret|accountkey|aws_secret_access_key)\s*[:=]\s*)(?P<value>[^\s,;]+)"),
    re.compile(r"(?i)(?P<prefix>\b(?:authorization|proxy-authorization)\s*:\s*(?:bearer|basic)\s+)(?P<value>[A-Za-z0-9._~+/=-]+)"),
    re.compile(r"(?i)(?P<prefix>\b(?:cookie|set-cookie)\s*:\s*)(?P<value>[^\r\n]+)"),
    re.compile(r"(?i)(?P<prefix>[?&](?:x-amz-[^=&]+|x-goog-[^=&]+|token|key|signature|sig|secret|password)=)(?P<value>[^&\s]+)"),
    re.compile(r"\b\d{6,12}:[A-Za-z0-9_-]{30,}\b"),
    re.compile(r"\b(?:gh[pousr]|github_pat)_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\b(?:Bearer|Basic)\s+[A-Za-z0-9._~+/=-]{16,}", re.I),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bAIza[0-9A-Za-z_-]{25,}\b"),
    re.compile(r"\b(?:sk-ant-[A-Za-z0-9_-]{16,}|sk-[A-Za-z0-9_-]{20,}|sk_live_[A-Za-z0-9]{16,}|rk_live_[A-Za-z0-9]{16,})\b"),
    re.compile(r"\b(?:xox[baprs]-[A-Za-z0-9-]{10,}|glpat-[A-Za-z0-9_-]{16,}|hf_[A-Za-z0-9]{20,}|npm_[A-Za-z0-9]{20,}|pypi-[A-Za-z0-9_-]{20,}|dop_v1_[a-f0-9]{32,}|whsec_[A-Za-z0-9]{16,})\b"),
    re.compile(r"\bSG\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
]


class ContractError(ValueError):
    """A safe, client-visible validation error."""


def redact(value: str) -> tuple[str, int]:
    count = 0
    value, n = PRIVATE_KEY.subn("[REDACTED PRIVATE KEY]", value)
    count += n
    value, n = CONNECTION_STRING.subn(lambda m: f"{m.group('scheme')}://[REDACTED]@", value)
    count += n
    for pattern in SECRET_PATTERNS:
        def replacement(match: re.Match) -> str:
            nonlocal count
            count += 1
            groups = match.groupdict()
            if "prefix" in groups:
                return groups["prefix"] + "[REDACTED]" + (groups.get("suffix") or "")
            return "[REDACTED]"
        value = pattern.sub(replacement, value)
    return value, count


def valid_url(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        return parsed.scheme in {"http", "https"} and bool(parsed.hostname) and not parsed.username
    except ValueError:
        return False


def iso_time(value: Any, field: str) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or len(value) > 64:
        raise ContractError(f"{field} must be an ISO-8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ContractError(f"{field} must be ISO-8601") from exc
    if parsed.tzinfo is None:
        raise ContractError(f"{field} must include a timezone")
    return parsed.isoformat()


def _string(data: dict, key: str, default: Any = None) -> Any:
    value = data.get(key, default)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ContractError(f"{key} must be a string")
    value = value.strip() if key not in {"summary", "full_result"} else value
    limit = STRING_LIMITS[key]
    if len(value) > limit:
        raise ContractError(f"{key} exceeds {limit} characters")
    return value


def normalize(payload: Any) -> tuple[dict, int]:
    if not isinstance(payload, dict):
        raise ContractError("JSON object required")
    if DESTINATION_FIELDS & payload.keys():
        raise ContractError("notification destination is centrally managed")
    allowed = set(STRING_LIMITS) | {
        "event", "severity", "evidence_links", "start_time", "completion_time",
        "timestamp", "idempotency_key", "report", "delivery_format", "occurrence_id",
    }
    unknown = set(payload) - allowed
    if unknown:
        raise ContractError(f"unsupported fields: {', '.join(sorted(unknown))}")
    event = payload.get("event")
    if not isinstance(event, str) or event not in EVENTS:
        raise ContractError("unsupported event")
    severity = payload.get("severity", "INFO")
    if not isinstance(severity, str) or severity not in SEVERITIES:
        raise ContractError("unsupported severity")
    result = {"notification_id": payload.get("notification_id") or str(uuid4()), "event": event, "severity": severity}
    redactions = 0
    for key in STRING_LIMITS:
        value = _string(payload, key)
        if value is not None:
            value, count = redact(value)
            redactions += count
        result[key] = value
    for key in ("agent", "project", "title"):
        if not result.get(key):
            raise ContractError(f"{key} is required")
    try:
        result["notification_id"] = str(UUID(result["notification_id"]))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ContractError("notification_id must be a valid UUID") from exc
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{1,63}", result["agent"]):
        raise ContractError("invalid agent name")
    if event != "CUSTOM_MESSAGE" and not result.get("task_id"):
        raise ContractError("task_id is required for task events")
    idem = payload.get("idempotency_key")
    if not isinstance(idem, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{8,128}", idem):
        raise ContractError("idempotency_key must be 8-128 safe characters")
    result["idempotency_key"] = idem
    occurrence_id = payload.get("occurrence_id", "")
    if not isinstance(occurrence_id, str) or len(occurrence_id) > 128:
        raise ContractError("occurrence_id must be a string of at most 128 characters")
    result["occurrence_id"] = occurrence_id
    occurrence_identity = f"{result['project']}:{result.get('task_id') or result['notification_id']}:{event}:{occurrence_id}"
    result["occurrence_key"] = hashlib.sha256(occurrence_identity.encode()).hexdigest()
    for key in ("start_time", "completion_time"):
        result[key] = iso_time(payload.get(key), key)
    result["timestamp"] = iso_time(payload.get("timestamp"), "timestamp") or datetime.now(timezone.utc).isoformat()
    links = payload.get("evidence_links", [])
    if not isinstance(links, list) or len(links) > 20:
        raise ContractError("evidence_links must contain at most 20 URLs")
    clean_links = []
    for link in links:
        if not isinstance(link, str) or len(link) > 2048:
            raise ContractError("invalid evidence URL")
        link, count = redact(link)
        redactions += count
        if not valid_url(link):
            raise ContractError("evidence URLs must use http/https")
        clean_links.append(link)
    result["evidence_links"] = clean_links
    for key in URL_FIELDS:
        if result.get(key) and not valid_url(result[key]):
            raise ContractError(f"{key} must use http/https")
    report = payload.get("report")
    if report is not None:
        if not isinstance(report, dict) or set(report) != {"name", "content"}:
            raise ContractError("report requires exactly name and content")
        name, content = report["name"], report["content"]
        if not isinstance(name, str):
            raise ContractError("report name must be a string")
        extension = ".txt" if name.lower().endswith(".txt") else (".md" if name.lower().endswith(".md") else "")
        stem = name[:-len(extension)] if extension else name
        stem, count = redact(stem)
        redactions += count
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", stem) + extension
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,128}\.(?:md|txt)", name):
            raise ContractError("report name must end in .md or .txt")
        if not isinstance(content, str) or not content or len(content.encode()) > 2_000_000:
            raise ContractError("report content must be 1 byte to 2 MB")
        content, count = redact(content)
        redactions += count
        result["report"] = {"name": name, "content": content}
        if not result.get("full_result"):
            result["full_result"] = content
    else:
        result["report"] = None
    delivery_format = payload.get("delivery_format", "AUTO")
    if not isinstance(delivery_format, str) or delivery_format not in {"AUTO", "TEXT", "DOCUMENT"}:
        raise ContractError("delivery_format must be AUTO, TEXT or DOCUMENT")
    result["delivery_format"] = delivery_format
    if result["report"] is None and result.get("full_result") and (
        delivery_format == "DOCUMENT" or (delivery_format == "AUTO" and len(result["full_result"]) > 12000)
    ):
        result["report"] = {"name": "eva-full-result.txt", "content": result["full_result"]}
    if not any((result.get("summary"), result.get("full_result"), result.get("report"))):
        raise ContractError("summary, full_result or report is required")
    return result, redactions


def request_hash(normalized: dict) -> str:
    excluded = {"notification_id", "timestamp", "idempotency_key", "agent", "occurrence_key"}
    comparable = {k: v for k, v in normalized.items() if k not in excluded}
    encoded = json.dumps(comparable, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()
