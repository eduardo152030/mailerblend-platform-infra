#!/usr/bin/env bash
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
SHA=$(git rev-parse HEAD)
test -z "$(git status --porcelain)" || { echo 'QA source requires a clean committed worktree' >&2; exit 2; }
test "${1:-}" = --commit && test "${2:-}" = "$SHA" || { echo 'usage: qa-push.sh --commit CURRENT_HEAD_SHA' >&2; exit 2; }
REMOTE_DIR="/opt/agent-notifications-qa/releases/$SHA"
git archive --format=tar "$SHA" | ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$HOME/.ssh/known_hosts" -o BatchMode=yes pve "pct exec 637 -- sh -c 'set -e; mkdir -p $REMOTE_DIR; tar -xf - -C $REMOTE_DIR; printf \"%s\\n\" $SHA > $REMOTE_DIR/CANDIDATE_SHA; ln -sfn $REMOTE_DIR /opt/agent-notifications-qa/source'"
printf 'QA_SOURCE=%s\nQA_COMMIT=%s\n' "$REMOTE_DIR" "$SHA"
