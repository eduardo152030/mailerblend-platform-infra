#!/usr/bin/env bash
set -euo pipefail

SERVICE="${1:?Usage: deploy-service.sh <service-name> <target-ip>}"
TARGET_IP="${2:?Usage: deploy-service.sh <service-name> <target-ip>}"

# infra-prom requires secret rendering, validation and explicit config reloads.
if [[ "$SERVICE" == "infra-prom" ]]; then
  "$(dirname "$0")/install-ct-disk-hygiene.sh" --apply "root@${TARGET_IP}" "$SERVICE"
  PROM_HOST="$TARGET_IP" exec ./services/infra-prom/deploy-prom.sh
fi

SRC_DIR="services/${SERVICE}"
REMOTE_DIR="/opt/${SERVICE}"

SSH_OPTS=(-o StrictHostKeyChecking=yes -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o BatchMode=yes)
printf -v RSYNC_SSH '%q ' ssh "${SSH_OPTS[@]}"

if [[ ! -d "${SRC_DIR}" ]]; then
  echo "ERROR: Service folder not found: ${SRC_DIR}" >&2
  exit 1
fi

# Reconcile the declared LXC storage profile in the authorized service job.
"$(dirname "$0")/install-ct-disk-hygiene.sh" --apply "root@${TARGET_IP}" "$SERVICE"

echo "==> Deploying ${SERVICE} to ${TARGET_IP}:${REMOTE_DIR}"

# Crear directorios remotos
ssh "${SSH_OPTS[@]}" "root@${TARGET_IP}" "mkdir -p ${REMOTE_DIR}"
storage="$(dirname "$0")/release-storage.py"
path=$(printf '%q' "$REMOTE_DIR")
ssh "${SSH_OPTS[@]}" "root@${TARGET_IP}" "python3 - $path space --docker" < "$storage"


# Copy compose y config usando los mismos SSH_OPTS
rsync -av -e "$RSYNC_SSH" "${SRC_DIR}/compose/" "root@${TARGET_IP}:${REMOTE_DIR}/"

# Si existe carpeta config, copiarla
if [[ -d "${SRC_DIR}/config" ]]; then
  rsync -av -e "$RSYNC_SSH" "${SRC_DIR}/config/" "root@${TARGET_IP}:${REMOTE_DIR}/config/"
fi

# Si existe perm.env, copiarlo al remoto (necesario para Alertmanager SMTP)
if [[ -f "${SRC_DIR}/perm.env" ]]; then
  rsync -av -e "$RSYNC_SSH" "${SRC_DIR}/perm.env" "root@${TARGET_IP}:${REMOTE_DIR}/perm.env"
  ssh "${SSH_OPTS[@]}" "root@${TARGET_IP}" "chmod 600 ${REMOTE_DIR}/perm.env"
else
  echo "WARN: ${SRC_DIR}/perm.env not found (skipping)."
fi

echo "==> Pulling and Starting containers..."
ssh "${SSH_OPTS[@]}" "root@${TARGET_IP}" "cd ${REMOTE_DIR} && docker compose pull && docker compose up -d --wait --wait-timeout 120 --remove-orphans"

ssh "${SSH_OPTS[@]}" "root@${TARGET_IP}" "python3 - $path space --docker" < "$storage"
echo "==> Done. Service ${SERVICE} passed Compose startup checks on ${TARGET_IP}"