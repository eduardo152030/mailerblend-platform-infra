#!/usr/bin/env bash
# Run on edge-router only after explicit CT109 deployment authorization.
set -euo pipefail

[[ "$(hostname)" == edge-router && "$(id -u)" == 0 ]]
[[ "${1:-}" == --approved-reload ]]
bundle=$(cd -- "$(dirname -- "$0")" && pwd)
target=/etc/nginx/sites-available/edge.nucleotecnologico.es.conf
enabled=/etc/nginx/sites-enabled/edge.nucleotecnologico.es.conf
expected_active_sha=31d6ed2b00e0bb7a746ad7e53e1a33f6c013ebe506cb50097e83796def8db3ac
candidate_sha=bbc36b4d5e9e8b6c29fbca2a5febc12fca8021247fe4784af56b80e365fb9c98
[[ "$(sha256sum "$bundle/edge.nucleotecnologico.es.conf" | awk '{print $1}')" == "$candidate_sha" ]]
[[ -f "$target" && ! -L "$target" ]]
[[ -L "$enabled" && "$(readlink "$enabled")" == "$target" ]]
[[ "$(sha256sum "$target" | awk '{print $1}')" == "$expected_active_sha" ]]
nginx -t
exec 9>/run/lock/ct614-decommission-nginx.lock
flock -n 9
backup=$(mktemp -d /root/ct614-decommission-nginx.XXXXXX)
chmod 700 "$backup"
cp -a --parents "$target" "$backup"
printf '%s\n' "$expected_active_sha" > "$backup/active.sha256"
chmod 600 "$backup/active.sha256"
rollback() {
  local status=$?
  trap - EXIT
  if (( status != 0 )); then
    bash "$bundle/restore.sh" "$backup" || echo 'CT109 rollback requires review' >&2
  fi
  exit "$status"
}
trap rollback EXIT
install -m 0644 "$bundle/edge.nucleotecnologico.es.conf" "$target"
nginx -t
systemctl reload nginx
[[ "$(sha256sum "$target" | awk '{print $1}')" == "$candidate_sha" ]]
! grep -q '192\.168\.1\.114' "$target"
[[ "$(grep -c 'proxy_pass http://192\.168\.1\.117:18088/healthz;' "$target")" == 1 ]]
[[ "$(grep -c 'proxy_pass http://192\.168\.1\.117:18088/ingest;' "$target")" == 1 ]]
printf 'CT109 candidate applied; backup=%s\n' "$backup"
trap - EXIT
