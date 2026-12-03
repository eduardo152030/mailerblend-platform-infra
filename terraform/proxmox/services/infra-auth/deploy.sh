#!/bin/sh
# Execute only on the newly provisioned, approved infra-auth CT.
set -eu
cd "$(dirname "$0")"
test "$(hostname -s)" = infra-auth
: "${INFRA_AUTH_BACKUP_REPO:?External repository mount required}"
: "${INFRA_AUTH_SECRETS_DIR:?Private secret directory required}"
case "$INFRA_AUTH_BACKUP_REPO" in /*) ;; *) exit 1 ;; esac
mountpoint -q -- "$INFRA_AUTH_BACKUP_REPO"
# The approved external mount, not the primary root or an ordinary bind.
case "$(findmnt -rn -o FSTYPE --mountpoint "$INFRA_AUTH_BACKUP_REPO")" in
  nfs|nfs4) ;;
  *) echo 'Expected approved external NFS repository' >&2; exit 1;;
esac
test "$(stat -c '%a' "$INFRA_AUTH_SECRETS_DIR")" = 700
for secret in postgres_password auth_db_password jwt_secret backup_cipher; do
  file="$INFRA_AUTH_SECRETS_DIR/$secret"
  test -f "$file" && test ! -L "$file"
  test "$(stat -c '%a' "$file")" = 400
done
# Pull the approved images before the guest ingress rules are applied.
docker compose config --quiet
docker compose up -d --wait postgres mailpit
docker compose exec -T -u postgres postgres infra-auth-backrest stanza-create
docker compose exec -T -u postgres postgres infra-auth-backrest check
docker compose up -d --wait auth
