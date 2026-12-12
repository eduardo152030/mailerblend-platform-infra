#!/usr/bin/env bash
# Versioned rollout and recovery for EVA per-agent notification keys (CT622).
# Usage:
#   rollout-eva-agent-key.sh --check --agent codex [--via-pve pve]
#   rollout-eva-agent-key.sh --execute --agent codex --authorized-by <po-ref> \
#       [--via-pve pve] [--install-client-config ~/.config/agent-notify]
#   rollout-eva-agent-key.sh --rollback --backup /opt/infra-eva-assistant-bot/.env.bak.<ts> \
#       --authorized-by <po-ref> [--via-pve pve]
set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
PROVISIONER="$HERE/../services/infra-eva-assistant-bot/agent-notifications/provision-agent-key.py"
MODE=""
AGENT=""
AUTHORIZED_BY=""
VIA_PVE="pve"
BACKUP=""
CLIENT_DIR=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check|--execute|--rollback) MODE="$1"; shift ;;
    --agent) AGENT="${2:?}"; shift 2 ;;
    --authorized-by) AUTHORIZED_BY="${2:?}"; shift 2 ;;
    --via-pve) VIA_PVE="${2:?}"; shift 2 ;;
    --backup) BACKUP="${2:?}"; shift 2 ;;
    --install-client-config) CLIENT_DIR="${2:?}"; shift 2 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

[[ -n "$MODE" && -f "$PROVISIONER" ]] || { echo "Missing mode or provisioner" >&2; exit 2; }
if [[ -n "$AGENT" ]]; then
  [[ "$AGENT" =~ ^[a-z0-9][a-z0-9._-]{1,63}$ ]] || { echo "Invalid agent ID" >&2; exit 2; }
fi
SSH=(ssh -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o BatchMode=yes -o ConnectTimeout=10 "$VIA_PVE")

remote() {
  "${SSH[@]}" "pct exec 622 -- $*"
}

recreate_notifications() {
  remote sh -c "'cd /opt/infra-eva-assistant-bot && docker compose --project-name eva-storage-recovery -f docker-compose.agent-notifications.yml up -d --no-deps --pull never --force-recreate eva-api eva-agent-notifications >/dev/null'"
}

wait_healthy() {
  remote sh -c "'for i in 1 2 3 4 5 6; do
    s=\$(docker inspect eva-api --format \"{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}\")
    [ \"\$s\" = healthy ] && exit 0
    sleep 5
  done
  exit 1'"
}

verify_untouched() {
  remote sh -c "'for c in eva-postgres focalboard; do docker inspect \"\$c\" --format \"{{.Id}}\"; done'" > /tmp/.eva-unrelated-check.$$
  diff -u "$1" /tmp/.eva-unrelated-check.$$ >/dev/null
  rm -f /tmp/.eva-unrelated-check.$$
}

if [[ "$MODE" == --check ]]; then
  [[ -n "$AGENT" ]] || exit 2
  remote python3 - --agent "$AGENT" < "$PROVISIONER"
  exit 0
fi

[[ -n "$AUTHORIZED_BY" ]] || { echo "--authorized-by <po-ref> is required for mutations" >&2; exit 2; }

if [[ "$MODE" == --rollback ]]; then
  [[ "$BACKUP" =~ ^/opt/infra-eva-assistant-bot/\.env\.bak\.[0-9]{8}-[0-9]{6}(-[0-9]+)?$ ]] || { echo "Invalid backup path" >&2; exit 2; }
  remote sh -c "'test -f \"$BACKUP\" && cp \"$BACKUP\" /opt/infra-eva-assistant-bot/.env && chmod 0600 /opt/infra-eva-assistant-bot/.env'"
  recreate_notifications
  wait_healthy
  echo "Rollback applied from $BACKUP (authorized_by=$AUTHORIZED_BY)"
  exit 0
fi

[[ -n "$AGENT" ]] || exit 2
BEFORE=$(mktemp)
trap 'rm -f "$BEFORE" /tmp/.eva-unrelated-check.$$' EXIT
remote sh -c "'for c in eva-postgres focalboard; do docker inspect \"\$c\" --format \"{{.Id}}\"; done'" > "$BEFORE"
PINNED=$(remote sh -c "'grep ^EVA_BACKEND_IMAGE= /opt/infra-eva-assistant-bot/.env'")
[[ "$PINNED" =~ ^EVA_BACKEND_IMAGE=eva-backend:sha-[0-9a-f]{40}$ ]] || { echo "Refusing unpinned image" >&2; exit 1; }

STAGE=""
if [[ -n "$CLIENT_DIR" ]]; then
  install -d -m 0700 "$CLIENT_DIR"
  STAGE="$CLIENT_DIR/.config.$AGENT.env.incoming.$$"
  (umask 077; : > "$STAGE")
fi

SUMMARY=$(mktemp)
if ! remote python3 - --agent "$AGENT" --secrets-file /opt/infra-eva-assistant-bot/.agent-notifications.secrets --apply \
    ${CLIENT_DIR:+--emit-client-config "$AGENT"} < "$PROVISIONER" > "${STAGE:-/dev/null}" 2> "$SUMMARY"; then
  cat "$SUMMARY" >&2; rm -f "$SUMMARY"; exit 1
fi
cat "$SUMMARY"
CREATED_BACKUP=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["agents"][0].get("backup",""))' "$SUMMARY")
rm -f "$SUMMARY"

if ! recreate_notifications || ! wait_healthy || ! verify_untouched "$BEFORE"; then
  echo "Health/unrelated-container check failed; rolling back to $CREATED_BACKUP" >&2
  [[ -n "$CREATED_BACKUP" ]] && "$0" --rollback --backup "$CREATED_BACKUP" --authorized-by "$AUTHORIZED_BY" --via-pve "$VIA_PVE"
  [[ -n "$STAGE" ]] && rm -f "$STAGE"
  exit 1
fi

if [[ -n "$STAGE" ]]; then
  python3 - "$STAGE" "$AGENT" "$CLIENT_DIR/config.$AGENT.env" <<'PY'
import hashlib, json, os, sys
stage, agent, dest = sys.argv[1:4]
lines = dict(l.split("=", 1) for l in open(stage).read().splitlines() if "=" in l and not l.startswith("#"))
assert lines.get("AGENT_NOTIFY_AGENT") == agent and lines.get("AGENT_NOTIFY_TOKEN"), "invalid staged config"
os.chmod(stage, 0o600)
os.replace(stage, dest)
print(f"Installed {dest} (0600, sha256_16={hashlib.sha256(lines['AGENT_NOTIFY_TOKEN'].encode()).hexdigest()[:16]})")
PY
fi
echo "Rollout OK for agent=$AGENT backup=$CREATED_BACKUP authorized_by=$AUTHORIZED_BY"
