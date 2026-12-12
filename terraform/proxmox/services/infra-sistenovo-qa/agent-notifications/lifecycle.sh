#!/usr/bin/env bash
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd -P)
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
    "AGENT_QA_MONITORING_TOKEN": secrets.token_urlsafe(32),
    "AGENT_QA_CODEX_KEY": secrets.token_urlsafe(32),
    "AGENT_QA_KIMI_KEY": secrets.token_urlsafe(32),
    "AGENT_QA_CLINE_KEY": secrets.token_urlsafe(32),
    "AGENT_QA_N8N_DB_PASSWORD": secrets.token_urlsafe(32),
    "AGENT_QA_N8N_ENCRYPTION_KEY": secrets.token_hex(32),
    "AGENT_QA_N8N_OWNER_PASSWORD": "Qa!" + secrets.token_urlsafe(32),
}
for key, value in keys.items():
    print(f"{key}={value}")
print("AGENT_QA_API_IMAGE=pending-build")
PY
  fi
  if ! grep -q '^AGENT_QA_MONITORING_TOKEN=' "$ENV_FILE"; then
    python3 -c 'import secrets; print("AGENT_QA_MONITORING_TOKEN=" + secrets.token_urlsafe(32))' >> "$ENV_FILE"
  fi
  if ! grep -q '^AGENT_QA_CLINE_KEY=' "$ENV_FILE"; then
    python3 -c 'import secrets; print("AGENT_QA_CLINE_KEY=" + secrets.token_urlsafe(32))' >> "$ENV_FILE"
  fi
  if ! grep -q '^AGENT_QA_MACAI_KEY=' "$ENV_FILE"; then
    python3 -c 'import secrets; print("AGENT_QA_MACAI_KEY=" + secrets.token_urlsafe(32))' >> "$ENV_FILE"
  fi
  chmod 0600 "$ENV_FILE"
  printf 'Synthetic QA secrets ready: %s\n' "$ENV_FILE"
  exit 0
fi
COMPOSE=(docker compose --project-name agent-notifications-qa --env-file "$ENV_FILE" -f "$HERE/compose.yml")
REAL_ENV=${AGENT_QA_REAL_ENV:-/opt/agent-notifications-qa/private/real.env}
COMPOSE_REAL=(docker compose --project-name agent-notifications-qa --env-file "$ENV_FILE" --env-file "$REAL_ENV" -f "$HERE/compose.yml" -f "$HERE/compose.real.yml")
COMPOSE_MONITORING=(docker compose --project-name agent-notifications-qa --env-file "$ENV_FILE" -f "$HERE/compose.yml" -f "$HERE/monitoring/service.yml")
COMPOSE_AGENT_ACCEPTANCE=(docker compose --project-name agent-notifications-qa --env-file "$ENV_FILE" -f "$HERE/compose.yml" -f "$HERE/compose.agent-acceptance.yml")
cd "$HERE/../../.."
SOURCE_ROOT=$(cd "$HERE/../../../../.." && pwd -P)
STORAGE=(python3 "$PWD/scripts/release-storage.py")
QA_ROOT=/opt/agent-notifications-qa
QA_SERVICES=(postgres mock-telegram agent-api worker n8n-postgres n8n)
MANAGED=false
if [[ "$SOURCE_ROOT" == "$QA_ROOT"/releases/* ]]; then
    MANAGED=true
    exec 9>"$QA_ROOT/.lifecycle.lock"
    flock 9
fi
retire_qa_images() {
    local tag image container ids listing current
    local -a obsolete=()
    local -A protected=()
    current=$(sed -n 's/^AGENT_QA_API_IMAGE=//p' "$ENV_FILE")
    protected["${current:-pending-build}"]=1
    for release in "$QA_ROOT"/releases/*; do
        if [[ -d "$release" && "${release##*/}" =~ ^[0-9a-f]{40}$ ]]; then
            local sha=${release##*/}
            protected["eva-agent-notifications:qa-${sha:0:12}"]=1
            protected["eva-agent-notifications:qa-$sha"]=1
        fi
    done
    ids=$(docker ps -aq)
    local -A used=()
    for container in $ids; do
        image=$(docker inspect -f '{{.Image}}' "$container")
        used["$image"]=1
    done
    listing=$(docker image ls --no-trunc --filter label=com.mailerblend.lifecycle=agent-notifications-qa \
        --format '{{.Repository}}:{{.Tag}} {{.ID}}' eva-agent-notifications)
    while read -r tag image; do
        if [[ "$tag" =~ ^eva-agent-notifications:qa-[0-9a-f]{40}$ &&
              -z "${protected[$tag]:-}" && -z "${used[$image]:-}" ]]; then
            obsolete+=("$tag")
        fi
    done <<< "$listing"
    if (( ${#obsolete[@]} )); then
        bash "$HERE/health.sh"
        local result=0
        docker image rm -- "${obsolete[@]}" || result=$?
        bash "$HERE/health.sh"
        return "$result"
    fi
}
set_qa_image() {
    ENV_FILE="$ENV_FILE" IMAGE_TAG="$1" python3 - <<'PY'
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
}

monitoring_up() {
    "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring.render_config'
    "${COMPOSE_MONITORING[@]}" up -d --no-build prometheus
    "${COMPOSE_MONITORING[@]}" exec -T prometheus promtool check config /generated/prometheus.yml
    "${COMPOSE_MONITORING[@]}" exec -T prometheus promtool check rules /generated/alerts.yml
}

monitoring_case() {
    case "${1:?monitoring case required}" in
      baseline) "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' baseline;;
      worker-down) "${COMPOSE_MONITORING[@]}" stop worker; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' worker-down; "${COMPOSE_MONITORING[@]}" up -d --no-build worker; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' worker-recovered;;
      api-down) "${COMPOSE_MONITORING[@]}" stop agent-api; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' api-down; "${COMPOSE_MONITORING[@]}" up -d --no-build agent-api; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' api-recovered;;
      db-down) "${COMPOSE_MONITORING[@]}" stop postgres; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' db-down; "${COMPOSE_MONITORING[@]}" up -d --no-build postgres; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' db-recovered;;
      backlog) "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' backlog; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' backlog-recovered;;
      failed) "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' failed; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' failed-recovered;;
      unknown) "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' unknown; "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' unknown-recovered;;
      slow-document) "${COMPOSE_MONITORING[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import monitoring_acceptance; monitoring_acceptance.main()' slow-document;;
      *) echo 'unknown monitoring case' >&2; exit 2;;
    esac
}

case "$ACTION" in
  build)
    test "${2:-}" = "--commit" || { echo 'build requires --commit SHA' >&2; exit 2; }
    "${STORAGE[@]}" "$HERE" space --docker
    if source_head=$(git rev-parse HEAD 2>/dev/null); then
        :
    else
        source_head=$(cat "$SOURCE_ROOT/CANDIDATE_SHA")
    fi
    test "${3:-}" = "$source_head" || { echo 'build SHA must equal source manifest/HEAD' >&2; exit 2; }
    if $MANAGED; then retire_qa_images; fi
    tag="eva-agent-notifications:qa-${3}"
    result=0
    if $MANAGED && [[ "$(hostname)" == infra-sistenovo-qa ]]; then
      bash "$HERE/docker-maintenance.sh" build "$tag" || result=$?
    else
      docker build --label com.mailerblend.lifecycle=agent-notifications-qa -t "$tag" services/infra-eva-assistant-bot/compose/api || result=$?
    fi
    "${STORAGE[@]}" "$HERE" space --docker
    if (( result )); then exit "$result"; fi
    set_qa_image "$tag"
    printf 'AGENT_QA_API_IMAGE=%s\n' "$tag"
    docker image inspect -f 'IMAGE_ID={{.Id}}' "$tag"
    ;;
  up)
    "${STORAGE[@]}" "$HERE" space --docker
    "${COMPOSE[@]}" up -d --no-build --wait --wait-timeout 120 "${QA_SERVICES[@]}"
    "${STORAGE[@]}" "$HERE" space --docker
    if $MANAGED; then
      "${STORAGE[@]}" "$QA_ROOT" retain --docker --activate "$SOURCE_ROOT" -- bash "$HERE/health.sh"
      retire_qa_images
    else
      bash "$HERE/health.sh"
    fi
    ;;
  rollback)
    $MANAGED || { echo 'rollback requires a published QA release' >&2; exit 2; }
    [[ $# == 4 && "$2" =~ ^[0-9a-f]{40}$ && "$3" =~ ^eva-agent-notifications:qa-[0-9a-f]{12,40}$ &&
       "$4" =~ ^sha256:[0-9a-f]{64}$ ]]
    rollback_root="$QA_ROOT/releases/$2"
    [[ "$(readlink -f "$QA_ROOT/previous")" == "$rollback_root" ]]
    [[ "$(docker image inspect -f '{{.Id}}' "$3")" == "$4" ]]
    rollback_compose="$rollback_root/terraform/proxmox/services/infra-sistenovo-qa/agent-notifications/compose.yml"
    test -f "$rollback_compose"
    set_qa_image "$3"
    docker compose --project-name agent-notifications-qa --env-file "$ENV_FILE" -f "$rollback_compose" \
      up -d --no-build --wait --wait-timeout 120 "${QA_SERVICES[@]}"
    for service in agent-api worker mock-telegram; do
      container=$("${COMPOSE[@]}" ps -q "$service")
      [[ "$(docker inspect -f '{{.Image}}' "$container")" == "$4" ]]
    done
    "${STORAGE[@]}" "$QA_ROOT" retain --docker --activate "$rollback_root" -- bash "$HERE/health.sh"
    ;;
  test-503)
    "${COMPOSE[@]}" stop agent-api
    trap '"${COMPOSE[@]}" up -d --no-build agent-api' EXIT
    "${COMPOSE[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import unavailable_test'
    ;;
  agent-acceptance-up)
    "${COMPOSE_AGENT_ACCEPTANCE[@]}" up -d --no-build n8n
    ;;
  agent-acceptance-down)
    "${COMPOSE[@]}" up -d --no-build n8n
    ;;
  monitoring-up) monitoring_up ;;
  monitoring-case) monitoring_case "${2:-}" ;;
  monitoring-all)
    trap '"${COMPOSE_MONITORING[@]}" up -d --no-build agent-api worker postgres' EXIT
    monitoring_up
    monitoring_case baseline
    monitoring_case worker-down
    monitoring_case api-down
    monitoring_case db-down
    monitoring_case backlog
    monitoring_case failed
    monitoring_case unknown
    monitoring_case slow-document
    ;;
  real-up)
    test "${AGENT_QA_ALLOW_REAL_TELEGRAM:-}" = owner-authorized-TEST || { echo 'explicit owner TEST authorization required' >&2; exit 2; }
    test "$(stat -c %a "$REAL_ENV")" = 600 || { echo 'real env must have mode 0600' >&2; exit 2; }
    pending=$("${COMPOSE[@]}" exec -T postgres psql -U agent_qa -d agent_notifications_qa -Atc "SELECT count(*) FROM agent_notifications.requests WHERE status IN ('QUEUED','RETRYING','PROCESSING')")
    test "$pending" = 0 || { echo 'outbox must be drained before real TEST' >&2; exit 2; }
    real_chat=$(sed -n 's/^AGENT_QA_REAL_OWNER_CHAT_ID=//p' "$REAL_ENV")
    case "$real_chat" in ''|*[!0-9]*) echo 'invalid real owner chat ID' >&2; exit 2;; esac
    printf "%s\n" "UPDATE public.users SET telegram_chat_id=:'owner_chat_id' WHERE telegram_username='qa-owner';" | "${COMPOSE[@]}" exec -T postgres psql -U agent_qa -d agent_notifications_qa -v owner_chat_id="$real_chat"
    "${COMPOSE_REAL[@]}" up -d --no-build worker
    ;;
  real-test)
    test "${AGENT_QA_ALLOW_REAL_TELEGRAM:-}" = owner-authorized-TEST || { echo 'explicit owner TEST authorization required' >&2; exit 2; }
    "${COMPOSE_REAL[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import real_test; real_test.main()'
    ;;
  real-down)
    pending=$("${COMPOSE[@]}" exec -T postgres psql -U agent_qa -d agent_notifications_qa -Atc "SELECT count(*) FROM agent_notifications.requests WHERE status IN ('QUEUED','RETRYING','PROCESSING')")
    test "$pending" = 0 || { echo 'outbox must be drained before restoring mock' >&2; exit 2; }
    "${COMPOSE[@]}" up -d --no-build worker
    "${COMPOSE[@]}" exec -T postgres psql -U agent_qa -d agent_notifications_qa -c "UPDATE public.users SET telegram_chat_id=123456789 WHERE telegram_username='qa-owner'"
    rm -f "$REAL_ENV"
    printf 'Real TEST secret removed; synthetic mock restored.\n'
    ;;
  bootstrap)
    "${COMPOSE[@]}" run --rm --no-deps --entrypoint python e2e -c 'import sys; sys.path.insert(0,"/qa"); import e2e; print(e2e.bootstrap_n8n())'
    ;;
  test)
    "${COMPOSE[@]}" run --rm --no-deps e2e
    ;;
  docker-maintenance)
    $MANAGED || { echo 'Docker maintenance requires a published QA release' >&2; exit 2; }
    bash "$HERE/docker-maintenance.sh" "${@:2}"
    ;;
  reconcile-storage)
    $MANAGED || { echo 'storage reconciliation requires a published QA release' >&2; exit 2; }
    bash "$HERE/health.sh"
    scripts/install-ct-disk-hygiene.sh --local --apply infra-sistenovo-qa
    bash "$HERE/health.sh"
    ;;
  historical-plan|historical-apply)
    $MANAGED || { echo 'historical recovery requires a published QA release' >&2; exit 2; }
    manifest="$PWD/inventory/ct637-storage-recovery.json"
    if [[ "$ACTION" == historical-plan ]]; then
      "${STORAGE[@]}" "$QA_ROOT" historical --docker --dry-run --approved "$manifest"
    else
      "${STORAGE[@]}" "$QA_ROOT" historical --docker --approved "$manifest" -- bash "$HERE/health.sh"
    fi
    ;;
  retain-plan)
    $MANAGED || { echo 'retain-plan requires a published QA release' >&2; exit 2; }
    "${STORAGE[@]}" "$QA_ROOT" retain --docker --dry-run -- bash "$HERE/health.sh"
    ;;
  retain)
    $MANAGED || { echo 'retain requires a published QA release' >&2; exit 2; }
    "${STORAGE[@]}" "$QA_ROOT" retain --docker -- bash "$HERE/health.sh"
    retire_qa_images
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
  *) echo 'usage: lifecycle.sh init-secrets | build --commit SHA | up | rollback SHA TAG IMAGE_ID | bootstrap | test | test-503 | monitoring-up | monitoring-case CASE | monitoring-all | agent-acceptance-up | agent-acceptance-down | real-up | real-test | real-down | retain | retain-plan | reconcile-storage | docker-maintenance | historical-plan | historical-apply | status | stop | down | reset' >&2; exit 2;;
esac
