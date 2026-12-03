#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./preflight.sh
test "${INFRA_AUTH_EXTERNAL_BACKUP_ENABLED:-0}" = 1
check_identity
check_external_repo
check_secrets
check_backup_secret
docker compose -f compose.yml -f compose.backup.yml exec -T -u postgres postgres infra-auth-pgbackrest check
docker compose -f compose.yml -f compose.backup.yml exec -T -u postgres postgres infra-auth-pgbackrest --type=full backup
