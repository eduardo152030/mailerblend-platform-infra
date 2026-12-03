#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
case "${1:---pitr}" in
    --isolated) profile=isolated ;;
    --pitr) profile=pitr ;;
    *) exit 2 ;;
esac
temp="$(mktemp -d)"
project="infraauth185-${GITHUB_RUN_ID:-local}-${GITHUB_RUN_ATTEMPT:-1}-$profile"
export INFRA_AUTH_SECRETS_DIR="$temp/secrets"
mkdir "$INFRA_AUTH_SECRETS_DIR"
compose_files=(-f compose.yml)
if [[ "$profile" = pitr ]]; then
    export INFRA_AUTH_BACKUP_REPO="$temp/repository"
    mkdir "$INFRA_AUTH_BACKUP_REPO"
    openssl rand -hex 32 > "$INFRA_AUTH_SECRETS_DIR/backup_cipher"
    compose_files+=(-f compose.backup.yml)
else
    unset INFRA_AUTH_BACKUP_REPO INFRA_AUTH_BACKUP_SOURCE INFRA_AUTH_EXTERNAL_BACKUP_ENABLED
fi
for f in postgres_password auth_db_password jwt_secret; do
    openssl rand -hex 32 > "$INFRA_AUTH_SECRETS_DIR/$f"
done
compose() { docker compose -p "$project" "${compose_files[@]}" "$@"; }
foreign() { docker compose -p "$project-foreign" -f compose.yml "$@"; }
cleanup() {
    compose down --volumes --remove-orphans
    if [[ "$profile" = isolated ]]; then
        foreign down --volumes --remove-orphans
    fi
    for name in "$project" "$project-foreign"; do
        test -z "$(docker ps -aq --filter "label=com.docker.compose.project=$name")"
        test -z "$(docker volume ls -q --filter "label=com.docker.compose.project=$name")"
        test -z "$(docker network ls -q --filter "label=com.docker.compose.project=$name")"
    done
    sudo rm -rf -- "$temp"
    echo 'cleanup=PASS'
}
trap cleanup EXIT
compose config --quiet
compose build postgres
# The Debian image runs PostgreSQL as postgres; the fixture repository is synthetic.
if [[ "$profile" = pitr ]]; then
    compose run --rm --no-deps --user root --entrypoint chown postgres postgres:postgres /backup
    sudo chown 999:999 "$INFRA_AUTH_SECRETS_DIR/backup_cipher"
    sudo chmod 0400 "$INFRA_AUTH_SECRETS_DIR/backup_cipher"
fi
# Compose bind secrets preserve numeric owner/group and mode.
sudo chown 999:999 "$INFRA_AUTH_SECRETS_DIR/auth_db_password"
sudo chmod 0440 "$INFRA_AUTH_SECRETS_DIR/auth_db_password"
sudo chmod 0400 "$INFRA_AUTH_SECRETS_DIR/postgres_password"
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
status,renewed=request(base,"/token?grant_type=refresh_token",{"refresh_token":session["refresh_token"]})
assert status==200 and renewed["refresh_token"]!=session["refresh_token"]
assert request(base,"/logout",{},renewed["access_token"])[0]==204
assert request(base,"/token?grant_type=refresh_token",{"refresh_token":renewed["refresh_token"]})[0] in {400,401,403}
assert request(base,"/recover",{"email":email})[0]==200
for _ in range(10):
    _,inbox=request("http://"+sys.argv[2]+":8025","/api/v1/messages")
    if any(any(a["Address"]==email for a in m["To"]) for m in inbox["messages"]):
        break
    import time
    time.sleep(1)
else:
    raise AssertionError("Synthetic recovery missing from Mailpit")
print("synthetic_auth=PASS login refresh revocation local_recovery")
Path(sys.argv[4]).write_text(json.dumps({"email":email,"password":password,"id":data["id"]}))
PY
if [[ "$profile" = isolated ]]; then
    foreign up -d --wait postgres
    foreign_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(foreign ps -q postgres)")
    local_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(compose ps -q postgres)")
    image=$(docker inspect --format '{{.Image}}' "$(compose ps -q postgres)")
    probe=(docker run --rm --network "container:$(compose ps -q auth)" --entrypoint pg_isready "$image" -t 2 -h)
    "${probe[@]}" "$local_ip"
    probe_status=0
    "${probe[@]}" "$foreign_ip" || probe_status=$?
    test "$probe_status" = 2
    echo 'auth_db_path=PASS local reachable; foreign synthetic DB unreachable'
    test "$(pg -c 'SHOW archive_mode')" = off
    test "$(pg -c 'SHOW fsync')" = on
    test "$(pg -c 'SHOW full_page_writes')" = on
    test "$(pg -c 'SHOW synchronous_commit')" = on
    test -z "$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/backup"}}{{.Destination}}{{end}}{{end}}' "$(compose ps -q postgres)")"
    compose stop auth postgres
    compose up -d --wait
    auth_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(compose ps -q auth)")
    python3 - "$auth_ip" "$temp/identity" "$smoke" <<'PYTEST'
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[3])
from smoke import request
user=json.loads(Path(sys.argv[2]).read_text())
status,session=request("http://"+sys.argv[1]+":9999","/token?grant_type=password",
                       {"email":user["email"],"password":user["password"]})
assert status==200 and session["user"]["id"]==user["id"]
print("isolated_local_persistence=PASS archive_mode_off_default_durability")
PYTEST
    mail_ip=$(docker inspect --format '{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}' "$(compose ps -q mailpit)")
    printf 'CRM_REHEARSAL_JWT_SECRET=%s\n' "$(cat "$temp/runner-jwt")" |
        python3 "$smoke/recovery.py" "$auth_ip" "$mail_ip"
    exit 0
fi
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
if ! docker compose -p "$project" "${compose_files[@]}" -f "$temp/restore.yml" up -d --wait; then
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
