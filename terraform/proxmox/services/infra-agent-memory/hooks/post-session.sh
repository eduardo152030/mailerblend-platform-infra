#!/usr/bin/env bash
set -euo pipefail
export AI_MEMORY_AGENT="${AI_MEMORY_AGENT:-kimi}"
ws="${AI_MEMORY_WORKSPACE:-platform}"
proj="${AI_MEMORY_PROJECT:-agent-memory-platform}"
session_id="${1:-$(date +%s)}"
outcome="${2:-completed}"
summary="${3:-}"
cd "$(dirname "$0")/../.."
python3 - "$ws" "$proj" "$session_id" "$outcome" "$summary" <<'PY' | python3 infra-agent-memory/bin/memory-adapter
import json, sys
ws, proj, session_id, outcome, summary = sys.argv[1:6]
args = {
    "workspace": ws, "project": proj,
    "session_id": session_id, "outcome": outcome, "summary": summary,
    "correlation_id": f"lifecycle-{session_id}",
}
print(json.dumps({"jsonrpc":"2.0","id":0,"method":"initialize"}))
print(json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory.end_session","arguments":args}}))
PY
