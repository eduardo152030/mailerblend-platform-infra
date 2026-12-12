#!/usr/bin/env bash
# Package checked-out source and separately built QA artifacts. No deployments.
set -euo pipefail

if [[ "${IAC_TMP_ACTIVE:-}" != 1 ]]; then
  exec "$(dirname "$0")/../../../scripts/with-iac-tmp" bash "$0" "$@"
fi

[[ $# == 6 ]] || { printf 'Uso: %s <crmapi> <crm-ui> <lambda> <preview> <bundle.mjs> <salida>\n' "$0" >&2; exit 2; }
api=$(realpath "$1")
ui=$(realpath "$2")
backend=$(realpath "$3")
web=$(realpath "$4")
bundle=$(realpath "$5")
output=$(realpath -m "$6")
repo=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)
prefix=terraform/proxmox
crm=services/infra-composable-crm
for tree in "$repo" "$api" "$ui" "$backend" "$web"; do
  git -C "$tree" diff --quiet HEAD
done
[[ -s "$bundle" && -s "$web/dist/contacto.html" ]]
grep -q 'noindex,nofollow' "$web/dist/contacto.html"
if rg -l 'exnixipxv8\.execute-api|googletagmanager\.com/(gtm\.js|ns\.html)' "$web/dist"; then
  printf 'El build de QA contiene una integración externa incompatible.\n' >&2
  exit 1
fi

stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
base_migrations=(00_crm_schema_v2_robusto.sql 01_patch_contacto_nombre_denorm.sql
  04_add_updated_at_pendientes.sql 05_add_updated_at_presupuestos.sql 05_add_urgencia.sql
  06_add_proveedores.sql 07_add_gastos_basico_es.sql 08_add_gastos_triggers.sql
  09_add_gastos_project_key.sql 14_contact_notifications.sql 15_webform_intake_receipts.sql)
paths=("$prefix/scripts/sistenovo-qa.py" "$prefix/$crm/api" "$prefix/$crm/compose/sistenovo-qa")
for migration in "${base_migrations[@]}"; do paths+=("$prefix/$crm/database-schemas/$migration"); done
git -C "$api" archive HEAD "${paths[@]}" | tar -xf - -C "$stage" --strip-components=2
git -C "$ui" archive HEAD "$prefix/$crm/compose/crm-ui" | tar -xf - -C "$stage" --strip-components=2
git -C "$repo" archive HEAD "$prefix/scripts/release-storage.py" | tar -xf - -C "$stage" --strip-components=2
git -C "$repo" archive HEAD "$prefix/services/infra-sistenovo-qa/runtime" | tar -xf - -C "$stage" --strip-components=4
install -m 0644 "$bundle" "$stage/runtime/lead-handler.mjs"
install -m 0644 "$stage/$crm/database-schemas/15_webform_intake_receipts.sql" "$stage/runtime/"
cp -a "$web/dist" "$stage/runtime/preview"
{
  for pair in "runtime:$repo" "crmapi:$api" "crm-ui:$ui" "lambda:$backend" "preview:$web"; do
    printf '%s %s\n' "${pair%%:*}" "$(git -C "${pair#*:}" rev-parse HEAD)"
  done
  printf 'handler sha256 %s\n' "$(sha256sum "$bundle" | cut -d ' ' -f1)"
  printf 'preview sha256 %s\n' "$(cd "$stage/runtime/preview" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -d ' ' -f1)"
} > "$stage/versions.txt"
(
  set -o noclobber
  umask 077
  tar -C "$stage" -czf - . > "$output"
)
