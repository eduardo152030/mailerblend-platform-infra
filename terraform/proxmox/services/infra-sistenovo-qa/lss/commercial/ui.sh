#!/bin/bash
set -euo pipefail
test "$(hostname)" = infra-sistenovo-qa
cd /opt/lss-qa
exec 9>/tmp/lss-qa-heavy.lock
flock -n 9
export UI_REVISION=$1
[[ $UI_REVISION =~ ^[0-9a-f]{40}$ ]]
test "$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["revision"])' "commercial/ui-$1/version.json")" = "$1"
test -f "commercial/ui-$1/runtime-auth.js"
base=$PWD/source/terraform/proxmox/services/infra-sistenovo-qa/lss
compose=(docker compose --env-file "$PWD/lss-integrated.env" -p lss-integrated-qa -f "$base/compose.yml" -f "$base/private-https/compose.yml" -f "$base/inference/transport/compose.yml")
if [[ ${2:-} == --rollback ]]; then
  "${compose[@]}" up -d --no-deps --pull never --wait crm-ui
  exit
fi
if ! "${compose[@]}" -f "$PWD/commercial/ui.yml" up -d --pull never --no-deps --wait --wait-timeout 60 crm-ui; then
  "${compose[@]}" up -d --no-deps --pull never --wait crm-ui
  exit 1
fi
