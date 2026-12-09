#!/usr/bin/env bash
# Lifecycle hook: session start.
# Writes a structured event page to _events/ using the public MCP adapter.
set -euo pipefail
export agent="${AI_MEMORY_AGENT:-kimi}"
ws="${AI_MEMORY_WORKSPACE:-platform}"
proj="${AI_MEMORY_PROJECT:-agent-memory-platform}"
session_id="${1:-$(date +%s)}"
cd "$(dirname "$0")/../.."
python3 infra-agent-memory/bin/memory-adapter <<REQ
{"jsonrpc":"2.0","id":0,"method":"initialize"}
{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"memory.save_lesson","arguments":{"workspace":"$ws","project":"$proj","path":"hooks/session-$session_id-start.md","title":"Session start: $session_id","body":"Lifecycle hook pre-session fired.","tags":["lifecycle","session-start"],"correlation_id":"lifecycle-$session_id"}}}
REQ
