#!/usr/bin/env bash
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
SHA=$(git rev-parse HEAD)
test -z "$(git status --porcelain)" || { echo 'QA source requires a clean committed worktree' >&2; exit 2; }
test "${1:-}" = --commit && test "${2:-}" = "$SHA" || { echo 'usage: qa-push.sh --commit CURRENT_HEAD_SHA' >&2; exit 2; }
REMOTE_ROOT=/opt/agent-notifications-qa
archive=$(mktemp)
trap 'rm -f -- "$archive"' EXIT
git archive --format=tar "$SHA" > "$archive"
helper=terraform/proxmox/scripts/release-storage.py
remote=$(python3 -c 'import pathlib, shlex, sys
helper, root, sha, size = sys.argv[1:]
print(shlex.join(["pct", "exec", "637", "--", "python3", "-c",
                  pathlib.Path(helper).read_text(), root, "publish", sha, size]))'     "$helper" "$REMOTE_ROOT" "$SHA" "$(stat -c %s "$archive")")
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$HOME/.ssh/known_hosts"     -o BatchMode=yes pve "$remote" < "$archive"
printf 'QA_SOURCE=%s/releases/%s\nQA_COMMIT=%s\n' "$REMOTE_ROOT" "$SHA" "$SHA"
