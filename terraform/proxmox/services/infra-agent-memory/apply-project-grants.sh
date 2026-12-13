#!/bin/sh
# Reconcile declarative per-agent project grants on CT640 (ai-memory).
# Safe default is --check (dry-run). Pass --apply to apply missing users/grants.
# Run from anywhere; --local executes directly on CT640, otherwise strict SSH is used.
set -eu
cd "$(dirname "$0")"
exec python3 ./bin/memory-grants "$@"
