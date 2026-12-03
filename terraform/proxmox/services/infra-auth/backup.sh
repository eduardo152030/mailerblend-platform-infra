#!/bin/sh
set -eu
cd "$(dirname "$0")"
test "$(hostname -s)" = infra-auth
: "${INFRA_AUTH_BACKUP_REPO:?External repository mount required}"
mountpoint -q -- "$INFRA_AUTH_BACKUP_REPO"
case "$(findmnt -rn -o FSTYPE --mountpoint "$INFRA_AUTH_BACKUP_REPO")" in
  nfs|nfs4) ;;
  *) exit 1 ;;
esac
docker compose exec -T -u postgres postgres infra-auth-backrest check
docker compose exec -T -u postgres postgres infra-auth-backrest --type=full backup
