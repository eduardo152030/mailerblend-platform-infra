#!/bin/sh
# Create per-agent users, API keys and project grants after the first deploy.
# Run as root on CT640. API-key secrets are written to protected files in
# INFRA_AGENT_MEMORY_SECRETS_DIR and must be distributed out-of-band.
set -eu

# API keys are written below: create temp files with 0600 from birth.
umask 077

cd "$(dirname "$0")"
. ./preflight.sh

check_secrets

AI_MEMORY_SERVER_URL="${AI_MEMORY_SERVER_URL:-https://192.168.1.76:49374}"
export AI_MEMORY_SERVER_URL

TOKEN_FILE="$INFRA_AGENT_MEMORY_SECRETS_DIR/auth_token"
TOKEN=$(cat "$TOKEN_FILE")
export AI_MEMORY_AUTH_TOKEN="$TOKEN"

WORKSPACE="${AI_MEMORY_WORKSPACE:-mailerblend}"
PROJECT="${AI_MEMORY_PROJECT:-platform-infra}"

# Run ai-memory CLI through the running container. Use the container-local
# HTTP endpoint so this works both from the host and in isolated test runs.
exec_ai_memory() {
    docker compose -f compose.yml exec -T \
        -e "AI_MEMORY_SERVER_URL=http://localhost:49374" \
        -e "AI_MEMORY_AUTH_TOKEN=$AI_MEMORY_AUTH_TOKEN" \
        ai-memory ai-memory "$@"
}

# Ensure the target project exists and is restricted to root and grant holders.
# Restricted projects require explicit grants, preventing accidental public access.
if ! exec_ai_memory project access --workspace "$WORKSPACE" --project "$PROJECT" --mode restricted >/dev/null 2>&1; then
    # If the project did not exist, create it by writing a marker page and then restrict it.
    exec_ai_memory write-page --workspace "$WORKSPACE" --project "$PROJECT" --path "__init__" --title "Project marker" --body "infra-agent-memory project marker"
    exec_ai_memory project access --workspace "$WORKSPACE" --project "$PROJECT" --mode restricted
fi

user_exists() {
    exec_ai_memory user list --json 2>/dev/null | jq -e --arg u "$1" '.[] | select(.username == $u)' >/dev/null
}

api_key_exists() {
    exec_ai_memory api-key list --json 2>/dev/null | jq -e --arg u "$1" --arg l "$2" '.[] | select(.username == $u and .label == $l)' >/dev/null
}

# Ensure a recoverable root human user exists so the server can restart from a
# backup without requiring [auth].recovery_token.
if ! user_exists "admin"; then
    exec_ai_memory user add-human --username admin --email "admin@infra.local" --name "infra-agent-memory admin"
    exec_ai_memory user patch admin --role root
fi

for agent in codex kimi mca; do
    user="agent-$agent"
    echo "=== Setting up $user ==="

    if ! user_exists "$user"; then
        exec_ai_memory user add-human --username "$user" --email "$user@infra.local" --name "$agent agent"
    else
        echo "User $user already exists, skipping creation."
    fi

    key_file="$INFRA_AGENT_MEMORY_SECRETS_DIR/agent-$agent.key"
    if [ ! -s "$key_file" ]; then
        rm -f "$key_file"
        if api_key_exists "$user" "$agent"; then
            echo "ERROR: server already has API key '$agent' for $user but local $key_file is missing/empty." >&2
            echo "Refusing to skip or silently rotate; operator must reconcile out-of-band." >&2
            exit 4
        fi
        TMP_KEY=$(mktemp "$INFRA_AGENT_MEMORY_SECRETS_DIR/.agent-$agent.key.XXXXXX")
        if ! raw_key=$(exec_ai_memory api-key add --username "$user" --label "$agent"); then
            rm -f "$TMP_KEY"
            echo "ERROR: API key issuance failed for $user; no credential file written." >&2
            exit 1
        fi
        key=$(printf '%s\n' "$raw_key" | head -n 1 | tr -d '[:space:]')
        unset raw_key
        if [ -z "$key" ]; then
            rm -f "$TMP_KEY"
            echo "ERROR: empty API key returned for $user; no credential file written." >&2
            exit 1
        fi
        printf '%s\n' "$key" > "$TMP_KEY"
        unset key
        mv -f "$TMP_KEY" "$key_file"
        chmod 600 "$key_file"
    else
        chmod 600 "$key_file"
        echo "Local API key for $user present; skipping issuance."
    fi

    exec_ai_memory user grant --user "$user" --workspace "$WORKSPACE" --project "$PROJECT" --level write
    echo "Granted write access to $user on $WORKSPACE/$PROJECT."
done

echo "Per-agent setup complete. Credential files:"
for agent in codex kimi mca; do
    echo "  agent-$agent.key: $INFRA_AGENT_MEMORY_SECRETS_DIR/agent-$agent.key"
done
