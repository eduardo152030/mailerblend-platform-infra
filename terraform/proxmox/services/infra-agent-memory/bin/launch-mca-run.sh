#!/usr/bin/env bash
# launch-mca-run.sh --task-id <id> [--workdir DIR] [--prompt TEXT | --prompt-file FILE]
# Local launcher contract for MCA (or --dry-run-command for synthetic tests).
# Prints exactly one JSON line with run_id, run_dir and frozen policy hash.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
exec python3 "$SCRIPT_DIR/launch-agent-run" "$@"
