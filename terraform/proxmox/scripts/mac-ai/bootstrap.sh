#!/usr/bin/env bash
set -euo pipefail
umask 077

if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[0-9a-f]{40}$ ]]; then
  printf 'Uso: bootstrap.sh <commit-sha-completo>\n' >&2
  exit 2
fi
for command in curl tar; do
  command -v "$command" >/dev/null 2>&1 || { printf 'Falta %s.\n' "$command" >&2; exit 1; }
done
REF=$1
TMP=$(mktemp -d /tmp/mac-ai-bootstrap.XXXXXXXX)
trap 'rm -rf -- "$TMP"' EXIT
curl --fail --silent --show-error --location \
  "https://codeload.github.com/eduardo152030/mailerblend-platform-infra/tar.gz/$REF" \
  --output "$TMP/source.tar.gz"
tar -xzf "$TMP/source.tar.gz" -C "$TMP"
SOURCE="$TMP/mailerblend-platform-infra-$REF/terraform/proxmox/scripts/mac-ai"
[ -f "$SOURCE/install.sh" ] || { printf 'El commit no contiene el instalador.\n' >&2; exit 1; }
exec bash "$SOURCE/install.sh"
