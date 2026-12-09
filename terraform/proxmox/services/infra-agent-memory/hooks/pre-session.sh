#!/usr/bin/env bash
set -euo pipefail
export AI_MEMORY_AGENT="${AI_MEMORY_AGENT:-kimi}"
ws="${AI_MEMORY_WORKSPACE:-platform}"
proj="${AI_MEMORY_PROJECT:-agent-memory-platform}"
session_id="${1:-$(date +%s)}"
cd "$(dirname "$0")/../.."
python3 - "$ws" "$proj" "$session_id" <<'PY' | python3 infra-agent-memory/bin/memory-adapter
import json, sys
ws, proj, session_id = sys.argv[1:4]
args = {
    "workspace": ws, "project": proj,
    "path": f"hooks/session-{session_id}-start.md",
    "title": f"Session start: {session_id}",
    "body": "Lifecycle hook pre-session fired.",
    "tags": ["lifecycle", "session-start"],
    "correlation_id": f"lifecycle-{session_id}",
}
print(json.dumps({"jsonrpc":"2.0","id":0,"method":"initialize"}))
print(json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory.save_lesson","arguments":args}}))
PY
