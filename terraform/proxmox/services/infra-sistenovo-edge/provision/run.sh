#!/usr/bin/env bash
set -euo pipefail

module=$(cd -- "$(dirname -- "$0")/../../.." && pwd)
cd "$module"
ssh_pve=(ssh -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o StrictHostKeyChecking=yes -o BatchMode=yes pve)
payload=services/infra-sistenovo-edge
case "${1:-}" in
  prepare)
    [[ "${2:-}" == --approved-ct ]]
    tar -c "$payload/compose/docker-compose.yml" "$payload/compose/.env.example" "$payload/provision" scripts/knowledge-platform/install-docker.sh |
      "${ssh_pve[@]}" "pct exec 638 -- bash -c 'set -euo pipefail; [[ \$(hostname) == infra-sistenovo-edge ]]; mkdir -p /opt/sgtm-iac; tar -x -C /opt/sgtm-iac; bash /opt/sgtm-iac/$payload/provision/prepare.sh'"
    ;;
  edge)
    [[ "${2:-}" == --approved-reload ]]
    bundle=services/edge-router/nginx/sistenovo-sgtm
    tar -c "$bundle" |
      "${ssh_pve[@]}" "pct exec 109 -- bash -c 'set -euo pipefail; [[ \$(hostname) == edge-router ]]; mkdir -p /opt/sistenovo-sgtm-iac; tar -x -C /opt/sistenovo-sgtm-iac; bash /opt/sistenovo-sgtm-iac/$bundle/deploy.sh --approved-reload'"
    ;;
  verify-network)
    [[ "${2:-}" == before-start || "${2:-}" == running ]]
    "${ssh_pve[@]}" "bash -s -- $2" < "$payload/provision/verify-network.sh"
    ;;
  start)
    # La entrada estándar procede de un fichero privado con CONTAINER_CONFIG=....
    "${ssh_pve[@]}" "pct exec 638 -- bash /opt/sgtm-iac/$payload/provision/write-env.sh"
    "${ssh_pve[@]}" "pct exec 638 -- bash /opt/sgtm-iac/$payload/provision/start.sh"
    ;;
  *)
    exit 2
    ;;
esac
