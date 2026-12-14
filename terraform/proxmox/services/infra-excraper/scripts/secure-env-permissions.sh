#!/usr/bin/env bash
# secure-env-permissions.sh — endurece permisos de /opt/infra-excraper/.env
# en el CT infra-excraper (CT 620).
#
# Por defecto ejecuta en modo dry run (solo informa). Con --apply aplica los
# cambios. No lee ni muestra el contenido del fichero .env.
#
# Requisitos verificados antes de tocar nada:
#   - hostname exacto "infra-excraper"
#   - /opt/infra-excraper/.env es fichero regular (no symlink)
#   - propietario uid 1000 (propietario verificado)
#   - un solo enlace duro (nlink == 1)
#   - modo final 0600, aplicado de forma idempotente
#
# Uso:
#   secure-env-permissions.sh            # dry run
#   secure-env-permissions.sh --apply    # aplicar cambios
set -euo pipefail

readonly EXPECTED_HOSTNAME="infra-excraper"
readonly ENV_FILE="/opt/infra-excraper/.env"
readonly TARGET_MODE="600"

APPLY=0
if [[ $# -gt 1 ]]; then
    echo "Uso: $0 [--apply]" >&2
    exit 2
fi
if [[ "${1:-}" == "--apply" ]]; then
    APPLY=1
elif [[ $# -eq 1 ]]; then
    echo "Opción desconocida: $1 (usa --apply para aplicar cambios)" >&2
    exit 2
fi

MODE_LABEL="DRY RUN"
[[ "$APPLY" -eq 1 ]] && MODE_LABEL="APPLY"

fail() {
    echo "ERROR: $*" >&2
    exit 1
}

# --- Puerta de hostname -------------------------------------------------------
current_hostname="$(hostname -s)"
if [[ "$current_hostname" != "$EXPECTED_HOSTNAME" ]]; then
    fail "hostname actual '$current_hostname' != '$EXPECTED_HOSTNAME'; abortando (script exclusivo de infra-excraper)"
fi
echo "[ok] hostname: $current_hostname"

# --- Inspección del fichero (sin leer contenido) ------------------------------
if [[ ! -e "$ENV_FILE" && ! -L "$ENV_FILE" ]]; then
    fail "$ENV_FILE no existe"
fi
if [[ -L "$ENV_FILE" ]]; then
    fail "$ENV_FILE es un symlink; se exige fichero regular"
fi
if [[ ! -f "$ENV_FILE" ]]; then
    fail "$ENV_FILE no es un fichero regular"
fi
echo "[ok] $ENV_FILE existe y es fichero regular (no symlink)"

file_uid="$(stat -c '%u' "$ENV_FILE")"
if [[ "$file_uid" != "1000" ]]; then
    fail "$ENV_FILE pertenece a uid $file_uid; se exige uid 1000 (propietario verificado)"
fi
echo "[ok] propietario: uid 1000"

nlink="$(stat -c '%h' "$ENV_FILE")"
if [[ "$nlink" != "1" ]]; then
    fail "$ENV_FILE tiene $nlink enlaces duros; se exige exactamente 1"
fi
echo "[ok] enlaces duros: $nlink"

current_mode="$(stat -c '%a' "$ENV_FILE")"
echo "[info] modo actual: $current_mode (objetivo: $TARGET_MODE)"

if [[ "$current_mode" == "$TARGET_MODE" ]]; then
    echo "[ok] permisos ya correctos; nada que hacer (idempotente)"
    exit 0
fi

# --- Aplicación ---------------------------------------------------------------
if [[ "$APPLY" -eq 1 ]]; then
    chmod "$TARGET_MODE" "$ENV_FILE"
    new_mode="$(stat -c '%a' "$ENV_FILE")"
    if [[ "$new_mode" != "$TARGET_MODE" ]]; then
        fail "chmod aplicado pero el modo quedó en $new_mode"
    fi
    echo "[ok] chmod $TARGET_MODE aplicado; modo verificado: $new_mode"
else
    echo "[dry-run] se ejecutaría: chmod $TARGET_MODE $ENV_FILE"
    echo "[dry-run] sin cambios aplicados; usa --apply para aplicar"
fi
