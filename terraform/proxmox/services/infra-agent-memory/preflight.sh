#!/bin/sh
# Shared preflight checks for infra-agent-memory (CT640).
# Source this file; do not execute it directly for side effects.

set -eu

EXPECTED_HOSTNAME=infra-agent-memory
EXPECTED_MAC=02:4d:42:00:06:40

check_identity() {
    test "$(hostname -s)" = "$EXPECTED_HOSTNAME"
    test "$(cat /sys/class/net/eth0/address)" = "$EXPECTED_MAC"
}

check_secret() {
    file="$INFRA_AGENT_MEMORY_SECRETS_DIR/$1"
    test -f "$file"
    test ! -L "$file"
    test "$(stat -c '%u:%g:%a' "$file")" = "$2"
}

check_secrets() {
    : "${INFRA_AGENT_MEMORY_SECRETS_DIR:?Secret directory required}"
    test -d "$INFRA_AGENT_MEMORY_SECRETS_DIR"
    test "$(stat -c '%u:%g:%a' "$INFRA_AGENT_MEMORY_SECRETS_DIR")" = 0:0:700
    check_secret auth_token 0:0:400
}

check_docker() {
    docker version >/dev/null 2>&1
}

check_data_volume() {
    : "${INFRA_AGENT_MEMORY_DATA_DIR:?Data directory required}"
    test -d "$INFRA_AGENT_MEMORY_DATA_DIR"
}
