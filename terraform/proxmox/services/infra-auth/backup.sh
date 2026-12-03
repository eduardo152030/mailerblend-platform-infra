#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./preflight.sh
check_environment
check_secrets
docker compose exec -T -u postgres postgres infra-auth-backrest check
docker compose exec -T -u postgres postgres infra-auth-backrest --type=full backup
