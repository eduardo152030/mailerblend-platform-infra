#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./preflight.sh
check_identity
candidate=$(mktemp)
trap 'rm -f -- "$candidate"' EXIT
if nft list table inet infra_auth >/dev/null 2>&1; then
    printf '%s\n' 'delete table inet infra_auth' > "$candidate"
fi
cat /etc/infra-auth/isolated.nft >> "$candidate"
nft -c -f "$candidate"
nft -f "$candidate"
