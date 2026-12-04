#!/bin/sh
set -eu
cd "$(dirname "$0")"
. ./preflight.sh
check_identity
umask 077
candidate=$(mktemp)
trap 'rm -f -- "$candidate"' EXIT
if nft list table inet infra_auth_cutover >/dev/null 2>&1; then
    printf '%s\n' 'delete table inet infra_auth_cutover' > "$candidate"
fi
cat /etc/infra-auth/cutover.nft >> "$candidate"
nft -c -f "$candidate"
nft -f "$candidate"
