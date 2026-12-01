#!/usr/bin/env bash
set -euo pipefail

[[ "$(hostname)" == infra-sistenovo-edge && "$(id -u)" == 0 ]]
ip -4 -o addr show dev eth0 | awk '$4 == "192.168.1.138/24" { found=1 } END { exit !found }'
service_dir=$(cd -- "$(dirname -- "$0")/.." && pwd)
install -d -m 0755 /opt/infra-sistenovo-edge /etc/systemd/system/docker.service.d

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends nftables curl python3 tcpdump
nft -c -f "$service_dir/provision/sistenovo-sgtm.nft"
install -m 0644 "$service_dir/provision/sistenovo-sgtm.nft" /etc/sistenovo-sgtm.nft
install -m 0644 "$service_dir/provision/sistenovo-sgtm-firewall.service" /etc/systemd/system/
install -m 0644 "$service_dir/provision/docker-firewall.conf" /etc/systemd/system/docker.service.d/sgtm-firewall.conf
systemctl daemon-reload
systemctl restart sistenovo-sgtm-firewall.service

bash "$service_dir/../../scripts/knowledge-platform/install-docker.sh" infra-sistenovo-edge
install -m 0644 "$service_dir/compose/docker-compose.yml" "$service_dir/compose/.env.example" /opt/infra-sistenovo-edge/
nft list table inet sistenovo_sgtm
