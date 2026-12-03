#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./preflight.sh
check_environment
check_secrets
docker compose exec -T -u postgres postgres infra-auth-pgbackrest check
docker compose exec -T -u postgres postgres infra-auth-pgbackrest --type=full backup
