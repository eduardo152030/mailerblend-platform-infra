#!/bin/sh
# Restore or validate an ai-memory backup for CT640.
# Usage:
#   restore.sh --validate-only <snapshot.tar.gz[.age]>
#   restore.sh [--yes] <snapshot.tar.gz[.age]>
set -eu

cd "$(dirname "$0")"
. ./preflight.sh

check_secrets

AI_MEMORY_SERVER_URL="${AI_MEMORY_SERVER_URL:-http://192.168.1.76:49374}"
DATA_DIR="${INFRA_AGENT_MEMORY_DATA_DIR:-/var/lib/docker/volumes/infra-agent-memory_ai-memory-data/_data}"

usage() { echo "Usage: $0 [--validate-only] <snapshot.tar.gz[.age]>"; exit 2; }

validate_only=false
confirm=false
while [ $# -gt 0 ]; do
    case "$1" in
        --validate-only) validate_only=true; shift ;;
        --yes) confirm=true; shift ;;
        -*) usage ;;
        *) break ;;
    esac
done
[ $# -eq 1 ] || usage
input=$1

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

snapshot="$work/snapshot.tar.gz"
if [ "${input%.age}" != "$input" ]; then
    : "${INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY:?age identity required for encrypted backup}"
    age -d -i "$INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY" -o "$snapshot" "$input"
else
    cp "$input" "$snapshot"
fi

# Verify checksum if a companion .sha256 exists.
sha_file="${input%.age}.sha256"
if [ -f "$sha_file" ]; then
    (cd "$(dirname "$sha_file")" && sha256sum -c "$(basename "$sha_file")") >/dev/null
fi

# Isolated validation: extract and check SQLite integrity.
extract="$work/extract"
mkdir -p "$extract"
tar -xzf "$snapshot" -C "$extract"

# ai-memory backup produces a data directory at the archive root.
data_root=$(find "$extract" -maxdepth 2 -name memory.sqlite -print -quit | xargs -r dirname)
if [ -z "$data_root" ] || [ ! -f "$data_root/memory.sqlite" ]; then
    echo "Backup archive does not contain memory.sqlite"
    exit 1
fi

sqlite3 "$data_root/memory.sqlite" "PRAGMA integrity_check;" | grep -q '^ok$'

# Validate git mirror if present next to the snapshot.
mirror="${input%.age}"
mirror="${mirror%.tar.gz}-wiki-mirror"
if [ -d "$mirror" ]; then
    git -C "$mirror" fsck --full >/dev/null
fi

if $validate_only; then
    echo "Restore validation passed for $input"
    exit 0
fi

# Live restore requires explicit confirmation.
if ! $confirm; then
    echo "This will STOP infra-agent-memory and replace $DATA_DIR. Pass --yes to proceed."
    exit 1
fi

check_identity
check_docker

# Stop service and create a safety copy of live data.
docker compose -f compose.yml down
stamp=$(date +%Y%m%d-%H%M%S)
mv "$DATA_DIR" "${DATA_DIR}.pre-restore-$stamp"
mkdir -p "$DATA_DIR"
tar -xzf "$snapshot" -C "$DATA_DIR" --strip-components=1
chown -R 1000:1000 "$DATA_DIR" 2>/dev/null || true

docker compose -f compose.yml up -d --wait
./health-probe.sh
echo "Restore completed. Previous data saved as ${DATA_DIR}.pre-restore-$stamp"
