#!/usr/bin/env bash
# wait-mca.sh <task-id> [max_seconds] [idle_seconds] [--run-dir DIR] [options]
# Linux only. Deterministic local wait for MCA; never signals or kills the agent.
# stdout: exactly one JSON line. No raw log content is returned.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
exec python3 "$SCRIPT_DIR/wait-agent" --agent mca "$@"
