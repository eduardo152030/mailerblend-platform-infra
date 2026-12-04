#!/usr/bin/env bash
set -euo pipefail

[[ "$(hostname)" == edge-router && "$(id -u)" == 0 ]]
backup="${1:?Indicar backup devuelto por deploy.sh}"
[[ "$backup" =~ ^/root/sistenovo-sgtm-nginx\.[[:alnum:]]{6}$ && -d "$backup" && ! -L "$backup" ]]
paths=(/etc/nginx/conf.d/sistenovo-sgtm-log-format.conf /etc/nginx/conf.d/sistenovo-sgtm-v2.conf)
for hostname in data.sistenovo.es data-preview.sistenovo.es; do
  paths+=("/etc/nginx/sites-available/$hostname.conf" "/etc/nginx/sites-enabled/$hostname.conf")
done
for path in "${paths[@]}"; do
  rm -f -- "$path"
  if [[ -e "$backup$path" || -L "$backup$path" ]]; then
    cp -a "$backup$path" "$path"
  fi
done
nginx -t
systemctl reload nginx
