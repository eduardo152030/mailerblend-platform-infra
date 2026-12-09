#!/bin/sh
# Create per-agent users and API keys after the first deploy.
# Run as root on CT640. Captured tokens must be distributed out-of-band.
set -eu

cd "$(dirname "$0")"
. ./preflight.sh

check_secrets

AI_MEMORY_SERVER_URL="${AI_MEMORY_SERVER_URL:-http://192.168.1.76:49374}"
export AI_MEMORY_SERVER_URL

TOKEN_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/auth_token"
TOKEN=$(cat "$TOKEN_FILE")
export AI_MEMORY_AUTH_TOKEN="$TOKEN"

WORKSPACE="${AI_MEMORY_WORKSPACE:-mailerblend}"
PROJECT="${AI_MEMORY_PROJECT:-platform-infra}"

for agent in codex kimi mca; do
    user="agent-$agent"
    echo "=== Setting up $user ==="
    docker compose exec -T ai-memory ai-memory user add-human \
        --username "$user" --email "$user@infra.local" --name "$agent agent" --yes || true
    docker compose exec -T ai-memory ai-memory api-key add \
        --username "$user" --label "$agent" || true
    docker compose exec -T ai-memory ai-memory user grant \
        --user "$user" --workspace "$WORKSPACE" --project "$PROJECT" --level write || true
done

echo "Per-agent setup complete. Distribute the API keys shown above to each agent station."
