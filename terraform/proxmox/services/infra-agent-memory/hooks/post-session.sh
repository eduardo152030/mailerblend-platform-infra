#!/usr/bin/env python3
"""Post-session lifecycle hook.

Calls memory.end_session through the public adapter and verifies the JSON-RPC
response. Exits non-zero on any transport or tool-level failure so the caller
can detect an incomplete session.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any


def fail(message: str) -> None:
    print(f"post-session ERROR: {message}", file=sys.stderr)
    sys.exit(1)


def send_requests(adapter_path: Path, requests: list[dict[str, Any]]) -> list[dict[str, Any]]:
    payload = "\n".join(json.dumps(r, ensure_ascii=False) for r in requests) + "\n"
    env = os.environ.copy()
    env.setdefault("AI_MEMORY_AGENT", "kimi")
    try:
        proc = subprocess.run(
            [sys.executable, str(adapter_path)],
            input=payload,
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
    except Exception as exc:
        fail(f"adapter subprocess failed: {exc}")
    responses: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            responses.append(json.loads(line))
        except json.JSONDecodeError as exc:
            fail(f"adapter returned invalid JSON: {line!r} ({exc})")
    if proc.returncode != 0:
        fail(f"adapter exited {proc.returncode}: {proc.stderr.strip()}")
    return responses


def expect_id(response: dict[str, Any], request_id: Any) -> None:
    if response.get("id") != request_id:
        fail(f"response id mismatch: expected {request_id!r}, got {response.get('id')!r}")
    if "error" in response:
        fail(f"JSON-RPC error: {response['error']}")


def expect_tool_success(response: dict[str, Any]) -> None:
    expect_id(response, 1)
    result = response.get("result", {})
    if result.get("isError"):
        content = result.get("content", [{}])
        text = content[0].get("text", "") if content else ""
        fail(f"tool returned isError: {text}")


def main() -> None:
    agent = os.getenv("AI_MEMORY_AGENT", "")
    if not agent:
        fail("AI_MEMORY_AGENT must be set explicitly (no default identity)")
    workspace = os.getenv("AI_MEMORY_WORKSPACE", "")
    project = os.getenv("AI_MEMORY_PROJECT", "")
    if not workspace or not project:
        fail("AI_MEMORY_WORKSPACE and AI_MEMORY_PROJECT must be set (no defaults)")
    if len(sys.argv) < 2:
        fail("usage: post-session.sh <session_id> [outcome] [summary]")
    session_id = sys.argv[1]
    if len(sys.argv) < 3:
        fail("outcome is required: completed|blocked|abandoned (no implicit success)")
    outcome = sys.argv[2]
    summary = sys.argv[3] if len(sys.argv) > 3 else ""
    if outcome not in ("completed", "blocked", "abandoned"):
        fail(f"invalid outcome {outcome!r}; must be completed|blocked|abandoned")

    script_dir = Path(__file__).resolve().parent
    adapter_path = (script_dir / ".." / "bin" / "memory-adapter").resolve()
    if not adapter_path.exists():
        fail(f"adapter not found: {adapter_path}")

    correlation_id = f"lifecycle-{session_id}"
    requests: list[dict[str, Any]] = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize"},
        {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
            "name": "memory.end_session",
            "arguments": {
                "workspace": workspace,
                "project": project,
                "session_id": session_id,
                "outcome": outcome,
                "summary": summary,
                "correlation_id": correlation_id,
            },
        }},
    ]
    responses = send_requests(adapter_path, requests)
    if len(responses) < 2:
        fail(f"expected 2 responses, got {len(responses)}")
    expect_id(responses[0], 0)
    expect_tool_success(responses[1])
    print(json.dumps({"ok": True, "session_id": session_id, "outcome": outcome, "agent": agent, "correlation_id": correlation_id}))


if __name__ == "__main__":
    main()
