#!/bin/sh
# Readiness/health probe for infra-agent-memory. Exits non-zero on failure.
set -eu

cd "$(dirname "$0")"
. ./preflight.sh

check_secrets

AI_MEMORY_SERVER_URL="${AI_MEMORY_SERVER_URL:-http://192.168.1.76:49374}"
TOKEN_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/auth_token"
TOKEN=$(cat "$TOKEN_FILE")

curl -fsS "${AI_MEMORY_SERVER_URL}/healthz" >/dev/null
curl -fsS -H "Authorization: Bearer $TOKEN" "${AI_MEMORY_SERVER_URL}/api/v1/workspaces" >/dev/null

echo "Health probe passed for $AI_MEMORY_SERVER_URL"
