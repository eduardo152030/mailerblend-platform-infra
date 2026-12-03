#!/bin/bash
# Build exact reviewed LSS source sequentially; compare local image IDs to CI OCI configs.
set -euo pipefail
[ "${1:-}" = --execute ] || { echo 'Use --execute on CT637 with reviewed source/evidence' >&2; exit 2; }
[ "$(hostname)" = infra-sistenovo-qa ]
root=/opt/lss-qa
source=$root/source
evidence=$root/evidence.json
upstream=$source/terraform/proxmox/services/infra-sistenovo-qa/lss/upstream-artifacts.json
revision=d1df56e49c17dd455a4776efdc666d07cc65a32e
epoch=1796325730
output=$root/runtime-images.env
[ -d "$source" ] && [ -f "$evidence" ] && [ -f "$upstream" ]
[ ! -e "$output" ]
install -d -m 700 "$root/oci-container"
builder=$root/tools/buildx-v0.39.1
if ! "$builder" inspect lssqa-build >/dev/null 2>&1; then
  "$builder" create --name lssqa-build --driver docker-container \
    --driver-opt image=moby/buildkit@sha256:baf6138eb8c37644800c7c913fba051e840ebb9ba13eaf92d92ef9a1712d0b4c \
    --bootstrap
fi
umask 077
for name in crm-api crm-ui signals-worker mock e2e; do
  case "$name" in
    crm-api) context=services/infra-composable-crm/api; file=Dockerfile; arg=CRM_API_REVISION;;
    crm-ui) context=services/infra-composable-crm/compose/crm-ui; file=Dockerfile; arg=CRM_UI_REVISION;;
    signals-worker) context=services/infra-excraper/compose/signals; file=Dockerfile; arg=SIGNALS_WORKER_REVISION;;
    mock|e2e) context=services/infra-sistenovo-qa/lss; file=mock.Dockerfile; arg=SOURCE_REVISION;;
  esac
  expected=$(python3 - "$evidence" "$name" <<'PY'
import json,sys
item=json.load(open(sys.argv[1]))['components'][sys.argv[2]]
assert item['source_commit']=='d1df56e49c17dd455a4776efdc666d07cc65a32e'
print('sha256:'+item['builds'][0]['config_sha256'])
PY
)
  archive=$root/oci-container/$name.tar
  [ ! -e "$archive" ]
  iid=$(mktemp /tmp/lss-image-id-XXXXXX)
  args=("$root/tools/buildx-v0.39.1" build --builder lssqa-build --no-cache --pull=false --platform linux/amd64
        --provenance=false --output "type=oci,dest=$archive,rewrite-timestamp=true"
        --build-arg "$arg=$revision" --iidfile "$iid"
        -f "$source/terraform/proxmox/$context/$file")
  if [ "$name" = crm-ui ]; then
    args+=(--build-arg VITE_CRM_AUTH_ANON_KEY= --build-arg CRM_UI_RUNTIME_AUTH=0)
  fi
  if [ "$name" = mock ] || [ "$name" = e2e ]; then
    args+=(--build-arg PYTHON_IMAGE=docker.io/library/python@sha256:935c3c5b12357a7e10caa9c1e6ca5692344d97cf229832ef584be2cec9fc03df)
  fi
  args+=("$source/terraform/proxmox/$context")
  SOURCE_DATE_EPOCH=$epoch "${args[@]}"
  actual=$(cat "$iid"); rm -f "$iid"
  [ "$actual" = "$expected" ] || { echo "$name OCI config mismatch" >&2; exit 1; }
  docker image load -i "$archive"
  loaded=$(docker image inspect --format '{{.Id}}' "$expected")
  [ "$loaded" = "$expected" ]
  printf '%s %s VERIFIED\n' "$name" "$actual"
done
python3 - "$evidence" "$upstream" "$output" <<'PY'
import json,subprocess,sys
E=json.load(open(sys.argv[1])); U=json.load(open(sys.argv[2]))['artifacts']
def stable_ref(container):
    image=subprocess.check_output(['docker','inspect','--format','{{.Image}}',container],text=True).strip()
    refs=json.loads(subprocess.check_output(['docker','image','inspect','--format','{{json .RepoDigests}}',image],text=True))
    assert refs and all('@sha256:' in ref for ref in refs)
    return sorted(refs)[0]
values={
 'LSS_CRM_API_IMAGE':'sha256:'+E['components']['crm-api']['builds'][0]['config_sha256'],
 'LSS_CRM_UI_IMAGE':'sha256:'+E['components']['crm-ui']['builds'][0]['config_sha256'],
 'LSS_MOCK_IMAGE':'sha256:'+E['components']['mock']['builds'][0]['config_sha256'],
 'LSS_E2E_IMAGE':'sha256:'+E['components']['e2e']['builds'][0]['config_sha256'],
 'LSS_POSTGRES_IMAGE':U['postgresql']['image_reference'],
 'LSS_N8N_IMAGE':U['n8n']['image_reference'],
 'LSS_REDIS_IMAGE':U['redis']['image_reference'],
 'LSS_NGINX_IMAGE':U['crm-ui-nginx']['image_reference'],
 'LSS_GOTRUE_IMAGE':stable_ref('sistenovo-crm-qa-auth-1'),
 'LSS_MAILPIT_IMAGE':stable_ref('sistenovo-crm-qa-mailpit-1'),
}
for name in ('LSS_POSTGRES_IMAGE','LSS_N8N_IMAGE','LSS_REDIS_IMAGE','LSS_NGINX_IMAGE','LSS_GOTRUE_IMAGE','LSS_MAILPIT_IMAGE'):
    subprocess.run(['docker','pull',values[name]],check=True)
with open(sys.argv[3],'x') as f:
    for key,value in values.items(): f.write(f'{key}={value}\n')
print('Immutable runtime image references written; no secrets included.')
PY
"$builder" rm lssqa-build
chmod 600 "$output"
