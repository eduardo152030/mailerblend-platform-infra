#!/usr/bin/env bash
# Node Exporter textfile. No secrets or identity labels in metrics.
set -euo pipefail
export LC_ALL=C
cd "$(dirname "$0")/.."
test "$(hostname -s)" = infra-auth
: "${INFRA_AUTH_TEXTFILE_DIR:?Node Exporter textfile directory required}"
tmp=$(mktemp "$INFRA_AUTH_TEXTFILE_DIR/.infra-auth.XXXXXXXX")
trap 'rm -f -- "$tmp"' EXIT
compose() { docker compose "$@"; }
export -f compose
pg=0
auth=0
latency=0
connections=0
archive_backlog=0
archive_failures=0
archive_last=0
archive_oldest=0
backup_last=0
backup_failed=0
wal_bytes=0
if stats=$(compose exec -T -u postgres postgres psql -XAt -F ' ' -v ON_ERROR_STOP=1 -c "
  SELECT (SELECT count(*) FROM pg_stat_activity WHERE backend_type='client backend'),
         failed_count, COALESCE(extract(epoch FROM last_archived_time)::bigint,0),
         (SELECT count(*) FROM pg_ls_dir('pg_wal/archive_status') AS file WHERE file LIKE '%.ready'),
         (SELECT COALESCE(sum(size),0) FROM pg_ls_waldir()),
         (SELECT COALESCE(extract(epoch FROM min((pg_stat_file(
             'pg_wal/archive_status/' || file, true)).modification))::bigint,0)
          FROM pg_ls_dir('pg_wal/archive_status') AS file WHERE file LIKE '%.ready')
  FROM pg_stat_archiver" 2>/dev/null); then
    read -r connections archive_failures archive_last archive_backlog wal_bytes archive_oldest <<< "$stats"
    pg=1
fi
before=$(date +%s%N)
if compose exec -T auth wget -qO /dev/null -T 3 http://127.0.0.1:9999/health 2>/dev/null; then auth=1; fi
latency=$(awk -v start="$before" -v end="$(date +%s%N)" 'BEGIN {print (end-start)/1000000000}')
backup_enabled=${INFRA_AUTH_EXTERNAL_BACKUP_ENABLED:-0}
case "$backup_enabled" in 0|1) ;; *) exit 1 ;; esac
if [ "$backup_enabled" = 1 ]; then
    if backup=$(
        compose exec -T -u postgres postgres infra-auth-pgbackrest --output=json info 2>/dev/null |
        python3 -c 'import json,sys; print(max((b["timestamp"]["stop"] for s in json.load(sys.stdin) for b in s.get("backup", []) if not b.get("error")), default=0))'
    ); then backup_last=$backup; fi
    if result=$(systemctl show infra-auth-backup.service --property=Result --value 2>/dev/null); then
        case "$result" in success|'') ;; *) backup_failed=1;; esac
    fi
fi
printf '%s\n' \
 "infra_auth_external_backup_enabled $backup_enabled" "infra_auth_postgres_up $pg" "infra_auth_health_up $auth" \
 "infra_auth_health_duration_seconds $latency" "infra_auth_postgres_connections $connections" \
 "infra_auth_archive_failures_total $archive_failures" "infra_auth_archive_last_success_timestamp_seconds $archive_last" \
 "infra_auth_archive_pending_segments $archive_backlog" \
 "infra_auth_archive_oldest_ready_timestamp_seconds $archive_oldest" \
 "infra_auth_backup_unit_failed $backup_failed" "infra_auth_pg_wal_bytes $wal_bytes" "infra_auth_backup_last_success_timestamp_seconds $backup_last" > "$tmp"
python3 monitoring/probe.py >> "$tmp"
chmod 0644 "$tmp"
mv -f -- "$tmp" "$INFRA_AUTH_TEXTFILE_DIR/infra-auth.prom"
