#!/usr/bin/env bash
# Roll back only the CT109 vhost using the backup created by apply.sh.
set -euo pipefail

[[ "$(hostname)" == edge-router && "$(id -u)" == 0 ]]
backup=${1:?Use the backup path printed by apply.sh}
[[ "$backup" =~ ^/root/ct614-decommission-nginx\.[[:alnum:]]{6}$ && -d "$backup" && ! -L "$backup" ]]
target=/etc/nginx/sites-available/edge.nucleotecnologico.es.conf
enabled=/etc/nginx/sites-enabled/edge.nucleotecnologico.es.conf
source_file="$backup$target"
[[ -f "$source_file" && ! -L "$source_file" ]]
[[ "$(sha256sum "$source_file" | awk '{print $1}')" == "$(cat "$backup/active.sha256")" ]]
cp -a "$source_file" "$target"
nginx -t
systemctl reload nginx
[[ "$(sha256sum "$target" | awk '{print $1}')" == 31d6ed2b00e0bb7a746ad7e53e1a33f6c013ebe506cb50097e83796def8db3ac ]]
printf 'CT109 vhost restored; backup preserved at %s\n' "$backup"
