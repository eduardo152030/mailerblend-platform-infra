#!/bin/bash
# Receive reviewed ct637.conf on stdin. Preserve inode for the existing bind mount.
set -euo pipefail
test "$(hostname)" = infra-sistenovo-qa
cd /opt/lss-qa
exec 9>/tmp/lss-qa-heavy.lock
flock -n 9
conf=source/terraform/proxmox/services/infra-sistenovo-qa/lss/private-https/ct637.conf
router=lss-integrated-qa-router-1
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
cat > "$tmp"
cmp -s "$tmp" "$conf" && { echo UNCHANGED; exit 0; }
test "$(sha256sum "$conf" | cut -d' ' -f1)" = a5101327cbcdb6e7c94e990c32536ec48efd51a90edd7aca8a2f1b986a26ba9f
backup=$(mktemp backups/health-XXXXXX)
cp "$conf" "$backup"
trap 'cat "$backup" > "$conf"; docker exec "$router" nginx -s reload' ERR
cat "$tmp" > "$conf"
docker exec "$router" nginx -t
docker exec "$router" nginx -s reload
echo "Applied with backup $backup"
