#!/bin/bash
# Desde el repositorio. Reutiliza el instalador y conserva el preset previo en CT630.
set -euo pipefail
cd "$(dirname "$0")/../.."
ssh_opts=(-o UserKnownHostsFile="$HOME/.ssh/known_hosts" -o StrictHostKeyChecking=yes -o BatchMode=yes)
tar -cf - -C "$PWD/services/infra-llm/config" models.ini.template performance-tuning.json \
 -C "$PWD/services/infra-llm/systemd" llama-server.service \
 -C "$PWD/scripts/ia-chat" install-llama.py bench-e4b.py |
ssh "${ssh_opts[@]}" pve 'set -eu
dir=$(mktemp -d)
cd "$dir"
tar -xf -
export IA_LOCAL_DIR="$dir"
ct() { pct exec 630 -- "$@"; }
ct test -r /root/models/gemma-4-E4B-it-UD-Q4_K_XL.gguf
ct cat /etc/llama/models.ini > before.ini
available=$(grep ^MemAvailable /proc/meminfo | tr -dc 0-9)
if ! grep -Fxq "[gemma-4-26b]" before.ini; then test "$available" -ge 22020096; fi
if grep -Fxq "[gemma-4-26b]" before.ini; then
  ct cp -an /etc/llama/models.ini /etc/llama/models.ini.before-e4b
  ct systemctl stop llama-server
  trap "ct systemctl start llama-server" EXIT
  sleep 3
  available=$(grep ^MemAvailable /proc/meminfo | tr -dc 0-9)
  echo "MemAvailable KiB $available"
  test "$available" -ge 22020096
  trap - EXIT
fi
rollback() {
  ct tee /etc/llama/models.ini <before.ini >/dev/null
  ct systemctl restart llama-server
}
trap "rollback" ERR
python3 install-llama.py
ct python3 - <bench-e4b.py
trap - ERR'
