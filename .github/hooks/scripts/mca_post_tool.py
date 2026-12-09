#!/usr/bin/env python3
"""Privacy-minimized Local PostToolUse audit; exactly one JSON object on stdout."""
from __future__ import annotations

import json
import os
import stat
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PATH_KEYS = {"path", "filepath", "file", "targetpath", "notebookpath", "uri", "files"}
EXECUTE_MARKERS = ("execute", "terminal", "shell", "bash")


def paths(value) -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = key.replace("_", "").lower()
            if normalized in PATH_KEYS and isinstance(item, str):
                found.append(item)
            elif isinstance(item, (dict, list)):
                found.extend(paths(item))
    elif isinstance(value, list):
        for item in value:
            found.extend(paths(item))
    return found


def safe_target(tool_name: str, tool_input) -> str:
    if any(marker in tool_name.lower() for marker in EXECUTE_MARKERS):
        return "terminal(arguments omitted)"
    safe: list[str] = []
    for raw in paths(tool_input)[:5]:
        if raw.startswith("file://"):
            raw = raw[7:]
        candidate = Path(raw.replace("${workspaceFolder}", str(ROOT))).expanduser()
        if not candidate.is_absolute():
            candidate = ROOT / candidate
        try:
            relative = candidate.resolve(strict=False).relative_to(ROOT).as_posix()
        except ValueError:
            safe.append("outside-repository(path omitted)")
            continue
        lowered = relative.lower()
        if any(word in lowered for word in ("secret", "credential", "token", ".env", "api-key")):
            safe.append("sensitive-path(redacted)")
        else:
            safe.append(relative[:300])
    return ",".join(safe) if safe else "unspecified(arguments omitted)"


def main() -> None:
    try:
        event = json.load(sys.stdin)
        if not isinstance(event, dict) or not isinstance(event.get("tool_name"), str):
            raise ValueError("Local PostToolUse tool_name is required")
        record = {
            "timestamp": event.get("timestamp") or datetime.now(timezone.utc).isoformat(),
            "event": "PostToolUse",
            "tool": event["tool_name"][:160],
            "target": safe_target(event["tool_name"], event.get("tool_input", {})),
        }
        audit = ROOT / ".mca" / "audit.log"
        audit.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(audit, flags, 0o600)
        try:
            if not stat.S_ISREG(os.fstat(descriptor).st_mode):
                raise ValueError("Audit target must be a regular file")
            os.fchmod(descriptor, 0o600)
        except Exception:
            os.close(descriptor)
            raise
        with os.fdopen(descriptor, "a", encoding="utf-8") as stream:
            stream.write(json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n")
    except Exception as exc:
        print(f"mca_post_tool: {type(exc).__name__}: {exc}", file=sys.stderr)
    sys.stdout.write("{}\n")


if __name__ == "__main__":
    main()
