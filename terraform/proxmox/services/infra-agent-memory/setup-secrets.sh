#!/bin/sh
# One-time generation of secrets for CT640.
# Run once on the provisioned CT as root, before deploy.sh.
set -eu

cd "$(dirname "$0")"

: "${INFRA_AGENT_MEMORY_SECRETS_DIR:?Secret directory required}"

mkdir -p -m 700 "$INFRA_AGENT_MEMORY_SECRETS_DIR"

IMAGE="docker.io/akitaonrails/ai-memory:3.7.4@sha256:3a6a6e6ca5ba93a8622aa1686994b5c0800716156d2d771eeab4b8dd7540c26d"

# Ensure a runtime config exists so the token can be generated with the same
# token_pepper that the server will use.
if [ ! -f ./config.toml ]; then
    if [ -f ./config.toml.example ]; then
        install -m 644 ./config.toml.example ./config.toml
    else
        echo "config.toml.example missing; cannot bootstrap config.toml"
        exit 1
    fi
fi

# Generate or reuse the token pepper. It must be persisted in config.toml so
# the server and the generated root token agree.
PEPPER_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/token_pepper"
if [ -f "$PEPPER_FILE" ]; then
    PEPPER=$(cat "$PEPPER_FILE")
else
    PEPPER=$(openssl rand -hex 32)
    install -m 400 /dev/null "$PEPPER_FILE"
    printf '%s' "$PEPPER" > "$PEPPER_FILE"
    chmod 400 "$PEPPER_FILE"
fi

# Inject token_pepper into config.toml if it is unset/empty.
if grep -qE '^token_pepper\s*=\s*""' ./config.toml; then
    # POSIX sed in-place is tricky; write a temp file.
    sed -E "s|^token_pepper\s*=\s*\"\"|token_pepper = \"$PEPPER\"|" ./config.toml > ./config.toml.tmp
    mv ./config.toml.tmp ./config.toml
    chmod 644 ./config.toml
elif ! grep -qE '^token_pepper\s*=' ./config.toml; then
    # No token_pepper line; append it under [auth].
    awk -v pepper="$PEPPER" '/^\[auth\]$/ { in_auth=1 } in_auth && /^$/ { print "token_pepper = \"" pepper "\""; in_auth=0 } { print }' ./config.toml > ./config.toml.tmp
    mv ./config.toml.tmp ./config.toml
    chmod 644 ./config.toml
fi

TOKEN_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/auth_token"
if [ -f "$TOKEN_FILE" ]; then
    echo "Root bearer token already exists; refusing to overwrite."
else
    install -m 400 /dev/null "$TOKEN_FILE"
    docker run --rm -v "$(pwd)/config.toml:/data/config.toml:ro" "$IMAGE" \
        generate-auth-token --config /data/config.toml > "$TOKEN_FILE"
    chmod 400 "$TOKEN_FILE"
    echo "Root bearer token created: $TOKEN_FILE"
fi

echo "Secrets prepared."
