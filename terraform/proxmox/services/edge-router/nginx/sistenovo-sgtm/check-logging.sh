#!/usr/bin/env bash
# Validate proposed files against CT109's full include tree without staging them live.
set -euo pipefail
umask 077
[[ "$(hostname)" == edge-router && "$(id -u)" == 0 ]]
bundle=$(cd -- "$(dirname -- "$0")" && pwd)
sandbox=$(mktemp -d /tmp/sistenovo-nginx-check.XXXXXX)
trap 'rm -rf -- "$sandbox"' EXIT
cp -aL /etc/nginx "$sandbox/nginx"
find "$sandbox/nginx" -type f -exec sed -i -E "s|^( *include +)/etc/nginx/|\1$sandbox/nginx/|" {} +
install -m 0644 "$bundle/sgtm-v2.conf" "$sandbox/nginx/conf.d/sistenovo-sgtm-v2.conf"
for host in data.sistenovo.es data-preview.sistenovo.es; do
    install -m 0644 "$bundle/$host.conf" "$sandbox/nginx/sites-enabled/$host.conf"
done
nginx -t -c "$sandbox/nginx/nginx.conf"
