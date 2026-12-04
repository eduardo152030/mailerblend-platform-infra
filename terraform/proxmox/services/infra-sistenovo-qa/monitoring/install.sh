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
backup_needed=false
for file in install-config.json node-cgroup.sh; do
  cmp -s "$base/$file" "$base/../bundle/$file" || backup_needed=true
done
cmp -s "$base/node-cgroup.sh" /opt/lxc-monitoring/node-cgroup.sh || backup_needed=true
if "$backup_needed"; then
  backup="$(realpath "$base/..")/.rollback/cpu-$(date -u +%Y%m%dT%H%M%SZ)"
  install -d -m 0700 "$backup/bundle" "$backup/deployed"
  cp -a "$base/../bundle/install-config.json" "$base/../bundle/node-cgroup.sh" "$backup/bundle/"
  if [[ -f /opt/lxc-monitoring/node-cgroup.sh ]]; then
    cp -a /opt/lxc-monitoring/node-cgroup.sh "$backup/deployed/"
  else
    touch "$backup/deployed/node-cgroup.sh.absent"
  fi
  printf 'CPU producer rollback: %s\n' "$backup"
fi
for file in install-config.json node-cgroup.sh; do
  if ! cmp -s "$base/$file" "$base/../bundle/$file"; then
    install -m 0644 "$base/$file" "$base/../bundle/$file"
  fi
done
python3 "$base/../bundle/install-monitoring.py" --confirm-new-ct 637 --approve-containerd-socket
