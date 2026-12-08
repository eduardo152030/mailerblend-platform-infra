#!/usr/bin/env bash
# Run on the authorized Proxmox node. Backup only; never restore, stop or destroy CT614.
set -euo pipefail

[[ "$#" == 1 && "$1" == --snapshot-614 ]]
[[ "$(hostname -s)" == pve && "$(id -u)" == 0 ]]
vmid=614
storage=storage
[[ "$(pct status "$vmid")" == "status: running" ]]
pct config "$vmid" | awk '
  /^hostname: infra-nucleoedge$/ { identity++ }
  /^rootfs: local-lvm:vm-614-disk-0,/ { root++ }
  /^(lock|mp[0-9]+|unused[0-9]+|hookscript):/ { blocked++ }
  END { exit !(identity == 1 && root == 1 && !blocked) }'
pct listsnapshot "$vmid" | awk '/[[:space:]]vzdump[[:space:]]/ { bad=1 } END { exit bad }'
[[ "$(findmnt -n -o TARGET /mnt/storage)" == /mnt/storage ]]
pvesm status | awk '$1 == "storage" && $3 == "active" && $6 >= 20971520 { ok=1 } END { exit !ok }'
pvesh get "/nodes/$(hostname)/lxc/$vmid/feature" --feature snapshot --output-format json |
  python3 -c 'import json,sys; assert json.load(sys.stdin)["hasFeature"]'

archives() {
  pvesh get "/nodes/$(hostname)/storage/$storage/content" --vmid "$vmid" --content backup --output-format json
}
prior=$(archives)
vzdump "$vmid" --mode snapshot --storage "$storage" --compress zstd --remove 0 --bwlimit 40960 --ionice 7
[[ "$(pct status "$vmid")" == "status: running" ]]
new_volid=$(archives | CT614_PRIOR_ARCHIVES="$prior" python3 -c '
import json, os, sys
before={item["volid"] for item in json.loads(os.environ["CT614_PRIOR_ARCHIVES"])}
new=[item for item in json.load(sys.stdin) if item["volid"] not in before]
assert len(new)==1 and int(new[0]["size"])>0
print(new[0]["volid"])
')
archive=$(pvesm path "$new_volid")
[[ -f "$archive" && ! -L "$archive" ]]
zstd -q -t "$archive"
tar --zstd -tf "$archive" | grep -E '^(\./)?etc/vzdump/pct.conf$' >/dev/null
sha256sum "$archive"
printf 'NEW_ARCHIVE=%s\n' "$archive"
printf '%s\n' 'Preserve this PVE archive and create the verified off-host copy before any destruction.'
