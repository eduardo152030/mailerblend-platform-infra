#!/usr/bin/env bash
set -euo pipefail
umask 077

[[ "$(hostname)" == infra-sistenovo-edge && "$(id -u)" == 0 ]]
cd /opt/infra-sistenovo-edge
tmp=$(mktemp .env.XXXXXX)
trap 'rm -f -- "$tmp"' EXIT
cat > "$tmp"
bash /opt/sgtm-iac/services/infra-sistenovo-edge/provision/validate-env.sh "$tmp"
mv -T -- "$tmp" .env
