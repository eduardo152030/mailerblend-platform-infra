#!/bin/bash
set -euo pipefail
test "$(hostname)" = infra-sistenovo-qa
cd /opt/lss-qa
exec 9>/tmp/lss-qa-heavy.lock
flock -n 9
dir=$PWD/commercial
db=lss-integrated-qa-crm-postgres-1
api=lss-integrated-qa-crm-api-1
base=$PWD/source/terraform/proxmox/services/infra-sistenovo-qa/lss
compose=(docker compose --env-file "$PWD/lss-integrated.env" -p lss-integrated-qa -f "$base/compose.yml" -f "$base/private-https/compose.yml" -f "$base/inference/transport/compose.yml")
test "$(docker inspect "$api" --format '{{.Image}}')" = sha256:c22d24276a98cf120c3df2598c16d8a704b24797623389f00dd139e29bdc8cd7
if [[ ${1:-} == --rollback ]]; then
  systemctl disable --now lss-hybrid-discovery.timer 2>/dev/null || true
  "${compose[@]}" up -d --no-deps --pull never --wait crm-api
  exit
fi
umask 077
backup=$(mktemp /opt/lss-qa/backups/commercial-XXXXXX)
docker exec "$db" pg_dump -U postgres -Fc lss_crm_qa > "$backup"
docker exec -i "$db" pg_restore --list < "$backup" >/dev/null
echo "Verified $backup"
docker exec -i "$db" psql -v ON_ERROR_STOP=1 -U postgres -d lss_crm_qa < "$dir/seed.sql"
export COMMERCIAL_REVISION=$(cat "$dir/linkedin_rate_limits.py" "$dir/linkedin_actions.py" "$dir/discovery.py" "$dir/hybrid_discovery.py" "$dir/conversation_rules.py" "$dir/commercial.py" "$dir/linkedin_integrity.py" | sha256sum | cut -d' ' -f1)
if ! "${compose[@]}" -f "$dir/compose.yml" up -d --pull never --no-deps --wait --wait-timeout 60 crm-api; then
  "${compose[@]}" up -d --no-deps --pull never --wait crm-api
  exit 1
fi
docker exec "$api" python -c "import urllib.request,json; assert '/v1/linkedin-sourcing/service/limits' in json.load(urllib.request.urlopen('http://localhost:8080/openapi.json'))['paths']"
cp "$dir/lss-hybrid-discovery.service" "$dir/lss-hybrid-discovery.timer" /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now lss-hybrid-discovery.timer >/dev/null
# Wikidata is disabled by default (PO decision). --discover reports policy only;
# --discover-wikidata is an explicit opt-in for the secondary public catalog.
if [[ ${1:-} == --discover ]]; then
  python3 "$dir/discovery.py" --status
elif [[ ${1:-} == --discover-wikidata ]]; then
  python3 "$dir/discovery.py" --allow-wikidata
fi
