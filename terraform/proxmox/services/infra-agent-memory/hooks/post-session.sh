#!/usr/bin/env bash
# Lifecycle hook: session end.
# Records session outcome using memory.end_session via the public adapter.
set -euo pipefail
export agent="${AI_MEMORY_AGENT:-kimi}"
ws="${AI_MEMORY_WORKSPACE:-platform}"
proj="${AI_MEMORY_PROJECT:-agent-memory-platform}"
session_id="${1:-$(date +%s)}"
outcome="${2:-completed}"
summary="${3:-}"
cd "$(dirname "$0")/../.."
python3 infra-agent-memory/bin/memory-adapter <<REQ
{"jsonrpc":"2.0","id":0,"method":"initialize"}
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory.end_session","arguments":{"workspace":"$ws","project":"$proj","session_id":"$session_id","outcome":"$outcome","summary":"$summary","correlation_id":"lifecycle-$session_id"}}}
REQ
