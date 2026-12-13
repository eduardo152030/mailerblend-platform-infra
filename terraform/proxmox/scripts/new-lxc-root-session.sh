#!/usr/bin/env bash
# Apply only a previously authorized standard Docker/LXC creation.
set +x
set -euo pipefail
umask 077

[[ "$#" == 5 && "$1" == --approved-create ]] || {
  echo 'Uso: new-lxc-root-session.sh --approved-create SERVICIO ESTADO VARIABLES BUNDLE' >&2
  exit 2
}
service=$2
state=$(realpath -e -- "$3")
variables=$(realpath -e -- "$4")
bundle=$(realpath -e -- "$5")
[[ "$service" =~ ^[a-z][a-z0-9-]*$ ]]
cd "$(dirname -- "$0")/.."
ctid=$(python3 - "$service" "$bundle" <<'PY'
import json
import sys
from pathlib import Path
import yaml

service, bundle = sys.argv[1:]
declared = yaml.safe_load(Path(f"inventory/services/{service}.yml").read_text())
manifest = json.loads((Path(bundle) / "manifest.json").read_text())
identity = declared["service"]
assert identity["name"] == service == manifest["service_key"]
assert identity["vmid"] == manifest["ct_id"]
assert identity["ip"] == manifest["declared"]["service"]["ip"]
assert declared["monitoring"]["docker"] is True
assert declared["provisioning"]["unprivileged"] is True
assert declared["provisioning"]["ssh"]["enabled"] is True
assert manifest["fixture"] is False
assert json.loads((Path(bundle) / "validation.json").read_text())["result"] == "PASS"
print(identity["vmid"])
PY
)
ssh_pve=(ssh -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o StrictHostKeyChecking=yes -o BatchMode=yes -o ConnectTimeout=5 pve)

# Rule 18 / #362 G-2: in-memory root account integrity check (never prints or persists hashes).
root_account_fingerprint() {
  "${ssh_pve[@]}" 'set -euo pipefail; passwd -S root; entry=$(grep -m1 "^root:" /etc/shadow); [[ -n "$entry" ]]; printf "%s" "$entry" | sha256sum | cut -d" " -f1'
}
verify_root_integrity() {
  local current
  if ! current=$(root_account_fingerprint) || [[ "$current" != "$root_baseline" ]]; then
    printf 'P0 (#362): falta evidencia o cambio de integridad en la cuenta root del host PVE; STOP sin reintentos.\n' >&2
    exit 3
  fi
}

"${ssh_pve[@]}" "pvesh get /cluster/nextid --vmid $ctid" >/dev/null
if ! root_baseline=$(root_account_fingerprint) || [[ $(wc -l <<< "$root_baseline") -ne 2 ]]; then
  printf 'P0 (#362): no se pudo establecer el baseline de integridad root en PVE; STOP antes del ticket.\n' >&2
  exit 3
fi
run=$(mktemp -d "$bundle/root-session.XXXXXX")
"${ssh_pve[@]}" 'cat /etc/pve/pve-root-ca.pem' > "$run/pve-root-ca.pem"
printf '{"proxmox_api_token":null,"proxmox_tls_insecure":false,"proxmox_username":"root@pam"}\n' > "$run/auth-override.tfvars.json"

unset PROXMOX_VE_API_TOKEN PROXMOX_VE_USERNAME PROXMOX_VE_PASSWORD PROXMOX_VE_AUTH_TICKET PROXMOX_VE_CSRF_PREVENTION_TOKEN
unset TF_LOG TF_LOG_CORE TF_LOG_PROVIDER TF_LOG_PATH TF_CLI_ARGS TF_CLI_ARGS_plan TF_CLI_ARGS_apply
tokens=$("${ssh_pve[@]}" "perl -MPVE::AccessControl -e 'print PVE::AccessControl::assemble_ticket(\"root\@pam\"), \"\\n\", PVE::AccessControl::assemble_csrf_prevention_token(\"root\@pam\"), \"\\n\";'")
mapfile -t credentials <<< "$tokens"
unset tokens
[[ "${#credentials[@]}" == 2 && "${credentials[0]}" == PVE:* && -n "${credentials[1]}" ]]
export PROXMOX_VE_AUTH_TICKET="${credentials[0]}" PROXMOX_VE_CSRF_PREVENTION_TOKEN="${credentials[1]}"
unset credentials
export SSL_CERT_FILE="$run/pve-root-ca.pem"

address="proxmox_virtual_environment_container.svc[\"$service\"]"
if ! ./scripts/terraform-cached plan -input=false -parallelism=1 -no-color -lock-timeout=10s -state="$state" \
  -var-file="$variables" -var-file="$bundle/terraform/ssh-bootstrap.auto.tfvars.json" \
  -var-file="$run/auth-override.tfvars.json" -target="$address" -out="$run/create.tfplan" > "$run/plan.log" 2>&1; then
  verify_root_integrity
  printf 'Fallo en el plan privado (STOP sin reintentos ni cambio de credenciales): %s\n' "$run/plan.log" >&2
  exit 1
fi
verify_root_integrity
./scripts/terraform-cached show -json "$run/create.tfplan" | python3 -c '
import json, sys
p=json.load(sys.stdin)
assert p["variables"]["proxmox_api_token"]["value"] is None
assert p["variables"]["proxmox_tls_insecure"]["value"] is False
assert p["variables"]["proxmox_username"]["value"] == "root@pam"
assert list(p["variables"]["lxc_ssh_bootstrap_configs"]["value"]) == [sys.argv[3]]
changes = [r for r in p["resource_changes"] if r["change"]["actions"] != ["no-op"]]
assert [(r["address"], r["change"]["actions"]) for r in changes] == [(sys.argv[1], ["create"])]
a = changes[0]["change"]["after"]
assert a["vm_id"] == int(sys.argv[2]) and a["node_name"] == "pve"
assert a["unprivileged"] is True and a["features"][0]["keyctl"] is True and a["features"][0]["nesting"] is True
print("Plan verificado CT%s: 1 alta, 0 cambios, 0 destrucciones." % a["vm_id"])
' "$address" "$ctid" "$service"
if ! ./scripts/terraform-cached apply -input=false -parallelism=1 -no-color -lock-timeout=10s -state="$state" \
  "$run/create.tfplan" > "$run/apply.log" 2>&1; then
  verify_root_integrity
  printf 'Fallo en el apply privado (STOP sin reintentos ni cambio de credenciales): %s\n' "$run/apply.log" >&2
  exit 1
fi
verify_root_integrity
printf 'Apply completo para %s. Evidencia privada: %s\n' "$address" "$run"
