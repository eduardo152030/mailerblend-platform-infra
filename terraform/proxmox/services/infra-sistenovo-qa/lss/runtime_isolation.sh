#!/bin/bash
# Live CT637 LSS isolation proof; never flushes or deletes non-LSS rules.
set -euo pipefail
[ "$(hostname)" = infra-sistenovo-qa ]
exec 9>/tmp/lss-qa-heavy.lock
flock -n 9
if [ -f /opt/lss-qa/private-https/enabled ]; then
  printf '%s\n' 'Refusing temporary LSS isolation removal while private HTTPS is enabled.' >&2
  exit 1
fi
base=/opt/lss-qa/source/terraform/proxmox/services/infra-sistenovo-qa/lss
restore() { nft -f "$base/isolation.nft" >/dev/null; }
trap restore EXIT
for port in 18097 15679 18098; do
  code=$(curl -sS -o /dev/null -w '%{http_code}' "http://127.0.0.1:$port/")
  [[ "$code" =~ ^(200|301|302)$ ]]
done
[ "$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:18099/health/worker)" = 200 ]
[ "$(curl -sS -o /dev/null -w '%{http_code}' http://127.0.0.1:18099/metrics/e2e)" = 200 ]
iptables -t nat -S | grep -q 'DOCKER'
iptables -S DOCKER-USER >/dev/null
ip6tables -S DOCKER-USER >/dev/null
nft list chain inet lss_qa_isolation forward >/dev/null

router=lss-integrated-qa-router-1
http_response() {
  docker exec "$router" wget -T 3 -S -O /dev/null "$1" 2>&1 || true
}
assert_denied() {
  local output
  output=$(http_response "$1")
  if grep -q 'HTTP/' <<< "$output"; then
    printf 'UNEXPECTED NETWORK ACCESS: %s\n' "$1" >&2
    return 1
  fi
}
assert_denied http://192.168.1.71/
assert_denied https://maps.googleapis.com/
assert_denied 'http://[fd00::1]/'
rehearsal_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' lss-migration-rehearsal-postgres-1)
[ -n "$rehearsal_ip" ]
assert_denied "http://$rehearsal_ip:5432/"

# Prove scoped rollback and restoration using read-only existing relay access.
nft delete table inet lss_qa_isolation
response=$(http_response http://192.168.1.71/)
grep -q 'HTTP/' <<< "$response"
restore
assert_denied http://192.168.1.71/
[ "$(docker ps --filter name=cadvisor --format '{{.Status}}' | grep -c healthy)" = 1 ]
printf 'RUNTIME_ISOLATION_PASS: DNAT DOCKER-USER INPUT FORWARD IPv4 IPv6 cross-project provider-denial rollback SSH monitoring\n'
