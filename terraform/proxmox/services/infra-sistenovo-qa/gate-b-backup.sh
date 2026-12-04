#!/bin/sh
# Authorized CT637 Gate B: create new protected backups; never alter stable QA.
set -eu
umask 077
if [ "${1:-}" = "--finalize-existing" ]; then
  out=${2:?private output directory required}
  archive=${3:?successful archive required}
  case "$out" in /mnt/storage/ct637-gateb-*) ;; *) exit 2;; esac
  [ -d "$out" ] && [ ! -L "$out" ] && [ ! -e "$out/backup-receipt.json" ]
  grep -q 'Backup job finished successfully' "$out/vzdump.log"
else
[ "${1:-}" = "--execute" ] || { echo 'Preflight only; use --execute within the authorized Gate B window' >&2; exit 2; }
[ "$(id -u)" = 0 ]
[ "$(pct status 637)" = 'status: running' ]
[ "$(findmnt -no SOURCE /mnt/storage)" = /dev/sdb ]
[ -z "$(pvenode task list --source active)" ]
config=$(pct config 637)
printf '%s\n' "$config" | grep -q '^hostname: infra-sistenovo-qa$'
printf '%s\n' "$config" | grep -q '^cores: 3$'
printf '%s\n' "$config" | grep -q '^memory: 3072$'
printf '%s\n' "$config" | grep -q '^swap: 1024$'
printf '%s\n' "$config" | grep -q '^rootfs: local-lvm:vm-637-disk-0,size=15G$'
printf '%s\n' "$config" | grep -q '^unprivileged: 1$'
active=$(pct exec 637 -- docker exec sistenovo-crm-qa-postgres-1 psql -X -At -U postgres -d sistenovo_qa -c "BEGIN READ ONLY; SELECT count(*) FROM pg_stat_activity WHERE pid <> pg_backend_pid() AND state='active'; ROLLBACK;" | sed -n '/^[0-9][0-9]*$/p')
[ "$active" = 0 ]
[ "$(pct exec 637 -- docker ps -q | wc -l)" = 11 ]
pct exec 637 -- docker volume inspect --format '{{.Name}}' sistenovo-crm-qa_qa_postgres | grep -q '^sistenovo-crm-qa_qa_postgres$'

stamp=$(date -u +%Y%m%dT%H%M%SZ)
out=/mnt/storage/ct637-gateb-$stamp
[ ! -e "$out" ]
install -d -m 0750 -o root -g 100000 "$out"
printf '%s\n' "$config" > "$out/pct-637.conf"
pct exec 637 -- sh -c "docker ps -aq | xargs -r docker inspect --format '{{.Name}} {{.Id}} {{.Image}} {{.State.StartedAt}} {{.State.Status}}'" > "$out/containers.txt"
pct exec 637 -- sh -c "docker images -q | sort -u | xargs -r docker image inspect --format '{{.Id}} {{json .RepoDigests}}'" > "$out/images.txt"
pct exec 637 -- df -T / > "$out/rootfs-df.txt"
printf 'postgresql_dump_started_at=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$out/timestamps.txt"
pct exec 637 -- docker exec sistenovo-crm-qa-postgres-1 pg_dump -U postgres -d sistenovo_qa -Fc > "$out/sistenovo_qa.dump"
printf 'postgresql_dump_finished_at=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$out/timestamps.txt"

# Full runtime/config/image/volume recovery source. Snapshot mode does not stop CT637.
install -d -m 2770 -o root -g 100000 "$out/vzdump-tmp"
# VZDump.pm creates its child with plain mkdir. Inheriting 077 made that child
# root:root 0700 and denied mapped root. Setgid + 0007 yields root:100000 0770.
(umask 0007; exec vzdump 637 --storage storage --mode snapshot --compress zstd --zstd 1 \
  --bwlimit 51200 --ionice 7 --stdexcludes 0 --remove 0 \
  --tmpdir "$out/vzdump-tmp" --notification-mode legacy-sendmail \
  --notification-policy never --prune-backups keep-all=1) > "$out/vzdump.log" 2>&1
archive=$(python3 -c 'import re,sys; text=open(sys.argv[1]).read(); matches=re.findall(r"creating vzdump archive [\x27\"]([^\x27\"]+)",text); assert len(matches)==1; print(matches[0])' "$out/vzdump.log")
fi
case "$archive" in /mnt/storage/dump/vzdump-lxc-637-*.tar.zst) ;; *) exit 1;; esac
[ -f "$archive" ] && [ ! -L "$archive" ]
chmod 0600 "$archive"
sha256sum "$archive" > "$archive.sha256"
sha256sum "$out/sistenovo_qa.dump" > "$out/sistenovo_qa.dump.sha256"
find "$out" -type f ! -name checksums.txt -print0 | sort -z | xargs -0 sha256sum > "$out/checksums.txt"
python3 - "$out" "$archive" <<'PY'
import json,sys
from pathlib import Path
out=Path(sys.argv[1])
record={'result':'PASS','ct_id':637,'output_directory':str(out),'archive':sys.argv[2],
        'logical_dump':str(out/'sistenovo_qa.dump'),'stable_containers':11,
        'stable_volume':'sistenovo-crm-qa_qa_postgres','full_archive_created':True,
        'logical_dump_created':True,'checksums_created':True}
(out/'backup-receipt.json').write_text(json.dumps(record,indent=2)+'\n')
PY
chmod -R go-rwx "$out"
printf 'BACKUP_DIR=%s\nARCHIVE=%s\nLOGICAL_DUMP=%s\n' "$out" "$archive" "$out/sistenovo_qa.dump"
