#!/usr/bin/env bash
set -euo pipefail

[[ "$(hostname)" == infra-sistenovo-qa ]]
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
[[ "$root" == /opt/sistenovo-qa ]]
state="$root/qa.env"
lifecycle="$root/scripts/sistenovo-qa.py"
compose=(docker compose -p sistenovo-crm-qa
  -f "$root/services/infra-composable-crm/compose/sistenovo-qa/compose.yml"
  -f "$root/runtime/compose.yml" --env-file "$state")

candidate=("${compose[@]}" -f "$root/runtime/compose.attribution-candidate.yml"
  --env-file "$root/candidate.env")

case "${1:-}" in
  candidate-plan)
    # Validate only. Compose JSON can contain secrets: keep it in the pipeline.
    "${candidate[@]}" config --format json | python3 "$root/runtime/candidate-policy.py"
    ;;

  up)
    umask 077
    if [[ ! -e "$state" ]]; then
      python3 "$lifecycle" init --state "$state" --origin https://qa-crm.mailerblend.com
      printf '%s\n' QA_RUNTIME_DIR=/opt/sistenovo-qa/runtime QA_WEB_ORIGIN=https://qa-web.mailerblend.com >> "$state"
    fi
    "${compose[@]}" config --quiet
    "${compose[@]}" up -d --build --wait
    for attempt in {1..20}; do
      if python3 "$lifecycle" check --state "$state" 2>/dev/null; then exit 0; fi
      sleep 2
    done
    python3 "$lifecycle" check --state "$state"
    ;;
  stop) "${compose[@]}" stop ;;
  status) "${compose[@]}" ps ;;
  check|users) python3 "$lifecycle" "$1" --state "$state" ;;
  *) printf 'Uso: %s up|stop|status|check|users|candidate-plan\n' "$0" >&2; exit 2 ;;
esac
