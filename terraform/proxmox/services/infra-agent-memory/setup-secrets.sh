#!/bin/sh
# One-time generation of the root bearer token for CT640.
# Run once on the provisioned CT as root, before deploy.sh.
set -eu

cd "$(dirname "$0")"

: "${INFRA_AGENT_MEMORY_SECRETS_DIR:?Secret directory required}"

mkdir -p -m 700 "$INFRA_AGENT_MEMORY_SECRETS_DIR"

TOKEN_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/auth_token"
if [ -f "$TOKEN_FILE" ]; then
    echo "Token already exists; refusing to overwrite."
    exit 1
fi

IMAGE="docker.io/akitaonrails/ai-memory:3.7.4@sha256:3a6a6e6ca5ba93a8622aa1686994b5c0800716156d2d771eeab4b8dd7540c26d"
install -m 400 /dev/null "$TOKEN_FILE"
docker run --rm "$IMAGE" generate-auth-token > "$TOKEN_FILE"
chmod 400 "$TOKEN_FILE"
echo "Root bearer token created: $TOKEN_FILE"
