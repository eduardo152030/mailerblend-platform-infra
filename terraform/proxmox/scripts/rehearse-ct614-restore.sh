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
! pct status "$vmid" >/dev/null 2>&1
zstd -q -t "$archive"
tar --zstd -tf "$archive" | grep -E '^(\./)?etc/vzdump/pct.conf$' >/dev/null
pct restore "$vmid" "$archive" --storage local-lvm --unique 1 \
  --net0 name=eth0,bridge=vmbr0,link_down=1
[[ "$(pct status "$vmid")" == "status: stopped" ]]
pct config "$vmid" | grep -q '^hostname: infra-nucleoedge$'
pct config "$vmid" | grep -q 'link_down=1'
cleanup() {
  if mountpoint -q "/mnt/pve/$vmid"; then
    pct unmount "$vmid"
  fi
}
trap cleanup EXIT
pct mount "$vmid"
[[ -s "/mnt/pve/$vmid/opt/infra-nucleoedge/docker-compose.yml" ]]
[[ -s "/mnt/pve/$vmid/opt/infra-nucleoedge/healthcheck.native.yml" ]]
printf 'PASS: CT614 restored as stopped/network-isolated CT90614; configuration files are readable.\n'
printf '%s\n' 'Preserve CT90614 for review. Do not start or delete it without separate authorization.'
