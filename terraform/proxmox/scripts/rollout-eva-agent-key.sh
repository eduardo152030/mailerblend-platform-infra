#!/usr/bin/env bash
# Versioned rollout and recovery for EVA per-agent notification keys (CT622).
# Usage:
#   rollout-eva-agent-key.sh --check --agent codex [--via-pve pve]
#   rollout-eva-agent-key.sh --execute --agent codex --authorized-by <po-ref> \
#       [--via-pve pve] [--install-client-config ~/.config/agent-notify]
#   rollout-eva-agent-key.sh --rollback --agent codex \
#       --backup /opt/infra-eva-assistant-bot/.env.bak.<ts> \
#       --authorized-by <po-ref> [--via-pve pve]
set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
PROVISIONER="$HERE/../services/infra-eva-assistant-bot/agent-notifications/provision-agent-key.py"
COMPOSE_DIR=/opt/infra-eva-assistant-bot
MODE="" AGENT="" AUTHORIZED_BY="" VIA_PVE="pve" BACKUP="" CLIENT_DIR=""
BEFORE="" SUMMARY="" STAGE=""

cleanup() { rm -f "$BEFORE" "$SUMMARY" "$STAGE"; }
trap cleanup EXIT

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
[[ -n "$AGENT" && "$AGENT" =~ ^[a-z0-9][a-z0-9._-]{1,63}$ ]] || { echo "Valid --agent required" >&2; exit 2; }
SSH=(ssh -o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o BatchMode=yes -o ConnectTimeout=10 "$VIA_PVE")

remote() { "${SSH[@]}" "pct exec 622 -- $*"; }
snapshot_unrelated() {
  remote sh -c "'set -e; docker inspect eva-postgres --format \"{{.Id}}\"; docker inspect focalboard --format \"{{.Id}}\"'"
}
recreate_and_wait() {
  remote sh -c "'cd $COMPOSE_DIR && docker compose --project-name eva-storage-recovery -f docker-compose.agent-notifications.yml up -d --no-deps --pull never --force-recreate eva-api eva-agent-notifications >/dev/null'" || return 1
  remote sh -c "'for i in 1 2 3 4 5 6; do
    s=\$(docker inspect eva-api --format \"{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}\")
    [ \"\$s\" = healthy ] && exit 0
    sleep 5
  done
  exit 1'"
}
verify_untouched() {
  local after rc
  after=$(mktemp)
  if snapshot_unrelated > "$after" && diff -u "$1" "$after" >/dev/null; then rc=0; else rc=1; fi
  rm -f "$after"
  return "$rc"
}

if [[ "$MODE" == --check ]]; then
  remote python3 - --agent "$AGENT" --secrets-file "$COMPOSE_DIR/.agent-notifications.secrets" < "$PROVISIONER"
  exit 0
fi

[[ -n "$AUTHORIZED_BY" ]] || { echo "--authorized-by <po-ref> is required for mutations" >&2; exit 2; }
SUMMARY=$(mktemp)
chmod 0600 "$SUMMARY"

if [[ "$MODE" == --rollback ]]; then
  [[ "$BACKUP" =~ ^/opt/infra-eva-assistant-bot/\.env\.bak\.[0-9]{8}-[0-9]{6}(-[0-9]+)?$ ]] || { echo "Invalid backup path" >&2; exit 2; }
  BEFORE=$(mktemp)
  snapshot_unrelated > "$BEFORE"
  remote python3 - --agent "$AGENT" --env-file "$COMPOSE_DIR/.env" \
    --secrets-file "$COMPOSE_DIR/.agent-notifications.secrets" \
    --restore-backup "$BACKUP" --apply < "$PROVISIONER" > "$SUMMARY"
  cat "$SUMMARY"
  recreate_and_wait
  verify_untouched "$BEFORE"
  echo "Surgical rollback applied for $AGENT from $BACKUP (authorized_by=$AUTHORIZED_BY)"
  exit 0
fi

BEFORE=$(mktemp)
snapshot_unrelated > "$BEFORE"
PINNED=$(remote sh -c "'grep ^EVA_BACKEND_IMAGE= $COMPOSE_DIR/.env'")
[[ "$PINNED" =~ ^EVA_BACKEND_IMAGE=eva-backend:sha-[0-9a-f]{40}$ ]] || { echo "Refusing unpinned image" >&2; exit 1; }

if [[ -n "$CLIENT_DIR" ]]; then
  install -d -m 0700 "$CLIENT_DIR"
  STAGE=$(mktemp "$CLIENT_DIR/.config.$AGENT.env.incoming.XXXXXX")
  chmod 0600 "$STAGE"
fi

if ! if [[ -n "$STAGE" ]]; then
  remote python3 - --agent "$AGENT" --env-file "$COMPOSE_DIR/.env" \
    --secrets-file "$COMPOSE_DIR/.agent-notifications.secrets" --emit-client-config "$AGENT" --apply < "$PROVISIONER" > "$STAGE" 2> "$SUMMARY"
else
  remote python3 - --agent "$AGENT" --env-file "$COMPOSE_DIR/.env" \
    --secrets-file "$COMPOSE_DIR/.agent-notifications.secrets" --apply < "$PROVISIONER" > "$SUMMARY"
fi; then
  echo "Provisioning failed; no credential installed" >&2
  exit 1
fi
cat "$SUMMARY"
CREATED_BACKUP=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["agents"][0].get("backup",""))' "$SUMMARY")

if ! recreate_and_wait || ! verify_untouched "$BEFORE"; then
  echo "Health/unrelated-container check failed; rolling back $AGENT to $CREATED_BACKUP" >&2
  [[ -n "$CREATED_BACKUP" ]] && "$0" --rollback --agent "$AGENT" --backup "$CREATED_BACKUP" --authorized-by "$AUTHORIZED_BY" --via-pve "$VIA_PVE"
  exit 1
fi

if [[ -n "$STAGE" ]]; then
  python3 - "$STAGE" "$AGENT" "$CLIENT_DIR/config.$AGENT.env" "$SUMMARY" <<'PY'
import hashlib, json, os, sys
stage, agent, dest, summary_path = sys.argv[1:5]
summary = json.load(open(summary_path))
if not summary.get("ok") or len(summary["agents"]) != 1:
    raise SystemExit("invalid provisioning summary")
expected_fp = summary["agents"][0]["key_sha256_16"]
lines = dict(l.split("=", 1) for l in open(stage).read().splitlines() if "=" in l and not l.startswith("#"))
token = lines.get("AGENT_NOTIFY_TOKEN", "")
if lines.get("AGENT_NOTIFY_AGENT") != agent or not lines.get("AGENT_NOTIFY_URL", "").startswith("https://") or not token:
    raise SystemExit("staged config failed identity/URL validation")
if hashlib.sha256(token.encode()).hexdigest()[:16] != expected_fp:
    raise SystemExit("staged token fingerprint mismatch")
os.replace(stage, dest)
os.chmod(dest, 0o600)
print(f"Installed {dest} (0600, sha256_16={expected_fp})")
PY
fi
echo "Rollout OK for agent=$AGENT backup=$CREATED_BACKUP authorized_by=$AUTHORIZED_BY"
