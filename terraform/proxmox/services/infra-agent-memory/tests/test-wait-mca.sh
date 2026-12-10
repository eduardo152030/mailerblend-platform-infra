#!/usr/bin/env bash
# Synthetic Bash contract tests for wait-mca.sh (Linux/GNU only).
# Uses private temporary directories and harmless synthetic processes only.
set -euo pipefail
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
SVC_DIR="$(dirname "$SCRIPT_DIR")"
WAIT="$SVC_DIR/bin/wait-mca.sh"
LAUNCH="$SVC_DIR/bin/launch-mca-run.sh"
CANARY="canary-token-PHASE7-9f8e7d6c"

bash -n "$WAIT" "$LAUNCH" "$SCRIPT_DIR/test-wait-mca.sh"
TMPD="$(mktemp -d)"
chmod 700 "$TMPD"
trap 'rm -rf "$TMPD"' EXIT
STATE="$TMPD/state"
PASSED=0

assert_case() {
  local expected_rc="$1" expected_state="$2" out rc json_state
  shift 2
  set +e
  out="$("$WAIT" "$@" --state-dir "$STATE" 2>"$TMPD/stderr")"
  rc=$?
  set -e
  if [ "$rc" -ne "$expected_rc" ]; then
    echo "FAIL: expected rc=$expected_rc got=$rc out=$out" >&2; exit 1
  fi
  if ! grep -q CANARY <<< "$out" && ! grep -q CANARY "$TMPD/stderr"; then :; fi
  json_state="$(python3 -c 'import json,sys; lines=sys.stdin.read().splitlines(); assert len(lines)==1, lines; print(json.loads(lines[0])["state"])' <<< "$out")"
  if [ "$json_state" != "$expected_state" ]; then
    echo "FAIL: expected state=$expected_state got=$json_state" >&2; exit 1
  fi
  if grep -q "$CANARY" <<< "$out" || grep -q "$CANARY" "$TMPD/stderr"; then
    echo "FAIL: canary leaked" >&2; exit 1
  fi
  PASSED=$((PASSED + 1))
}

# 1-2. EXITED with code 0 and nonzero (monitor returns 0, exit code preserved).
R1="$("$LAUNCH" --task-id bash-ok --runs-root "$TMPD/runs" --dry-run-command 'exit 0')"
D1="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["run_dir"])' <<< "$R1")"
assert_case 0 EXITED bash-ok --run-dir "$D1"
R2="$("$LAUNCH" --task-id bash-fail --runs-root "$TMPD/runs" --dry-run-command 'exit 1')"
D2="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["run_dir"])' <<< "$R2")"
assert_case 0 EXITED bash-fail --run-dir "$D2"
[ "$(python3 -c 'import json,sys; print(json.load(sys.stdin)["agent_exit_code"])' <<< "$("$WAIT" bash-fail --run-dir "$D2" --state-dir "$STATE")")" = "1" ]

# 3. Invalid exit file -> INVALID_EXIT (6).
D3="$TMPD/runs/bad-exit/run1"; mkdir -p -m 700 "$D3"
cp "$D1/policy.json" "$D3/policy.json"; : > "$D3/agent.log"; echo 'abc' > "$D3/run1.exit"
assert_case 6 INVALID_EXIT bad-exit --run-dir "$D3" --run-id run1

# 4-5. Repetition observation with escalation enabled -> exit 3, hash only, no canary.
D4="$TMPD/runs/loop/run1"; mkdir -p -m 700 "$D4"
python3 -c 'import json; p=json.load(open("'"$SVC_DIR"'/wait-policy.yaml"))' 2>/dev/null || true
cat > "$D4/policy.json" <<'EOF'
{"policy":{"schema_version":1,"policy_version":"1.0.0-interim","status":"PROPOSED","strategy":"fixed","monitor":{"completion_poll_seconds":1,"diagnostic_interval_seconds":1,"blocking_wait_seconds":5,"idle_threshold_seconds":10,"log_window_bytes":65536,"max_diagnostic_lines":200,"action_pattern":"^[$] "},"repetition":{"observation_threshold":4,"escalate":false},"escalation":{"escalate_on_idle":false,"escalate_on_repetition":true,"allow_process_termination":false,"allow_commercial_fallback":false},"profiles":{"mca":{"agent":"mca","runtime":"local","supervisor_runtimes":{"kimi":{"max_foreground_tool_seconds":60}}}},"overrides":[]},"policy_hash":"placeholder"}
EOF
python3 -c 'import json,hashlib; f="'"$D4"'/policy.json"; d=json.load(open(f)); d["policy_hash"]=hashlib.sha256(json.dumps(d["policy"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest(); json.dump(d,open(f,"w"))'
printf '$ %s\n' "$CANARY" > "$D4/agent.log"
for _ in 1 2 3 4; do echo '$ git status' >> "$D4/agent.log"; done
assert_case 3 REPETITION_OBSERVED loop --run-dir "$D4" --run-id run1

# 6. Idle with escalation enabled -> IDLE (4).
python3 -c 'import json,hashlib; f="'"$D4"'/policy.json"; d=json.load(open(f)); d["policy"]["escalation"]["escalate_on_repetition"]=False; d["policy"]["escalation"]["escalate_on_idle"]=True; d["policy_hash"]=hashlib.sha256(json.dumps(d["policy"],sort_keys=True,separators=(",",":"),ensure_ascii=False).encode()).hexdigest(); json.dump(d,open(f,"w"))'
assert_case 4 IDLE idle-task --run-dir "$D4" --run-id run1 3 1

# 7. Short wait budget -> STILL_RUNNING (5) without killing process.
R7="$("$LAUNCH" --task-id budget --runs-root "$TMPD/runs" --dry-run-command 'sleep 5')"
D7="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["run_dir"])' <<< "$R7")"
assert_case 5 STILL_RUNNING budget --run-dir "$D7" 1 10

# 8-9. Missing/invalid task id or numeric args -> USAGE (2).
assert_case 2 USAGE '../bad' --run-dir "$D1"
assert_case 2 USAGE bash-ok --run-dir "$D1" abc
assert_case 2 USAGE bash-ok --run-dir "$D1" 99999999999999999999

# 10. Secret canary in completed run never leaks.
R10="$("$LAUNCH" --task-id canary-ok --runs-root "$TMPD/runs" --dry-run-command "echo '$CANARY'; exit 0")"
D10="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["run_dir"])' <<< "$R10")"
assert_case 0 EXITED canary-ok --run-dir "$D10"

# 11. Fresh log per run: previous run repetitions do not affect next run.
R11="$("$LAUNCH" --task-id canary-ok --runs-root "$TMPD/runs" --dry-run-command 'echo fresh; exit 0')"
D11="$(python3 -c 'import json,sys; print(json.load(sys.stdin)["run_dir"])' <<< "$R11")"
assert_case 0 EXITED canary-ok --run-dir "$D11"
[ "$D10" != "$D11" ]

echo "OK ($PASSED Bash contract cases passed)"
