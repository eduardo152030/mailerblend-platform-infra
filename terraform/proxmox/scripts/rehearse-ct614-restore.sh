#!/usr/bin/env bash
# Isolated restore rehearsal. Requires separate explicit authorization; never starts the restored CT.
set -euo pipefail

[[ "$#" == 6 && "$1" == --archive && "$3" == --sha256 && "$5" == --approved-rehearsal ]]
[[ "$6" == CT614-RESTORE-90614 ]]
[[ "$(hostname -s)" == pve && "$(id -u)" == 0 ]]
archive=$2
expected=$4
vmid=90614
[[ -f "$archive" && ! -L "$archive" ]]
[[ "$(sha256sum "$archive" | awk '{print $1}')" == "$expected" ]]
if pct status "$vmid" >/dev/null 2>&1; then
  [[ "$(pct status "$vmid")" == "status: stopped" ]]
  pct config "$vmid" | grep -q '^hostname: infra-nucleoedge$'
  pct config "$vmid" | grep -Eq '^rootfs: local-lvm:vm-90614-disk-0,'
else
  pct restore "$vmid" "$archive" --storage local-lvm --force 1 \
    --net0 name=eth0,bridge=vmbr0,link_down=1
fi
[[ "$(pct status "$vmid")" == "status: stopped" ]]
pct config "$vmid" | grep -q '^hostname: infra-nucleoedge$'
pct config "$vmid" | grep -q 'link_down=1'
rootfs=/var/lib/lxc/90614/rootfs
cleanup() {
  if mountpoint -q "$rootfs"; then
    pct unmount "$vmid"
  fi
}
trap cleanup EXIT
mount_output=$(pct mount "$vmid")
rootfs=$(printf '%s
' "$mount_output" | awk -F"'" '{print $2}')
[[ "$rootfs" == /var/lib/lxc/90614/rootfs ]]
[[ -s "$rootfs/opt/infra-nucleoedge/docker-compose.yml" ]]
[[ -s "$rootfs/opt/infra-nucleoedge/healthcheck.native.yml" ]]
printf 'PASS: CT614 restored as stopped/network-isolated CT90614; configuration files are readable.\n'
printf '%s\n' 'Preserve CT90614 for review. Do not start or delete it without separate authorization.'
