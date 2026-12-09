#!/bin/sh
# Deploy infra-agent-memory on CT640. Run as root after setup-secrets.sh.
set -eu

cd "$(dirname "$0")"
. ./preflight.sh

check_identity
check_secrets
check_docker

docker compose -f compose.yml config --quiet
docker compose -f compose.yml up -d --wait

./health-probe.sh
echo "infra-agent-memory deployed and healthy."
