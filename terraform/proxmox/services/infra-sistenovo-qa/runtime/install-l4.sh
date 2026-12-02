set -euo pipefail
umask 077
test "$(hostname)" = infra-sistenovo-qa
cd /opt/sistenovo-qa
stage=$1
[[ "$stage" =~ ^/var/backups/sistenovo-qa-l4\.[a-zA-Z0-9]+$ ]]
(cd "$stage"; sha256sum -c SHA256SUMS)
test "$(df -Pm . | awk 'END{ print $4 }')" -ge 2048
p=sistenovo-crm-qa
pg=$p-postgres-1
q=(docker exec "$pg" psql -X -U postgres -d sistenovo_qa -At -v ON_ERROR_STOP=1)
[[ $("${q[@]}" -c "select current_database() || '|' || (to_regclass('offline_manual_batches') is not null)") == 'sistenovo_qa|true' ]]
for kind in api ui; do
  tag=sistenovo-ct637-crm-$kind:l4-consent
  docker load -i "$stage/images/crm-$kind.tar"
  id=$(docker image inspect -f '{{.Id}}' "$tag")
  expected=$(tar -xOf "$stage/images/crm-$kind.tar" manifest.json | python3 -c 'import json,sys; print(json.load(sys.stdin)[0]["Config"].split(".")[0])')
  docker image save "$tag" > "$stage/loaded.tar"
  tar -xOf "$stage/loaded.tar" manifest.json | python3 -c 'import json,sys; assert json.load(sys.stdin)[0]["Config"].split("/")[-1].split(".")[0]==sys.argv[1]' "$expected"
  rm "$stage/loaded.tar"
  [[ $(docker image inspect -f '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$tag") == c8def932302c865477c46b399dc8cc40d34f5bc8 ]]
  printf 'QA_CRM_%s_IMAGE=%s\n' "${kind^^}" "$id" >> "$stage/loaded-image-ids.env"
done
c=(docker compose -p "$p" --profile qa-mailpit-verified -f services/infra-composable-crm/compose/sistenovo-qa/compose.yml -f runtime/compose.yml -f runtime/compose.attribution-candidate.yml -f runtime/compose.offline-phase4a.yml --env-file qa.env --env-file candidate.env --env-file phase4a.env)
mkdir -m 755 "$stage/web"
tar -xzf "$stage/web-ct637.tar.gz" -C "$stage/web" --no-same-owner
chmod 0755 "$stage/web"
test -s "$stage/web/contacto.html"
test -s "$stage/web/index.html"
cp -p candidate.env "$stage/previous-candidate.env"
cp -p runtime/lead-handler.mjs "$stage/previous-lead-handler.mjs"
for s in api ui proxy auth lead-gateway worker; do docker inspect -f '{{.Name}} {{.Image}}' "$p-$s-1"; done > "$stage/previous-images.txt"
ready() {
  local proxy attempt
  proxy=$(docker inspect -f '{{(index .NetworkSettings.Networks "sistenovo-crm-qa_default").IPAddress}}' "$p-proxy-1") || return
  for attempt in {1..15}; do
    if [[ $(curl -fsS --max-time 2 "http://$proxy:8080/_svc/ready" 2>/dev/null) == '{"db":"ok"}' ]]; then
      docker exec "$p-preview-1" nginx -t
      return
    fi
    sleep 1
  done
  return 1
}
restore_runtime() {
  bash runtime/lifecycle.sh candidate-edge-check </dev/null || return
  docker stop "$p-lead-gateway-1" "$p-worker-1" "$p-api-1" || return
  cp -p "$stage/previous-candidate.env" candidate.env || return
  cp -p "$stage/previous-lead-handler.mjs" runtime/lead-handler.mjs || return
  if [[ -d "$stage/previous-preview" ]]; then
    if [[ -d runtime/preview ]]; then mv runtime/preview "$stage/failed-preview" || return; fi
    mv "$stage/previous-preview" runtime/preview || return
  fi
  docker start "$p-auth-1" &&
    "${c[@]}" up -d --force-recreate --no-deps --no-build --pull never --wait api ui proxy preview lead-gateway worker &&
    ready &&
    bash runtime/lifecycle.sh candidate-ingress </dev/null
}
rollback() {
  local status=$?
  trap - ERR
  if restore_runtime; then
    printf '%s\n' 'Restored prior QA runtime; any applied schema change remains additive' >&2
  else
    printf '%s\n' 'Rollback readiness failed; ingress remains closed' >&2
  fi
  exit "$status"
}
trap rollback ERR
bash runtime/lifecycle.sh candidate-edge-check </dev/null
docker stop "$p-lead-gateway-1" "$p-worker-1" "$p-api-1" "$p-auth-1"
[[ $("${q[@]}" -c "select count(*) from pg_stat_activity where datname=current_database() and pid<>pg_backend_pid() and backend_type='client backend'") == 0 ]]
tar --acls --xattrs --numeric-owner -cpf "$stage/runtime.tar" .
tar -tf "$stage/runtime.tar" > "$stage/runtime-toc.txt"
grep -Fxq './candidate.env' "$stage/runtime-toc.txt"
docker exec "$pg" pg_dump -U postgres -d sistenovo_qa -Fc > "$stage/qa.dump"
test -s "$stage/qa.dump"
docker exec -i "$pg" pg_restore -l < "$stage/qa.dump" > "$stage/qa-toc.txt"
grep -q 'TABLE public conversiones_offline' "$stage/qa-toc.txt"
(cd "$stage"; sha256sum runtime.tar qa.dump previous-images.txt > BACKUP.sha256; sha256sum -c BACKUP.sha256)
schema=services/infra-composable-crm/database-schemas/27_l4_consent_compatibility.sql
install -m 0644 "$stage/27_l4_consent_compatibility.sql" "$schema"
docker exec -i "$pg" psql -X -U postgres -d sistenovo_qa -v ON_ERROR_STOP=1 < "$schema"
[[ $("${q[@]}" -c "select pg_get_constraintdef(oid) like '%SNAPSHOT_VALIDATED%' from pg_constraint where conrelid='public.webform_ads_evidence'::regclass and conname='webform_ads_evidence_state_check'") == t ]]
[[ $("${q[@]}" -c "select ('security_barrier=true' = any(reloptions)) and has_table_privilege('crm_offline_export',oid,'SELECT') from pg_class where oid='public.offline_conversion_eligibility'::regclass") == t ]]
python3 - "$stage/loaded-image-ids.env" <<'PY'
import os, pathlib, sys
p=pathlib.Path('candidate.env')
ids=dict(line.split('=',1) for line in pathlib.Path(sys.argv[1]).read_text().splitlines())
fd=os.open('candidate-l4.new',os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
with os.fdopen(fd,'w') as stream:
    for line in p.read_text().splitlines():
        name=line.split('=',1)[0]
        stream.write((name+'='+ids.pop(name) if name in ids else line)+'\n')
    assert not ids
os.replace('candidate-l4.new',p)
PY
mv runtime/preview "$stage/previous-preview"
mv "$stage/web" runtime/preview
install -m 0644 "$stage/lead-handler.mjs" runtime/lead-handler.mjs
bash runtime/lifecycle.sh candidate-plan
docker start "$p-auth-1"
"${c[@]}" up -d --force-recreate --no-deps --no-build --pull never --wait api ui proxy preview lead-gateway worker
ready
proxy=$(docker inspect -f '{{(index .NetworkSettings.Networks "sistenovo-crm-qa_default").IPAddress}}' "$p-proxy-1")
curl -fsS "http://$proxy:8080/version.json"
bash runtime/lifecycle.sh candidate-ingress </dev/null
trap - ERR
printf 'CT637 installed with rollback in %s\n' "$stage"
