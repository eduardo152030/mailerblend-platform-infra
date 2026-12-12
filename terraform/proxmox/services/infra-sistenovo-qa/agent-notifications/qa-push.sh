#!/usr/bin/env bash
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
SHA=$(git rev-parse HEAD)
test -z "$(git status --porcelain)" || { echo 'QA source requires a clean committed worktree' >&2; exit 2; }
test "${1:-}" = --commit && test "${2:-}" = "$SHA" || { echo 'usage: qa-push.sh --commit CURRENT_HEAD_SHA' >&2; exit 2; }
REMOTE_ROOT=/opt/agent-notifications-qa
helper=terraform/proxmox/scripts/release-storage.py
# Estimate conservatively from tracked blobs before writing the runner archive.
required=$(git ls-tree -lr "$SHA" | awk '$2 == "blob" { bytes += $4 + 2048 } END { printf "%.0f", bytes + 10240 }')
python3 "$helper" "${TMPDIR:-/tmp}" space --bytes "$required"
archive=$(mktemp)
trap 'rm -f -- "$archive"' EXIT
git archive --format=tar "$SHA" > "$archive"
remote=$(python3 -c 'import pathlib, shlex, sys
helper, root, sha, size, keep, health_source, budget = sys.argv[1:]
print(shlex.join(["pct", "exec", "637", "--", "env", "AGENT_QA_ENV=" + root + "/private/qa.env",
                  "IAC_RELEASE_BUDGET_MIB=" + budget, "python3", "-c", pathlib.Path(helper).read_text(), root, "publish", sha, size,
                  "--keep", keep, "--docker", "--health-script", health_source,
                  "--health-empty-project", "agent-notifications-qa", "--pin-legacy-source"]))'     "$helper" "$REMOTE_ROOT" "$SHA" "$(stat -c %s "$archive")" "${IAC_RELEASE_KEEP:-2}" \
    "$REMOTE_ROOT/active/terraform/proxmox/services/infra-sistenovo-qa/agent-notifications/health.sh" \
    "${IAC_RELEASE_BUDGET_MIB:-2048}")
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile="$HOME/.ssh/known_hosts"     -o BatchMode=yes pve "$remote" < "$archive"
printf 'QA_SOURCE=%s/releases/%s\nQA_COMMIT=%s\n' "$REMOTE_ROOT" "$SHA" "$SHA"
