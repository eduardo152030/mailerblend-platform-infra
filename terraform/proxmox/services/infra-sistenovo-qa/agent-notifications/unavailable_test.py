#!/usr/bin/env python3
"""Runs only while lifecycle has agent-api stopped for the isolated 503 test."""
import json
import os
import subprocess
import e2e

body = e2e.payload(summary="Synthetic 503 propagation while agent-api is stopped")
code, response = e2e.send(body, via_n8n=True)
assert code == 503, {"code": code, "body": response}
env = os.environ.copy()
env.update({"AGENT_NOTIFY_URL": e2e.N8N, "AGENT_NOTIFY_TOKEN": e2e.KEYS["codex"]})
result = subprocess.run([
    "python", "/usr/local/bin/agent-notify", "--agent", "codex",
    "--project", "agent-notifications-qa", "--task-id", "qa-503",
    "--event", "CUSTOM_MESSAGE", "--title", "Synthetic 503", "--summary", "unavailable",
], env=env, text=True, capture_output=True, timeout=35)
cli = json.loads(result.stdout)
assert result.returncode == 1 and cli.get("http_status") == 503, {"exit": result.returncode, "body": cli}
print(json.dumps({"case": "n8n and CLI 503 propagation", "result": "PASS", "webhook": code, "cli": cli["http_status"]}))
