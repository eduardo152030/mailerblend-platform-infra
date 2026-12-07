#!/usr/bin/env bash
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ENV_FILE=${AGENT_QA_ENV:?private synthetic env file required}
ACTION=${1:-status}
if [ "$ACTION" = init-secrets ]; then
  install -d -m 0700 "$(dirname "$ENV_FILE")"
  if [ ! -f "$ENV_FILE" ]; then
    umask 077
    python3 - <<'PY' > "$ENV_FILE"
import secrets
keys = {
    "AGENT_QA_DB_PASSWORD": secrets.token_urlsafe(32),
    "AGENT_QA_GATEWAY_TOKEN": secrets.token_urlsafe(32),
    "AGENT_QA_CODEX_KEY": secrets.token_urlsafe(32),
    "AGENT_QA_KIMI_KEY": secrets.token_urlsafe(32),
    "AGENT_QA_N8N_DB_PASSWORD": secrets.token_urlsafe(32),
    "AGENT_QA_N8N_ENCRYPTION_KEY": secrets.token_hex(32),
    "AGENT_QA_N8N_OWNER_PASSWORD": "Qa!" + secrets.token_urlsafe(32),
}
for key, value in keys.items():
    print(f"{key}={value}")
print("AGENT_QA_API_IMAGE=pending-build")
PY
  fi
  chmod 0600 "$ENV_FILE"
  printf 'Synthetic QA secrets ready: %s\n' "$ENV_FILE"
  exit 0
fi
COMPOSE=(docker compose --project-name agent-notifications-qa --env-file "$ENV_FILE" -f "$HERE/compose.yml")
cd "$HERE/../../.."
case "$ACTION" in
  build)
    test "${2:-}" = "--commit" || { echo 'build requires --commit SHA' >&2; exit 2; }
    SOURCE_ROOT=$(cd "$HERE/../../../../.." && pwd)
    if source_head=$(git rev-parse HEAD 2>/dev/null); then
        :
    else
        source_head=$(cat "$SOURCE_ROOT/CANDIDATE_SHA")
    fi
    test "${3:-}" = "$source_head" || { echo 'build SHA must equal source manifest/HEAD' >&2; exit 2; }
    tag="eva-agent-notifications:qa-${3:0:12}"
    docker build -t "$tag" services/infra-eva-assistant-bot/compose/api
    ENV_FILE="$ENV_FILE" IMAGE_TAG="$tag" python3 - <<'PY'
import os
from pathlib import Path
path = Path(os.environ["ENV_FILE"])
lines = path.read_text().splitlines()
lines = [line for line in lines if not line.startswith("AGENT_QA_API_IMAGE=")]
lines.append("AGENT_QA_API_IMAGE=" + os.environ["IMAGE_TAG"])
temporary = path.with_suffix(".tmp")
temporary.write_text("\n".join(lines) + "\n")
temporary.chmod(0o600)
temporary.replace(path)
PY
    printf 'AGENT_QA_API_IMAGE=%s\n' "$tag"
    docker image inspect -f 'IMAGE_ID={{.Id}}' "$tag"
    ;;
  up)
    "${COMPOSE[@]}" up -d --no-build postgres mock-telegram agent-api worker n8n-postgres n8n
    ;;
  bootstrap)
    "${COMPOSE[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import e2e; print(e2e.bootstrap_n8n())'
    ;;
  test)
    "${COMPOSE[@]}" run --rm --no-deps e2e
    ;;
  status)
    "${COMPOSE[@]}" ps
    ;;
  stop)
    "${COMPOSE[@]}" stop
    ;;
  reset)
    test "${AGENT_QA_ALLOW_RESET:-}" = agent-notifications-qa-synthetic || { echo 'explicit synthetic AGENT_QA_ALLOW_RESET required' >&2; exit 2; }
    "${COMPOSE[@]}" down --volumes
    ;;
  down)
    test "${AGENT_QA_ALLOW_DOWN:-}" = agent-notifications-qa || { echo 'explicit AGENT_QA_ALLOW_DOWN required' >&2; exit 2; }
    "${COMPOSE[@]}" down --volumes=false
    ;;
  *) echo 'usage: lifecycle.sh init-secrets | build --commit SHA | up | bootstrap | test | status | stop | down | reset' >&2; exit 2;;
esac
