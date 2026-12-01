#!/usr/bin/env bash
set -euo pipefail
umask 077

[[ "$(hostname)" == infra-sistenovo-edge && "$(id -u)" == 0 ]]
cd /opt/infra-sistenovo-edge
bash "$(dirname -- "$0")/validate-env.sh" .env
systemctl is-active --quiet sistenovo-sgtm-firewall.service
nft list table inet sistenovo_sgtm >/dev/null
compose=(docker compose --env-file .env)
"${compose[@]}" config --quiet >/dev/null 2>&1 || { echo 'Configuración Compose inválida' >&2; exit 1; }
"${compose[@]}" up -d --wait --wait-timeout 180 sgtm_preview >/dev/null 2>&1 || { echo 'Preview no está healthy' >&2; exit 1; }
curl -fsS --max-time 5 http://127.0.0.1:18092/healthz >/dev/null
"${compose[@]}" up -d --wait --wait-timeout 180 sgtm >/dev/null 2>&1 || { echo 'Serving no está healthy' >&2; exit 1; }
curl -fsS --max-time 5 http://127.0.0.1:18091/healthz >/dev/null
