#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
temp="$(mktemp -d)"
project="infraauth185-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}"
export INFRA_AUTH_BACKUP_REPO="$temp/repository" INFRA_AUTH_SECRETS_DIR="$temp/secrets"
mkdir "$INFRA_AUTH_BACKUP_REPO" "$INFRA_AUTH_SECRETS_DIR"
for f in postgres_password auth_db_password jwt_secret backup_cipher; do
    openssl rand -hex 32 > "$INFRA_AUTH_SECRETS_DIR/$f"
done
compose() { docker compose -p "$project" "$@"; }
cleanup() {
    compose down --volumes --remove-orphans
    test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$project")"
    test -z "$(docker volume ls -q --filter "label=com.docker.compose.project=$project")"
    test -z "$(docker network ls -q --filter "label=com.docker.compose.project=$project")"
    sudo rm -rf -- "$temp"
    echo 'cleanup=PASS'
}
trap cleanup EXIT
compose config --quiet
compose build postgres
# The Debian image runs PostgreSQL as postgres; the fixture repository is synthetic.
compose run --rm --no-deps --user root --entrypoint chown postgres postgres:postgres /backup
# Compose bind secrets preserve numeric owner/group and mode.
sudo chown 999:999 "$INFRA_AUTH_SECRETS_DIR/auth_db_password" "$INFRA_AUTH_SECRETS_DIR/backup_cipher"
sudo chmod 0440 "$INFRA_AUTH_SECRETS_DIR/auth_db_password"
sudo chmod 0400 "$INFRA_AUTH_SECRETS_DIR/backup_cipher" "$INFRA_AUTH_SECRETS_DIR/postgres_password"
cp "$INFRA_AUTH_SECRETS_DIR/jwt_secret" "$temp/runner-jwt"
sudo chown 1000:1000 "$INFRA_AUTH_SECRETS_DIR/jwt_secret"
sudo chmod 0400 "$INFRA_AUTH_SECRETS_DIR/jwt_secret"
started=$(date +%s%3N)
compose up -d --wait
printf 'readiness_ms=%s\n' "$(( $(date +%s%3N) - started ))"
before=$(compose ps -q | sort)
compose up -d --wait
test "$before" = "$(compose ps -q | sort)"
echo 'compose_second_up_no_recreate=PASS'

pg() { compose exec -T -u postgres postgres psql -XAt -v ON_ERROR_STOP=1 "$@"; }
br() { compose exec -T -u postgres postgres infra-auth-pgbackrest "$@"; }
test "$(pg -c 'SHOW server_version_num')" = 160011
test "$(pg -c "SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname='auth'")" = crm_auth
test "$(pg -c "SELECT count(*) FROM pg_tables WHERE schemaname='auth'")" = 27
test "$(pg -c "SELECT has_schema_privilege('crm_auth','public','CREATE')")" = f
test "$(docker network inspect --format '{{.Internal}}' "${project}_default")" = true
for name in postgres auth mailpit; do
    test "$(docker inspect --format '{{len .HostConfig.PortBindings}}' "$(compose ps -q "$name")")" = 0
done
auth_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(compose ps -q auth)")
mail_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(compose ps -q mailpit)")
smoke=../infra-composable-crm/compose/crm-auth/rehearsal
python3 - "$auth_ip" "$mail_ip" "$temp/runner-jwt" "$temp/identity" "$smoke" <<'PY'
import json,secrets,sys
from pathlib import Path
sys.path.insert(0,sys.argv[5])
from recovery import admin_token
from smoke import request
base="http://"+sys.argv[1]+":9999"
key=Path(sys.argv[3]).read_text().strip()
password=secrets.token_urlsafe(24)
email="pitr@example.test"
status,data=request(base,"/admin/users",{"email":email,"password":password,"email_confirm":True},admin_token(key.encode()))
assert status in {200,201}, status
status,session=request(base,"/token?grant_type=password",{"email":email,"password":password})
assert status==200 and session["expires_in"]==120
assert request("http://"+sys.argv[2]+":8025","/api/v1/messages")[0]==200
Path(sys.argv[4]).write_text(json.dumps({"email":email,"password":password,"id":data["id"]}))
PY
br stanza-create
br check
started=$(date +%s%3N)
br --type=full backup
printf 'base_backup_ms=%s\n' "$(( $(date +%s%3N) - started ))"
pg -c 'CREATE TABLE public.recovery_boundary(id int PRIMARY KEY)'
pg -c 'INSERT INTO public.recovery_boundary VALUES (1)'
pg -c "SELECT pg_create_restore_point('infra_auth185_target')" >/dev/null
pg -c 'INSERT INTO public.recovery_boundary VALUES (2)'
segment=$(pg -c 'SELECT pg_walfile_name(pg_current_wal_insert_lsn())')
started=$(date +%s%3N)
pg -c 'SELECT pg_switch_wal()' >/dev/null
for attempt in {1..30}; do
    if br archive-get "$segment" "/tmp/archive-proof-$segment" >/dev/null 2>&1; then
        archived=1
        break
    fi
    sleep 1
done
test "${archived:-0}" = 1
printf 'archive_delay_ms=%s\n' "$(( $(date +%s%3N) - started ))"
test "$(pg -c 'SELECT count(*) FROM public.recovery_boundary')" = 2

started=$(date +%s%3N)
compose down --volumes
sudo test -d "$INFRA_AUTH_BACKUP_REPO/backup/infra-auth"
# Disposable database volume was lost; restore independently from the external fixture.
compose run --rm --no-deps --user root --entrypoint sh postgres -ec '
  chown postgres:postgres "$PGDATA"
  chmod 700 "$PGDATA"
  exec gosu postgres infra-auth-pgbackrest --type=name --target=infra_auth185_target --target-action=promote --archive-mode=off \
    --recovery-option="restore_command=infra-auth-pgbackrest archive-get %f %p" restore
'
printf 'restore_ms=%s\n' "$(( $(date +%s%3N) - started ))"
# Disable archiving for the isolated recovered instance, including PostgreSQL CLI precedence.
cat > "$temp/restore.yml" <<'YAML'
services:
  postgres:
    command: ["postgres", "-c", "archive_mode=off"]
YAML
if ! docker compose -p "$project" -f compose.yml -f "$temp/restore.yml" up -d --wait; then
    compose logs postgres 2>&1 | grep -Eo 'ERROR: \[[0-9]+\]|recovery ended before configured recovery target was reached|could not start WAL streaming|database files are incompatible with server' || true
    exit 1
fi
test "$(pg -c 'SELECT pg_is_in_recovery()')" = f
test "$(pg -c 'SELECT string_agg(id::text, '"','"' ORDER BY id) FROM public.recovery_boundary')" = 1
auth_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(compose ps -q auth)")
python3 - "$auth_ip" "$temp/identity" "$smoke" <<'PY'
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[3])
from smoke import request
user=json.loads(Path(sys.argv[2]).read_text())
status,session=request("http://"+sys.argv[1]+":9999","/token?grant_type=password",
                       {"email":user["email"],"password":user["password"]})
assert status==200 and session["user"]["id"]==user["id"]
PY
printf 'synthetic_rto_ms=%s\n' "$(( $(date +%s%3N) - started ))"
echo 'pitr_boundary=PASS before=1 after=2 recovered=1; UUID and password preserved'
