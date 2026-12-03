#!/bin/sh
# Execute only on the newly provisioned, approved infra-auth CT.
set -eu
cd "$(dirname "$0")"
. ./preflight.sh
check_environment
check_secrets
nft list chain inet infra_auth input >/dev/null
# Pull the approved images before the guest ingress rules are applied.
docker compose config --quiet
docker compose up -d --wait postgres mailpit
docker compose exec -T -u postgres postgres infra-auth-pgbackrest stanza-create
docker compose exec -T -u postgres postgres infra-auth-pgbackrest check
docker compose up -d --wait auth
