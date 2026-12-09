#!/bin/sh
# Online backup for infra-agent-memory (CT640).
# Produces:
#   - ai-memory online snapshot (tar.gz)
#   - SHA-256 checksum
#   - git mirror of /data/wiki
#   - age-encrypted copy for off-host storage
#   - isolated restore validation
# Environment:
#   INFRA_AGENT_MEMORY_SECRETS_DIR
#   INFRA_AGENT_MEMORY_BACKUP_DIR        (mounted off-host directory)
#   INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT
#   INFRA_AGENT_MEMORY_DATA_DIR          (default: Docker named volume path)
set -eu

cd "$(dirname "$0")"
. ./preflight.sh

check_identity
check_secrets
check_docker

: "${INFRA_AGENT_MEMORY_BACKUP_DIR:?Backup directory required}"
: "${INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT:?age recipient required}"

DATA_DIR="${INFRA_AGENT_MEMORY_DATA_DIR:-/var/lib/docker/volumes/infra-agent-memory_ai-memory-data/_data}"

mkdir -p "$INFRA_AGENT_MEMORY_BACKUP_DIR/snapshots" "$INFRA_AGENT_MEMORY_BACKUP_DIR/wiki-mirror"
stamp=$(date +%Y%m%d-%H%M%S)
base_name="ai-memory-$stamp"
container_snapshot="/data/backups/$base_name.tar.gz"
local_snapshot="$INFRA_AGENT_MEMORY_BACKUP_DIR/snapshots/$base_name.tar.gz"

# Online snapshot via ai-memory's SQLite backup API.
docker compose -f compose.yml exec -T ai-memory ai-memory backup --to "$container_snapshot"
docker compose cp "ai-memory:$container_snapshot" "$local_snapshot"
sha256sum "$local_snapshot" > "$local_snapshot.sha256"

# Git mirror of the Markdown wiki.
wiki_dir="$DATA_DIR/wiki"
mirror_dir="$INFRA_AGENT_MEMORY_BACKUP_DIR/wiki-mirror/$base_name"
if [ -d "$wiki_dir" ]; then
    if [ ! -d "$mirror_dir" ]; then
        git init --bare "$mirror_dir"
    fi
    if [ -d "$wiki_dir/.git" ]; then
        git -C "$wiki_dir" push -q "$mirror_dir" HEAD:refs/heads/archive || \
            git -C "$wiki_dir" push -q "$mirror_dir" main:refs/heads/archive || true
    else
        tmp_mirror=$(mktemp -d)
        cp -a "$wiki_dir/." "$tmp_mirror/" 2>/dev/null || true
        git -C "$tmp_mirror" init -q
        git -C "$tmp_mirror" add -A
        git -C "$tmp_mirror" -c user.email=backup@infra.local -c user.name=backup commit -q -m "wiki mirror $stamp" || true
        git -C "$tmp_mirror" push -q "$mirror_dir" HEAD:refs/heads/archive || true
        rm -rf "$tmp_mirror"
    fi
fi

# Encrypt the snapshot for off-host transport/storage.
age -r "$INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT" -o "$local_snapshot.age" "$local_snapshot"
sha256sum "$local_snapshot.age" > "$local_snapshot.age.sha256"

# Isolated restore validation (does not touch live data).
./restore.sh --validate-only "$local_snapshot.age"

echo "Backup completed: $local_snapshot.age"
