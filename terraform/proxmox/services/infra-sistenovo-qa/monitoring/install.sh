#!/usr/bin/env bash
set -euo pipefail
[[ "$(hostname)" == infra-sistenovo-qa && "$(id -u)" == 0 ]]
ip -4 -o addr show dev eth0 | awk '$4 == "192.168.1.74/24" { found=1 } END { exit !found }'
[[ -S /var/run/docker.sock && -S /run/containerd/containerd.sock ]]
base=$(cd -- "$(dirname -- "$0")" && pwd)
nft -c -f "$base/ct637-cadvisor.nft"
install -d -m 0755 /etc/systemd/system/docker.service.d
changed=false
put() {
  if ! cmp -s "$1" "$2"; then
    install -m 0644 "$1" "$2"
    changed=true
  fi
}
put "$base/ct637-cadvisor.nft" /etc/ct637-cadvisor.nft
put "$base/ct637-cadvisor-firewall.service" /etc/systemd/system/ct637-cadvisor-firewall.service
put "$base/ct637-cadvisor-docker.conf" /etc/systemd/system/docker.service.d/ct637-cadvisor.conf
if "$changed"; then systemctl daemon-reload; fi
if ! systemctl is-active --quiet ct637-cadvisor-firewall.service; then
  systemctl start ct637-cadvisor-firewall.service
elif "$changed" || ! nft list table inet ct637_monitoring >/dev/null 2>&1; then
  nft -f /etc/ct637-cadvisor.nft
fi
nft list table inet ct637_monitoring >/dev/null
python3 "$base/../bundle/install-monitoring.py" --confirm-new-ct 637 --approve-containerd-socket
