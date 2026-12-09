#!/bin/sh
# Readiness/health probe for infra-agent-memory. Exits non-zero on failure.
set -eu

cd "$(dirname "$0")"
. ./preflight.sh

check_secrets

AI_MEMORY_SERVER_URL="${AI_MEMORY_SERVER_URL:-https://192.168.1.76:49374}"
TOKEN_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/auth_token"
TOKEN=$(cat "$TOKEN_FILE")

# Self-signed cert: verify TLS is present without requiring a trusted CA.
curl -fsSk "${AI_MEMORY_SERVER_URL}/healthz" >/dev/null

# Authenticated API surface.
curl -fsSk -H "Authorization: Bearer $TOKEN" "${AI_MEMORY_SERVER_URL}/api/v1/workspaces" >/dev/null

# Negative authorization check: missing or invalid bearer token must be rejected.
if curl -fsSk "${AI_MEMORY_SERVER_URL}/api/v1/workspaces" >/dev/null 2>&1; then
    echo "ERROR: unauthenticated request to /api/v1/workspaces succeeded"
    exit 1
fi
if curl -fsSk -H "Authorization: Bearer invalid-token" "${AI_MEMORY_SERVER_URL}/api/v1/workspaces" >/dev/null 2>&1; then
    echo "ERROR: invalid bearer token was accepted"
    exit 1
fi

echo "Health probe passed for $AI_MEMORY_SERVER_URL"
