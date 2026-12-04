#!/usr/bin/env bash
set -euo pipefail
[[ "$(hostname)" == infra-sistenovo-qa && "$(id -u)" == 0 && $# == 1 ]]
backup=$1
[[ "$backup" == /opt/ct637-monitoring/.rollback/cpu-* ]]
[[ -d "$backup" && ! -L "$backup" ]]
for file in install-config.json node-cgroup.sh; do
  [[ -f "$backup/bundle/$file" && ! -L "$backup/bundle/$file" ]]
  install -m 0644 "$backup/bundle/$file" "/opt/ct637-monitoring/bundle/$file"
done
if [[ -f "$backup/deployed/node-cgroup.sh.absent" ]]; then
  rm -f /opt/lxc-monitoring/node-cgroup.sh
else
  [[ -f "$backup/deployed/node-cgroup.sh" && ! -L "$backup/deployed/node-cgroup.sh" ]]
  install -m 0755 "$backup/deployed/node-cgroup.sh" /opt/lxc-monitoring/node-cgroup.sh
fi
systemctl start lxc-cpu.service || true
printf 'Restored only the previous CT637 CPU producer; QA applications were not touched.\n'
