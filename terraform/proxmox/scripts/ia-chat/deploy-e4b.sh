#!/bin/bash
# Desde el repositorio. Reutiliza el instalador y conserva el preset previo en CT630.
set -euo pipefail
cd "$(dirname "$0")/../.."
ssh_opts=(-o UserKnownHostsFile="$HOME/.ssh/known_hosts" -o StrictHostKeyChecking=yes -o BatchMode=yes)
tar -cf - -C "$PWD/services/infra-llm/config" models.ini.template performance-tuning.json \
 -C "$PWD/services/infra-llm/systemd" llama-server.service \
 -C "$PWD/scripts/ia-chat" install-llama.py provision-e4b.py bench-vision.py |
ssh "${ssh_opts[@]}" pve 'set -eu
dir=$(mktemp -d)
cd "$dir"
tar -xf -
export IA_LOCAL_DIR="$dir"
ct() { pct exec 630 -- "$@"; }
ct python3 - <provision-e4b.py
endpoint=direct
if ct test -d /var/lib/lss-inference-supervisor; then
  coproc LOCK { ct flock -n /var/lib/lss-inference-supervisor/request.lock sh -c "echo locked; cat >/dev/null"; }
  read -rt 10 reply <&"${LOCK[0]}" || { echo "CT630 ocupado" >&2; exit 1; }
  test "$reply" = locked
  if ct systemctl is-active --quiet lss-shared-ingress; then endpoint=maintenance; fi
fi
if ct test -f /etc/llama/models.ini; then ct cat /etc/llama/models.ini > before.ini; else touch before.ini; fi
unit=/etc/systemd/system/llama-server.service
existing_unit=false
if ct test -f "$unit"; then
  existing_unit=true
  ct cat "$unit" | cmp -s llama-server.service - || { echo "Unidad divergente" >&2; exit 1; }
  ct systemctl is-enabled --quiet llama-server || { echo "Unidad no habilitada" >&2; exit 1; }
elif test -s before.ini; then
  echo "Falta la unidad existente" >&2
  exit 1
fi
was_active=false
if ct systemctl is-active --quiet llama-server; then was_active=true; fi
available=$(grep ^MemAvailable /proc/meminfo | tr -dc 0-9)
echo "MemAvailable KiB $available"
if "$was_active" && grep -Fxq "[gemma-4-26b]" before.ini; then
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
  if ! "$was_active"; then
    if ct systemctl is-active --quiet llama-server; then ct systemctl stop llama-server; fi
    if ! test -s before.ini; then
      if ! "$existing_unit" && ct systemctl is-enabled --quiet llama-server; then ct systemctl disable llama-server; fi
      return
    fi
    if ! ct cat /etc/llama/models.ini | cmp -s before.ini -; then
      ct tee /etc/llama/models.ini <before.ini >/dev/null
    fi
    return
  fi
  if ct cat /etc/llama/models.ini | cmp -s before.ini - && ct systemctl is-active --quiet llama-server; then return; fi
  ct tee /etc/llama/models.ini <before.ini >/dev/null
  ct systemctl restart llama-server
}
if test -s before.ini; then
  ct cp -an /etc/llama/models.ini /etc/llama/models.ini.before-vision
fi
if ! IA_GUARD_MEMORY=1 python3 install-llama.py ||
   ! ct python3 - "$endpoint" <bench-vision.py; then
  rollback
  exit 1
fi'
