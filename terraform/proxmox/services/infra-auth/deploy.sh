#!/bin/sh
# Execute only on the newly provisioned, approved infra-auth CT.
set -eu
cd "$(dirname "$0")"
. ./preflight.sh
check_identity
check_secrets
nft list chain inet infra_auth input >/dev/null
case "${1:-}" in
  "")
    docker compose -f compose.yml config --quiet
    docker compose -f compose.yml up -d --wait
    ;;
  --with-backup)
    test "${INFRA_AUTH_EXTERNAL_BACKUP_ENABLED:-0}" = 1
    check_external_repo
    check_backup_secret
    docker compose -f compose.yml -f compose.backup.yml config --quiet
    docker compose -f compose.yml -f compose.backup.yml up -d --wait postgres mailpit
    docker compose -f compose.yml -f compose.backup.yml exec -T -u postgres postgres infra-auth-pgbackrest stanza-create
    docker compose -f compose.yml -f compose.backup.yml exec -T -u postgres postgres infra-auth-pgbackrest check
    docker compose -f compose.yml -f compose.backup.yml up -d --wait auth
    ;;
  *) exit 2 ;;
esac
