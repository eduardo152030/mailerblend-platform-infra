#!/bin/sh
# One-time generation of secrets for CT640.
# Run once on the provisioned CT as root, before deploy.sh.
set -eu

# Secrets are written below: create temp files with 0600 from birth.
umask 077

cd "$(dirname "$0")"

: "${INFRA_AGENT_MEMORY_SECRETS_DIR:?Secret directory required}"

mkdir -p -m 700 "$INFRA_AGENT_MEMORY_SECRETS_DIR"

IMAGE="docker.io/akitaonrails/ai-memory:3.7.4@sha256:3a6a6e6ca5ba93a8622aa1686994b5c0800716156d2d771eeab4b8dd7540c26d"

# Ensure a runtime config exists so the token can be generated with the same
# token_pepper that the server will use. Protect config.toml (contains pepper).
if [ ! -f ./config.toml ]; then
    if [ -f ./config.toml.example ]; then
        install -m 600 ./config.toml.example ./config.toml
    else
        echo "config.toml.example missing; cannot bootstrap config.toml"
        exit 1
    fi
else
    chmod 600 ./config.toml
fi

# Generate or reuse the token pepper. It must be persisted in config.toml so
# the server and the generated root token agree.
PEPPER_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/token_pepper"
if [ -f "$PEPPER_FILE" ]; then
    if [ ! -s "$PEPPER_FILE" ]; then
        echo "ERROR: $PEPPER_FILE exists but is empty; refusing to continue." >&2
        exit 1
    fi
    PEPPER=$(cat "$PEPPER_FILE")
else
    PEPPER=$(openssl rand -hex 32)
    TMP_PEPPER=$(mktemp "$INFRA_AGENT_MEMORY_SECRETS_DIR/.token_pepper.XXXXXX")
    printf '%s' "$PEPPER" > "$TMP_PEPPER"
    chmod 400 "$TMP_PEPPER"
    mv -f "$TMP_PEPPER" "$PEPPER_FILE"
fi

# Inject token_pepper into config.toml atomically with mode 0600.
if grep -qE '^token_pepper\s*=\s*""' ./config.toml; then
    sed -E "s|^token_pepper\s*=\s*\"\"|token_pepper = \"$PEPPER\"|" ./config.toml > ./config.toml.tmp
    chmod 600 ./config.toml.tmp
    mv -f ./config.toml.tmp ./config.toml
elif ! grep -qE '^token_pepper\s*=' ./config.toml; then
    awk -v pepper="$PEPPER" '/^\[auth\]$/ { in_auth=1 } in_auth && /^$/ { print "token_pepper = \"" pepper "\""; in_auth=0 } { print }' ./config.toml > ./config.toml.tmp
    chmod 600 ./config.toml.tmp
    mv -f ./config.toml.tmp ./config.toml
fi

TOKEN_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/auth_token"
if [ -f "$TOKEN_FILE" ]; then
    if [ ! -s "$TOKEN_FILE" ]; then
        echo "ERROR: $TOKEN_FILE exists but is empty; remove it manually after verifying no active root token before retrying." >&2
        exit 1
    fi
    echo "Root bearer token already exists; refusing to overwrite."
else
    TMP_TOKEN=$(mktemp "$INFRA_AGENT_MEMORY_SECRETS_DIR/.auth_token.XXXXXX")
    trap 'rm -f "$TMP_TOKEN"' EXIT INT TERM
    if ! docker run --rm -v "$(pwd)/config.toml:/data/config.toml:ro" "$IMAGE" \
        generate-auth-token --config /data/config.toml > "$TMP_TOKEN" || [ ! -s "$TMP_TOKEN" ]; then
        echo "ERROR: failed to generate a non-empty root bearer token." >&2
        exit 1
    fi
    chmod 400 "$TMP_TOKEN"
    mv -f "$TMP_TOKEN" "$TOKEN_FILE"
    chmod 400 "$TOKEN_FILE"
    trap - EXIT INT TERM
    echo "Root bearer token created: $TOKEN_FILE"
fi

echo "Secrets prepared."
