#!/bin/sh
# Reproducible test case for upstream issue #311:
# ai-memory v3.7.4 has no non-terminal checkpoint route for managed runs.
# This script starts an isolated container, creates a managed run, and shows
# that POST /workstream/runs/{run_id}/checkpoint returns 404.
set -eu

IMAGE="docker.io/akitaonrails/ai-memory:3.7.4@sha256:3a6a6e6ca5ba93a8622aa1686994b5c0800716156d2d771eeab4b8dd7540c26d"
NAME="ai-memory-checkpoint-repro"
PORT="149374"
TOKEN=""

cleanup() {
    docker rm -f "$NAME" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "=== Starting isolated ai-memory v3.7.4 ==="
docker run -d --name "$NAME" -p "127.0.0.1:${PORT}:49374" \
    -e AI_MEMORY_BIND=0.0.0.0:49374 \
    -e AI_MEMORY_ALLOWED_HOSTS="localhost,127.0.0.1" \
    "$IMAGE" >/dev/null

# Wait for health endpoint.
for i in 1 2 3 4 5; do
    if curl -fsS "http://127.0.0.1:${PORT}/healthz" >/dev/null 2>&1; then
        break
    fi
    sleep 1
done

echo "=== Generating root bearer token ==="
TOKEN=$(docker exec "$NAME" ai-memory generate-auth-token)
export AI_MEMORY_AUTH_TOKEN="$TOKEN"

echo "=== Creating a managed run ==="
RUN_RESPONSE=$(curl -fsS -X POST "http://127.0.0.1:${PORT}/workstream/runs" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d '{
        "workspace": "mailerblend",
        "project": "checkpoint-repro",
        "cwd": "/tmp/repo",
        "repo_fingerprint": "repo",
        "worktree_fingerprint": "worktree",
        "agent": "codex",
        "lease_owner": "repro"
    }')
RUN_ID=$(printf '%s' "$RUN_RESPONSE" | sed -n 's/.*"run_id":"\([^"]*\)".*/\1/p')
if [ -z "$RUN_ID" ]; then
    echo "Failed to create managed run; response: $RUN_RESPONSE"
    exit 1
fi
echo "Created run: $RUN_ID"

echo "=== Attempting non-terminal checkpoint (expected 404) ==="
HTTP_STATUS=$(curl -s -o /tmp/checkpoint-repro-body.json -w '%{http_code}' \
    -X POST "http://127.0.0.1:${PORT}/workstream/runs/${RUN_ID}/checkpoint" \
    -H "Authorization: Bearer $TOKEN" \
    -H "Content-Type: application/json" \
    -d '{"checkpoint_id":"repro-001","events":[]}')

echo "HTTP status: $HTTP_STATUS"
cat /tmp/checkpoint-repro-body.json
if [ "$HTTP_STATUS" = "404" ]; then
    echo ""
    echo "REPRODUCED: v3.7.4 returns 404; no non-terminal checkpoint route exists."
    exit 0
else
    echo ""
    echo "UNEXPECTED: got $HTTP_STATUS instead of 404."
    exit 1
fi
