#!/bin/sh
# Online backup for infra-agent-memory (CT640).
#
# Stages plaintext artifacts in a private temporary directory, encrypts them
# with age, verifies the encrypted snapshot, and publishes only encrypted
# artifacts plus checksums to the off-host backup directory. Plaintext staging
# is always removed. The most recent 7 encrypted snapshots and wiki mirrors are
# retained; older ones are deleted.
#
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

mkdir -p -m 700 "$INFRA_AGENT_MEMORY_BACKUP_DIR"

# Private staging area: plaintext never touches the off-host mount.
STAGE=$(mktemp -d)
chmod 700 "$STAGE"
cleanup() {
    rm -rf "$STAGE"
}
trap cleanup EXIT

stamp=$(date +%Y%m%d-%H%M%S)
base_name="ai-memory-$stamp"
container_snapshot="/data/backups/$base_name.tar.gz"

snapshot_plain="$STAGE/$base_name.tar.gz"
mirror_plain="$STAGE/$base_name-wiki-mirror.tar.gz"

# Online snapshot via ai-memory's SQLite backup API.
docker compose -f compose.yml exec -T \
    -e "AI_MEMORY_SERVER_URL=http://localhost:49374" \
    ai-memory ai-memory backup --to "$container_snapshot"
docker compose cp "ai-memory:$container_snapshot" "$snapshot_plain"
# Remove the snapshot from the container data dir so the volume does not accumulate backups.
docker compose exec -T ai-memory rm -f "$container_snapshot"

# Git mirror of the Markdown wiki (plaintext, in staging).
wiki_dir="$DATA_DIR/wiki"
if [ -d "$wiki_dir" ]; then
    tar -czf "$mirror_plain" -C "$wiki_dir" .
else
    tar -czf "$mirror_plain" -C "$STAGE" --files-from /dev/null
fi

# Encrypt all off-host artifacts.
age -r "$INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT" -o "$snapshot_plain.age" "$snapshot_plain"
age -r "$INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT" -o "$mirror_plain.age" "$mirror_plain"

# Checksums for both plaintext (kept for verification) and encrypted forms.
(cd "$STAGE" && sha256sum "$(basename "$snapshot_plain")" > "$(basename "$snapshot_plain").sha256")
(cd "$STAGE" && sha256sum "$(basename "$snapshot_plain.age")" > "$(basename "$snapshot_plain.age").sha256")
(cd "$STAGE" && sha256sum "$(basename "$mirror_plain")" > "$(basename "$mirror_plain").sha256")
(cd "$STAGE" && sha256sum "$(basename "$mirror_plain.age")" > "$(basename "$mirror_plain.age").sha256")

# Verify the encrypted snapshot before publishing.
INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY="${INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY:-}" ./restore.sh --validate-only "$snapshot_plain.age"

# Publish encrypted artifacts and checksums to the off-host directory.
install -m 600 "$snapshot_plain.age" "$INFRA_AGENT_MEMORY_BACKUP_DIR/$base_name.tar.gz.age"
install -m 600 "$snapshot_plain.age.sha256" "$INFRA_AGENT_MEMORY_BACKUP_DIR/$base_name.tar.gz.age.sha256"
install -m 600 "$snapshot_plain.sha256" "$INFRA_AGENT_MEMORY_BACKUP_DIR/$base_name.tar.gz.sha256"
install -m 600 "$mirror_plain.age" "$INFRA_AGENT_MEMORY_BACKUP_DIR/$base_name-wiki-mirror.tar.gz.age"
install -m 600 "$mirror_plain.age.sha256" "$INFRA_AGENT_MEMORY_BACKUP_DIR/$base_name-wiki-mirror.tar.gz.age.sha256"
install -m 600 "$mirror_plain.sha256" "$INFRA_AGENT_MEMORY_BACKUP_DIR/$base_name-wiki-mirror.tar.gz.sha256"

# Retention: keep the 7 newest encrypted snapshots and mirrors.
for pattern in '*.tar.gz.age' '*-wiki-mirror.tar.gz.age'; do
    find "$INFRA_AGENT_MEMORY_BACKUP_DIR" -maxdepth 1 -name "$pattern" -type f -printf '%T@ %p\n' \
        | sort -rn \
        | tail -n +8 \
        | cut -d' ' -f2- \
        | xargs -r rm -f
    # Also remove orphan checksum files whose artifact was deleted.
    find "$INFRA_AGENT_MEMORY_BACKUP_DIR" -maxdepth 1 -name "${pattern}.sha256" -type f -printf '%T@ %p\n' \
        | sort -rn \
        | tail -n +8 \
        | cut -d' ' -f2- \
        | xargs -r rm -f
done

echo "Backup completed: $INFRA_AGENT_MEMORY_BACKUP_DIR/$base_name.tar.gz.age"
