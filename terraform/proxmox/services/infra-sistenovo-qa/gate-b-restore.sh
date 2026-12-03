#!/bin/bash
# CT637 Gate B: disposable restored phase3 only; never contact the running QA DB.
set -euo pipefail
umask 077
if [ "${1:-}" != --execute ]; then
  echo 'Use --execute <ciphertext> <key-file> <pg-bin> <repo-api> <venv-python>' >&2
  exit 2
fi
shift
ciphertext=$1
key_file=$2
pg_bin=$3
api_dir=$4
python=$5
[ -f "$ciphertext" ] && [ ! -L "$ciphertext" ]
[ -f "$key_file" ] && [ ! -L "$key_file" ]
[ $(( $(stat -c %a "$key_file") & 077 )) -eq 0 ]
[ -x "$pg_bin/initdb" ] && [ -x "$pg_bin/pg_restore" ]
[ -d "$api_dir/tests" ] && [ -x "$python" ]
work=$(mktemp -d /tmp/ct637-gateb-restore-XXXXXX)
port=$($python -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
data=$work/data
socket=$work/socket
mkdir -m 700 "$socket"
dump=$work/restored.dump
cleanup() {
  set +e
  if [ -f "$data/postmaster.pid" ]; then "$pg_bin/pg_ctl" -D "$data" -m fast -w stop >/dev/null 2>&1; fi
  rm -f "$dump"
  rm -rf "$data" "$socket"
}
trap cleanup EXIT
started=$(date +%s)
# Symmetric key is read by GPG, never printed. No plaintext survives cleanup.
gpg --no-options --batch --yes --pinentry-mode loopback --no-symkey-cache \
  --passphrase-file "$key_file" --decrypt "$ciphertext" > "$dump" 2>/dev/null
"$pg_bin/initdb" -D "$data" --auth=trust --no-sync --no-locale --encoding=UTF8 -U postgres --no-instructions > "$work/initdb.log"
"$pg_bin/pg_ctl" -D "$data" -l "$work/postgres.log" -o "-k $socket -p $port -c listen_addresses=''" -w start >/dev/null
"$pg_bin/createdb" -h "$socket" -p "$port" -U postgres phase3
"$pg_bin/pg_restore" -h "$socket" -p "$port" -U postgres -d phase3 --no-owner --no-privileges "$dump" > "$work/pg_restore.log" 2>&1
rm -f "$dump"
export PATH="$pg_bin:$PATH"
export PYTHONPATH=app
export PGUSER=postgres
export PHASE3_PG_SOCKET="$socket"
export PHASE3_PG_PORT="$port"
export PHASE3_PG_BIN="$pg_bin"
export LSS_TEST_PG_BIN="$pg_bin"
cd "$api_dir"
set +e
"$python" -m pytest -q -rs -o asyncio_default_fixture_loop_scope=function tests > "$work/tests.log" 2>&1
result=$?
set -e
summary=$(tail -n 30 "$work/tests.log" | grep -E '[0-9]+ passed' | tail -n 1)
finished=$(date +%s)
python3 - "$work" "$result" "$summary" "$started" "$finished" <<'PY'
import json,sys
from pathlib import Path
work=Path(sys.argv[1]); code=int(sys.argv[2]); elapsed=int(sys.argv[5])-int(sys.argv[4])
record={'result':'PASS' if code==0 else 'FAIL','ct_id':637,'target_database':'phase3',
        'disposable':True,'tcp_disabled':True,'restore_files_verified':True,
        'test_summary':sys.argv[3],'rto_seconds':elapsed,'stable_sistenovo_qa_untouched':True}
(work/'restore-receipt.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(record))
PY
[ "$result" -eq 0 ]
printf 'RESTORE_WORK=%s\n' "$work"
