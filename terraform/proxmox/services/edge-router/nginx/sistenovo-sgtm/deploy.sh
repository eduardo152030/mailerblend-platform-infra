#!/usr/bin/env bash
set -euo pipefail

[[ "$(hostname)" == edge-router && "$(id -u)" == 0 ]]
[[ "${1:-}" == --approved-reload ]]
exec 9>/run/lock/sistenovo-sgtm-nginx.lock
flock -n 9

bundle=$(cd -- "$(dirname -- "$0")" && pwd)
sites=/etc/nginx/sites-available
enabled=/etc/nginx/sites-enabled
log_file=/etc/nginx/conf.d/sistenovo-sgtm-log-format.conf
v2_log_file=/etc/nginx/conf.d/sistenovo-sgtm-v2.conf
hosts=(data.sistenovo.es data-preview.sistenovo.es)
for host in "${hosts[@]}"; do
  [[ ! -L "$sites/$host.conf" ]]
  if [[ -e "$enabled/$host.conf" || -L "$enabled/$host.conf" ]]; then
    [[ "$(readlink "$enabled/$host.conf")" == "$sites/$host.conf" ]]
  fi
done
[[ ! -L "$log_file" && ! -L "$v2_log_file" ]]
nginx -t
mailerblend_checksum=$(sha256sum "$sites/edge.mailerblend.com.conf")
backup=$(mktemp -d /root/sistenovo-sgtm-nginx.XXXXXX)
paths=("$log_file" "$v2_log_file")
for host in "${hosts[@]}"; do
  paths+=("$sites/$host.conf" "$enabled/$host.conf")
done
for path in "${paths[@]}"; do
  if [[ -e "$path" || -L "$path" ]]; then
    cp -a --parents "$path" "$backup"
  fi
done
rollback() {
  local status=$?
  trap - EXIT
  if (( status != 0 )); then
    bash "$bundle/restore.sh" "$backup" || echo 'Restauración de Nginx requiere revisión' >&2
  fi
  exit "$status"
}
trap rollback EXIT

reload_nginx() {
  nginx -t
  systemctl reload nginx
}
install_if_changed() {
  if ! cmp -s "$1" "$2"; then
    install -m 0644 "$1" "$2"
    changed=true
  fi
}
changed=false
install_if_changed "$bundle/sgtm-log-format.conf" "$log_file"
install_if_changed "$bundle/sgtm-v2.conf" "$v2_log_file"
for host in "${hosts[@]}"; do
  if [[ -s "/etc/letsencrypt/live/$host/fullchain.pem" && -s "/etc/letsencrypt/live/$host/privkey.pem" && -s "/etc/letsencrypt/renewal/$host.conf" ]]; then
    grep -qx 'authenticator = nginx' "/etc/letsencrypt/renewal/$host.conf"
    grep -qx 'installer = nginx' "/etc/letsencrypt/renewal/$host.conf"
    install_if_changed "$bundle/$host.conf" "$sites/$host.conf"
  else
    install_if_changed "$bundle/$host.http.conf" "$sites/$host.conf"
  fi
  if [[ ! -L "$enabled/$host.conf" ]]; then
    ln -s "$sites/$host.conf" "$enabled/$host.conf"
    changed=true
  fi
done
install -d -m 0755 /var/www/letsencrypt
if "$changed"; then
  reload_nginx
fi
changed=false
for host in "${hosts[@]}"; do
  if [[ ! -s "/etc/letsencrypt/live/$host/fullchain.pem" || ! -s "/etc/letsencrypt/live/$host/privkey.pem" || ! -s "/etc/letsencrypt/renewal/$host.conf" ]]; then
    nginx -t
    certbot run --nginx --preferred-challenges http-01 --no-redirect --non-interactive --cert-name "$host" -d "$host"
    grep -qx 'authenticator = nginx' "/etc/letsencrypt/renewal/$host.conf"
    grep -qx 'installer = nginx' "/etc/letsencrypt/renewal/$host.conf"
    install_if_changed "$bundle/$host.conf" "$sites/$host.conf"
  fi
done
if "$changed"; then
  reload_nginx
fi
[[ "$(sha256sum "$sites/edge.mailerblend.com.conf")" == "$mailerblend_checksum" ]]
printf 'Backup previo de Nginx: %s\n' "$backup"
