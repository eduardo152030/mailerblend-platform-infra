#!/usr/bin/env bash
# Package local, committed deployment sources and prebuilt artifacts. Does not install.
set -euo pipefail

if [[ "${IAC_TMP_ACTIVE:-}" != 1 ]]; then
  exec "$(dirname "$0")/../../../scripts/with-iac-tmp" bash "$0" "$@"
fi

[[ $# == 6 ]] || { printf 'Uso: %s <web-repo> <dist> <lambda-repo> <handler> <artifact-dir> <archive>\n' "$0" >&2; exit 2; }
web=$(realpath "$1")
dist=$(realpath "$2")
lambda=$(realpath "$3")
handler=$(realpath "$4")
images=$(realpath "$5")
archive=$(realpath -m "$6")
repo=$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)
prefix=terraform/proxmox
crm=services/infra-composable-crm
for tree in "$repo" "$web" "$lambda"; do
  [[ -z "$(git -C "$tree" status --porcelain --untracked-files=normal)" ]]
done
[[ -s "$handler" && -s "$dist/contacto.html" ]]
grep -q 'content="noindex,nofollow"' "$dist/contacto.html"
if rg -l 'data\.sistenovo\.es/(6r6A|ns\.html)|googletagmanager\.com/(gtm\.js|ns\.html)' "$dist" -g '*.html'; then
  printf 'El build de QA contiene tags externos en su HTML.\n' >&2
  exit 1
fi

stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
base_migrations=(00_crm_schema_v2_robusto.sql 01_patch_contacto_nombre_denorm.sql
  04_add_updated_at_pendientes.sql 05_add_updated_at_presupuestos.sql 05_add_urgencia.sql
  06_add_proveedores.sql 07_add_gastos_basico_es.sql 08_add_gastos_triggers.sql
  09_add_gastos_project_key.sql 14_contact_notifications.sql 15_webform_intake_receipts.sql
  16_contactos_email_canonico.sql 17_form_notifications.sql 18_form_qualification.sql
  19_opportunity_attribution.sql 20_task_reminders.sql
  21_webform_attribution_v1.sql 22_webform_attribution_lifecycle.sql)
paths=("$prefix/scripts/sistenovo-qa.py" "$prefix/$crm/api" "$prefix/$crm/compose/sistenovo-qa")
for migration in "${base_migrations[@]}"; do paths+=("$prefix/$crm/database-schemas/$migration"); done
git -C "$repo" archive HEAD "${paths[@]}" | tar -xf - -C "$stage" --strip-components=2
git -C "$repo" archive HEAD "$prefix/scripts/release-storage.py" | tar -xf - -C "$stage" --strip-components=2
git -C "$repo" archive HEAD "$prefix/services/infra-sistenovo-qa/runtime" | tar -xf - -C "$stage" --strip-components=4
rm -- "$stage/runtime/private-edge.conf" "$stage/runtime/private-edge-upstream.conf" "$stage/runtime/route53-private-qa.json"
install -m 0644 "$handler" "$stage/runtime/lead-handler.mjs"
install -m 0644 "$stage/$crm/database-schemas/15_webform_intake_receipts.sql" "$stage/runtime/"
cp -a "$dist" "$stage/runtime/preview"
mkdir "$stage/images"
for file in crm-api.tar crm-ui.tar image-ids.env image-source.txt; do
  install -m 0644 "$images/$file" "$stage/images/$file"
done
awk -F= '
  $1 !~ /^QA_CRM_(API|UI)_IMAGE$/ || $2 !~ /^sha256:[0-9a-f]+$/ || length($2)!=71 || seen[$1]++ { exit 1 }
  END { if (NR!=2) exit 1 }
' "$stage/images/image-ids.env"
image_source=$(cat "$stage/images/image-source.txt")
[[ "$image_source" =~ ^[0-9a-f]{40}$ ]]
git -C "$repo" diff --quiet "$image_source" HEAD -- "$prefix/$crm/api" "$prefix/$crm/compose/crm-ui"
python3 - "$stage/images" "$image_source" <<'PYVERIFY'
import hashlib
import json
from pathlib import Path
import sys
import tarfile

directory = Path(sys.argv[1])
revision = sys.argv[2]
ids = dict(line.split("=", 1) for line in (directory / "image-ids.env").read_text().splitlines())
for kind in ("api", "ui"):
    with tarfile.open(directory / f"crm-{kind}.tar") as archive:
        manifest, = json.load(archive.extractfile("manifest.json"))
        raw = archive.extractfile(manifest["Config"]).read()
        assert "sha256:" + hashlib.sha256(raw).hexdigest() == ids[f"QA_CRM_{kind.upper()}_IMAGE"]
        config = json.loads(raw)
        assert config["architecture"] == "amd64" and config["os"] == "linux"
        assert config["config"]["Labels"]["org.opencontainers.image.revision"] == revision
PYVERIFY
{
  printf 'runtime %s\n' "$(git -C "$repo" rev-parse HEAD)"
  printf 'lambda %s\n' "$(git -C "$lambda" rev-parse HEAD)"
  printf 'web %s\n' "$(git -C "$web" rev-parse HEAD)"
  printf 'platform linux/amd64\n'
  printf 'web-profile attribution-integrated-qa ct637 https://qa-web.mailerblend.com\n'
} > "$stage/versions.txt"
(
  cd "$stage"
  find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS
  set -o noclobber
  umask 077
  tar -czf - . > "$archive"
)
sha256sum "$archive"
