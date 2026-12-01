#!/usr/bin/env bash
# Ejecutar en PVE. Antes de B verifica el filtro con listeners temporales.
set -euo pipefail

[[ "$(hostname)" == pve ]]
[[ "$(pct exec 638 -- hostname)" == infra-sistenovo-edge ]]
[[ "$(pct exec 109 -- hostname)" == edge-router ]]
pct exec 638 -- nft list table inet sistenovo_sgtm
case "${1:-}" in
  before-start)
    pct exec 638 -- timeout 30s python3 -c '
import socket
import time
with socket.create_server(("192.168.1.138", 18091)) as serving, \
     socket.create_server(("192.168.1.138", 18092)) as preview:
    time.sleep(25)
' &
    listeners=$!
    trap 'wait "$listeners" || true' EXIT
    ;;
  running) ;;
  *) exit 2 ;;
esac
for port in 18091 18092; do
  pct exec 109 -- bash -c '
    for attempt in 1 2 3 4 5; do
      if timeout 2 bash -c "exec 3<>/dev/tcp/192.168.1.138/$1"; then exit 0; fi
      sleep 1
    done
    exit 1
  ' bash "$port"
  if timeout 2 bash -c 'exec 3<>"/dev/tcp/192.168.1.138/$1"' bash "$port"; then
    echo "FAIL: PVE alcanza TCP $port" >&2
    exit 1
  else
    [[ $? == 124 ]] || { echo "FAIL: rechazo TCP $port sin evidencia de DROP" >&2; exit 1; }
  fi
  printf 'TCP %s: CT109 permitido, PVE bloqueado\n' "$port"
done
pct exec 638 -- nft list table inet sistenovo_sgtm
