#!/bin/sh
check_identity() {
    test "$(hostname -s)" = infra-auth
    test "$(cat /sys/class/net/eth0/address)" = 02:4d:42:00:06:39
}

check_external_repo() {
    test "${INFRA_AUTH_BACKUP_REPO:-}" = /mnt/infra-auth-backup
    : "${INFRA_AUTH_BACKUP_REPO:?External repository mount required}"
    : "${INFRA_AUTH_BACKUP_SOURCE:?Approved NFS server and export required}"
    case "$INFRA_AUTH_BACKUP_REPO" in /*) ;; *) return 1;; esac
    mountpoint -q -- "$INFRA_AUTH_BACKUP_REPO"
    test "$(findmnt -rn -o SOURCE --mountpoint "$INFRA_AUTH_BACKUP_REPO")" = "$INFRA_AUTH_BACKUP_SOURCE"
    case "$(findmnt -rn -o FSTYPE --mountpoint "$INFRA_AUTH_BACKUP_REPO")" in
      nfs|nfs4) ;;
      *) return 1 ;;
    esac
}

check_secret() {
    file="$INFRA_AUTH_SECRETS_DIR/$1"
    test -f "$file"
    test ! -L "$file"
    test "$(stat -c '%u:%g:%a' "$file")" = "$2"
}

check_secrets() {
    : "${INFRA_AUTH_SECRETS_DIR:?Private secret directory required}"
    test "$(stat -c '%u:%g:%a' "$INFRA_AUTH_SECRETS_DIR")" = 0:0:700
    check_secret postgres_password 0:0:400
    check_secret auth_db_password 999:999:440
    check_secret jwt_secret 1000:1000:400
}

check_backup_secret() {
    check_secret backup_cipher 999:999:400
}
