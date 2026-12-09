#!/bin/sh
# Restore or validate an ai-memory backup for CT640.
#
# Usage:
#   restore.sh --validate-only <snapshot.tar.gz[.age]>
#   restore.sh [--yes] <snapshot.tar.gz[.age]>
#
# Validation decrypts the artifact (when encrypted), verifies checksums for
# both the encrypted and decrypted forms, checks SQLite integrity, and starts
# a temporary ai-memory container against the extracted data to confirm the
# application responds to health and API probes.
set -eu

cd "$(dirname "$0")"
. ./preflight.sh

check_secrets

AI_MEMORY_SERVER_URL="${AI_MEMORY_SERVER_URL:-https://192.168.1.76:49374}"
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

# Determine base name for companion checksum files.
base="$(basename "$input")"
base="${base%.age}"
base="${base%.tar.gz}"

snapshot="$work/snapshot.tar.gz"
if [ "${input%.age}" != "$input" ]; then
    : "${INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY:?age identity required for encrypted backup}"

    # Verify the encrypted artifact checksum before touching the plaintext form.
    age_sha_file="${input}.sha256"
    if [ -f "$age_sha_file" ]; then
        (cd "$(dirname "$age_sha_file")" && sha256sum -c "$(basename "$age_sha_file")") >/dev/null
    fi

    age -d -i "$INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY" -o "$snapshot" "$input"
else
    cp "$input" "$snapshot"
fi

# Verify the decrypted snapshot checksum against the plaintext form we just
# produced in the private staging directory.
sha_file="${input%.age}.sha256"
if [ -f "$sha_file" ]; then
    cp "$sha_file" "$work/"
    mv "$snapshot" "$work/$base.tar.gz"
    (cd "$work" && sha256sum -c "$(basename "$sha_file")") >/dev/null
    snapshot="$work/$base.tar.gz"
fi

# Extract and check SQLite integrity.
extract="$work/extract"
mkdir -p "$extract"
tar -xzf "$snapshot" -C "$extract"

data_root=$(find "$extract" -maxdepth 2 -name memory.sqlite -print -quit | xargs -r dirname)
if [ -z "$data_root" ] || [ ! -f "$data_root/memory.sqlite" ]; then
    echo "Backup archive does not contain memory.sqlite"
    exit 1
fi

python3 -c "import sqlite3,sys; db=sys.argv[1]; c=sqlite3.connect(db); r=c.execute('PRAGMA integrity_check;').fetchone(); sys.exit(0 if r and r[0]=='ok' else 1)" "$data_root/memory.sqlite"

# Verify the encrypted wiki mirror if it exists next to the snapshot.
mirror_age="$(dirname "$input")/${base}-wiki-mirror.tar.gz.age"
if [ -f "$mirror_age" ]; then
    mirror_sha="${mirror_age}.sha256"
    if [ -f "$mirror_sha" ]; then
        (cd "$(dirname "$mirror_sha")" && sha256sum -c "$(basename "$mirror_sha")") >/dev/null
    fi
    age -d -i "$INFRA_AGENT_MEMORY_BACKUP_AGE_IDENTITY" -o "$work/mirror.tar.gz" "$mirror_age"
    mkdir -p "$work/mirror"
    tar -xzf "$work/mirror.tar.gz" -C "$work/mirror"
fi

# Application-level validation: start a throwaway container with the restored data.
validate_image="docker.io/akitaonrails/ai-memory:3.7.4@sha256:3a6a6e6ca5ba93a8622aa1686994b5c0800716156d2d771eeab4b8dd7540c26d"
val_name="ai-memory-restore-validation-$$-$(od -An -N4 -tu /dev/urandom | tr -d ' ')"
val_port=$(python3 -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
val_token_file="$work/validate_token"

# Generate the validation token using the same config (and token_pepper) as the
# restored data, otherwise the server rejects the probe token.
if [ -f "$data_root/config.toml" ]; then
    docker run --rm -v "$data_root:/data:ro" "$validate_image" generate-auth-token --config /data/config.toml 2>/dev/null | tail -1 > "$val_token_file"
else
    docker run --rm "$validate_image" generate-auth-token 2>/dev/null | tail -1 > "$val_token_file"
fi
chmod 400 "$val_token_file"
val_token=$(cat "$val_token_file")

val_cleanup() {
    docker stop "$val_name" >/dev/null 2>&1 || true
    docker rm "$val_name" >/dev/null 2>&1 || true
}
trap 'val_cleanup; rm -rf "$work"' EXIT

docker run -d --user 0:0 --name "$val_name" \
    -p "127.0.0.1:${val_port}:49374" \
    -v "$data_root:/data" \
    -v "$val_token_file:/run/secrets/auth_token:ro" \
    -e AI_MEMORY_DATA_DIR=/data \
    -e AI_MEMORY_BIND=0.0.0.0:49374 \
    -e AI_MEMORY_ALLOWED_HOSTS="localhost,127.0.0.1" \
    -e AI_MEMORY_AUTH__BEARER_TOKEN_FILE=/run/secrets/auth_token \
    "$validate_image" >/dev/null

for i in $(seq 1 30); do
    if curl -fsSk -H "Authorization: Bearer $val_token" "http://127.0.0.1:${val_port}/api/v1/projects" >/dev/null 2>&1; then
        break
    fi
    sleep 1
done
if ! curl -fsSk -H "Authorization: Bearer $val_token" "http://127.0.0.1:${val_port}/api/v1/projects" >/dev/null 2>&1; then
    echo "ERROR: restored data failed application validation (API did not respond)"
    exit 1
fi
val_cleanup
# The validation container may leave stale serve locks if it did not shut down
# cleanly; remove them so the live restore can start.
rm -f "$data_root/.serve.lock" "$data_root/.serve.lock.holder" "$data_root/ai-memory.pid" 2>/dev/null || true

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

# Rollback helper: restore previous data on failure.
rollback() {
    echo "Live restore failed; rolling back to ${DATA_DIR}.pre-restore-$stamp"
    docker compose -f compose.yml down >/dev/null 2>&1 || true
    rm -rf "$DATA_DIR"
    mv "${DATA_DIR}.pre-restore-$stamp" "$DATA_DIR"
    docker compose -f compose.yml up -d --wait
    echo "Rollback completed."
    exit 1
}

if ! tar -xzf "$snapshot" -C "$DATA_DIR"; then
    rollback
fi
chown -R 1000:1000 "$DATA_DIR" 2>/dev/null || true
# A backup taken while the server was running may contain stale serve locks.
rm -f "$DATA_DIR/.serve.lock" "$DATA_DIR/.serve.lock.holder" "$DATA_DIR/ai-memory.pid" 2>/dev/null || true

if ! docker compose -f compose.yml up -d --wait; then
    rollback
fi
if ! ./health-probe.sh; then
    echo "ERROR: health-probe failed for restored service"
    rollback
fi

echo "Restore completed. Previous data saved as ${DATA_DIR}.pre-restore-$stamp"
