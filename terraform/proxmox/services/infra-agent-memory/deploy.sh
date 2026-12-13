#!/bin/sh
# Deploy infra-agent-memory on CT640. Run as root after setup-secrets.sh.
set -eu

cd "$(dirname "$0")"
. ./preflight.sh

check_identity
check_secrets
check_docker

# Bootstrap runtime config and TLS if this is a fresh install.
# config.toml holds token_pepper: never world-readable (0600, not 0644).
if [ ! -f ./config.toml ]; then
    if [ -f ./config.toml.example ]; then
        install -m 600 ./config.toml.example ./config.toml
    else
        echo "config.toml.example missing; cannot bootstrap config.toml"
        exit 1
    fi
else
    chmod 600 ./config.toml
fi
./setup-tls.sh

# Validate Compose model before attempting to start.
docker compose -f compose.yml config --quiet
docker compose -f compose.yml up -d --wait

./health-probe.sh
echo "infra-agent-memory deployed and healthy."
