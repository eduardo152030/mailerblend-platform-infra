#!/usr/bin/env bash
set -euo pipefail

HERE=$(cd "$(dirname "$0")" && pwd -P)
COMPOSE=(docker compose --project-name agent-notifications-qa
    --env-file "${AGENT_QA_ENV:?private synthetic env file required}" -f "$HERE/compose.yml")
for service in postgres mock-telegram agent-api worker n8n-postgres n8n; do
    id=$("${COMPOSE[@]}" ps -q "$service")
    test -n "$id"
    state=$(docker inspect -f '{{.State.Status}}{{if .State.Health}}:{{.State.Health.Status}}{{end}}' "$id")
    case "$state" in
      running:healthy) ;;
      running) test "$service" = worker ;;
      *) echo "$service: $state" >&2; exit 1 ;;
    esac
done
for endpoint in 18120/healthz 18121/health 18122/health; do
    curl --noproxy '*' -fsS --max-time 5 "http://127.0.0.1:$endpoint" >/dev/null
done
