#!/usr/bin/env bash
# Run from /opt/infra-auth on the approved guest, under verified SSH.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
. ./preflight.sh
check_identity
test "$(realpath "$PWD")" = /opt/infra-auth
test "$#" = 3
case "$1" in --firewall|--start) stage=$1 ;; *) exit 2 ;; esac
management_ip=$2
scraper_ip=$3
# This must run over the verified SSH session that the new ACL will preserve.
read -r connected_ip _ <<< "${SSH_CONNECTION:?Run via verified SSH}"
test "$management_ip" = "$connected_ip"
for command in nft openssl python3 docker; do command -v "$command" >/dev/null; done
docker info >/dev/null
docker compose version >/dev/null
python3 - "$management_ip" "$scraper_ip" <<'PY'
from ipaddress import IPv4Address
import sys
for value in sys.argv[1:]:
    assert str(IPv4Address(value)) == value
PY
install -d -m 0700 /etc/infra-auth /etc/infra-auth/secrets

write_if_changed() {
    local path="$1" mode="$2" temp
    temp=$(mktemp)
    cat > "$temp"
    if ! cmp -s "$temp" "$path"; then
        install -m "$mode" "$temp" "$path"
    fi
    rm -f -- "$temp"
}
sed -e "s/192[.]0[.]2[.]10/$management_ip/" -e "s/192[.]0[.]2[.]11/$scraper_ip/" \
    firewall.nft.example | write_if_changed /etc/infra-auth/isolated.nft 0600

unit_dir=/etc/systemd/system
write_if_changed "$unit_dir/infra-auth-firewall.service" 0644 < systemd/infra-auth-firewall.service
install -d -m 0755 "$unit_dir/docker.service.d"
write_if_changed "$unit_dir/docker.service.d/infra-auth-firewall.conf" 0644 < systemd/docker-firewall.conf
systemctl daemon-reload
systemctl reload-or-restart infra-auth-firewall.service
if [[ "$stage" = --firewall ]]; then
    exit 0
fi
test -d /var/lib/node_exporter/textfile
secret() {
    local file="/etc/infra-auth/secrets/$1" owner="$2" mode="$3" temp
    if [[ -e "$file" || -L "$file" ]]; then
        check_secret "$1" "$owner:$mode"
        return
    fi
    temp=$(mktemp /etc/infra-auth/secrets/.new.XXXXXXXX)
    openssl rand -hex 32 > "$temp"
    chown "$owner" "$temp"
    chmod "$mode" "$temp"
    mv -T -- "$temp" "$file"
}
export INFRA_AUTH_SECRETS_DIR=/etc/infra-auth/secrets
secret postgres_password 0:0 400
secret auth_db_password 999:999 440
secret jwt_secret 1000:1000 400
check_secrets

write_if_changed /etc/infra-auth/runtime.env 0600 <<'ENV'
INFRA_AUTH_SECRETS_DIR=/etc/infra-auth/secrets
INFRA_AUTH_EXTERNAL_BACKUP_ENABLED=0
INFRA_AUTH_TEXTFILE_DIR=/var/lib/node_exporter/textfile
ENV
for unit in infra-auth.service infra-auth-metrics.service infra-auth-metrics.timer; do
    write_if_changed "$unit_dir/$unit" 0644 < "systemd/$unit"
done
systemctl daemon-reload
systemctl enable --now infra-auth.service infra-auth-metrics.timer
# Apply changed versioned service files without forcing recreation.
env INFRA_AUTH_SECRETS_DIR=/etc/infra-auth/secrets ./deploy.sh
