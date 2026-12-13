# Agent Memory WSL Client

This runbook enables Kimi, Codex and Mac Coding Agent (MCA) to read, write, share and
recover persistent engineering memory on CT640 `infra-agent-memory` via the WSL
wrapper or native MCP stdio bridge.

- Endpoint: `https://192.168.1.76:49374`
- Image: `akitaonrails/ai-memory:3.7.4`
- Interface: MCP HTTP endpoint (`/mcp`) with JSON-RPC `tools/call`
- Transport: TLS with the pinned self-signed CA

## Security model

- The wrapper only sends credentials over HTTPS to the approved CT640 origin
  (`192.168.1.76:49374`). HTTP, other hosts/ports and HTTP redirects are
  rejected before any credential file is read.
- Each agent uses its own native API key (`aim_...`), stored in a regular file
  with mode `0600` or stricter. Symlinks are rejected.
- The wrapper validates JSON-RPC response IDs and treats both transport errors
  and MCP `isError` results as failures.
- The same WSL Unix account can read both `agent-kimi.key` and `agent-mca.key`,
  so the agent name is a workflow attribution signal, **not an OS-level security
  boundary**.

## One-time setup

1. Create the local config directory and set restrictive permissions:

   ```bash
   mkdir -p -m 700 ~/.config/infra-agent-memory
   chmod 700 ~/.config/infra-agent-memory
   ```

2. Install the pinned CA certificate. Use the approved credential distribution
   channel (do not rely on root SSH remaining enabled):

   ```bash
   # Place infra-agent-memory.crt in the directory via the approved channel.
   chmod 600 ~/.config/infra-agent-memory/ca.crt
   ```

3. Install your agent API key, also via the approved channel:

   ```bash
   AGENT=kimi  # set to your agent: kimi, mca, or codex after operator delivery
   chmod 600 "$HOME/.config/infra-agent-memory/agent-$AGENT.key"
   ```

4. Add the wrapper to your PATH. From the repository root:

   ```bash
   export PATH="$PWD/terraform/proxmox/services/infra-agent-memory/bin:$PATH"
   # Optional: set a default identity for the session
   export AI_MEMORY_AGENT=kimi
   ```

The wrapper never sends the root token and keeps each workflow identity separate.

## Codex native MCP onboarding (issue #332 / #361)

> **Reference runtime (D-090, 2026-12-13):** use `codex-cli >= 0.177.4` (pinned
> at `0.177.4` via `npm install -g @openai/codex@0.177.4`) with
> `model = "gpt-6.3-astra"` in `~/.codex/config.toml`. Codex CLI `0.166.0`
> rejects `gpt-6.3-astra` on ChatGPT accounts. Verify with
> `python3 scripts/check-codex-runtime.py` before running reviews or automation.

The `agent-codex` identity already exists on CT640 with `write` access to
`mailerblend/platform-infra` (granted by `setup-auth.sh`) and
`mailerblend/linkedin-sourcing` (PR #417). Its private key must
never be shared with or replaced by another agent's key, nor given root/admin
privileges.

1. **Operator/PO-only atomic key delivery.** Because `/etc/infra-agent-memory/secrets`
   is root-only (`0700`) on CT640, the Product Owner or an explicitly authorized
   operator must install the key without printing it to stdout, shell history,
   GitHub, Outline or Agent Memory. Run the single fail-closed block below: it
   requires a valid root-integrity baseline ([Rule 18](../../.clinerules/18-pve-host-credentials.md))
   before delivery, stages into a private `0600` temporary file (never truncating
   an existing key on failure), and verifies the baseline is unchanged afterward.
   Any failure stops execution; **STOP and escalate to the Product Owner** on any
   root status/hash mismatch:

   ```bash
   set -euo pipefail
   repo_root=$(git rev-parse --show-toplevel)
   wrapper="$repo_root/terraform/proxmox/services/infra-agent-memory/bin/memory"
   [ -x "$wrapper" ] || { echo "Run from a checkout containing infra-agent-memory" >&2; exit 1; }
   if [ "${AI_MEMORY_CONFIG_DIR+x}" = x ] && [ -z "$AI_MEMORY_CONFIG_DIR" ]; then
     echo "AI_MEMORY_CONFIG_DIR must not be empty" >&2
     exit 1
   fi
   cfg_dir=${AI_MEMORY_CONFIG_DIR:-$HOME/.config/infra-agent-memory}
   python3 - "$cfg_dir/ca.crt" <<'PY'
   import pathlib, ssl, stat, sys
   p = pathlib.Path(sys.argv[1])
   st = p.lstat()
   if p.is_symlink() or not p.is_file() or (stat.S_IMODE(st.st_mode) & ~0o644):
       sys.exit("ca.crt must be a regular non-symlink file with mode 0644 or stricter")
   ssl.create_default_context(cafile=str(p))
   PY
   ssh_pve=(ssh -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o StrictHostKeyChecking=yes -o BatchMode=yes -o ControlMaster=no -o ControlPath=none pve)
   root_check='bash -o pipefail -c '\''test "$(id -u)" = 0 && passwd -S root && test "$(grep -c "^root:" /etc/shadow)" = 1 && grep "^root:" /etc/shadow | sha256sum'\'''
   pre_state=$("${ssh_pve[@]}" "$root_check")
   if [ ! -e "$cfg_dir" ]; then
     mkdir -m 700 "$cfg_dir"
   fi
   [ -d "$cfg_dir" ] && [ ! -L "$cfg_dir" ] \
     && [ "$(stat -c '%u:%a' "$cfg_dir")" = "$(id -u):700" ] \
     || { echo "Credential directory must be owned by you, non-symlink, mode 0700: $cfg_dir" >&2; exit 1; }
   tmp_key=$(mktemp "$cfg_dir/.agent-codex.key.XXXXXX")
   trap 'rm -f "$tmp_key"' EXIT
   chmod 600 "$tmp_key"
   delivery_rc=0
   "${ssh_pve[@]}" 'pct exec 640 -- cat /opt/infra-agent-memory/secrets/agent-codex.key' > "$tmp_key" || delivery_rc=$?
   if [ "$delivery_rc" -eq 0 ] && [ "$(stat -c '%a' "$tmp_key")" = "600" ] \
     && python3 -c 'import re,sys; s=open(sys.argv[1],encoding="utf-8").read().strip(); sys.exit(0 if re.fullmatch(r"aim_[A-Za-z0-9_-]+", s) else 1)' "$tmp_key"; then
     delivery_rc=0
   else
     [ "$delivery_rc" -ne 0 ] || delivery_rc=1
   fi
   hash_rc=0
   remote_hash=$("${ssh_pve[@]}" 'pct exec 640 -- sha256sum /opt/infra-agent-memory/secrets/agent-codex.key' | awk '{print $1}') || hash_rc=$?
   post_rc=0
   post_state=$("${ssh_pve[@]}" "$root_check") || post_rc=$?
   if [ "$post_rc" -ne 0 ] || [ "$pre_state" != "$post_state" ]; then
     printf 'P0 INTEGRITY CHECK FAILED (rc=%s) — preserve evidence, notify PO, and open a P0 issue per Rule 18:\nPRE:  %s\nPOST: %s\n' "$post_rc" "$pre_state" "$post_state" >&2
     exit 1
   fi
   [ "$delivery_rc" -eq 0 ] || { echo "Key delivery/validation failed; existing key left untouched" >&2; exit "$delivery_rc"; }
   # Confirm the staged key matches the dedicated agent-codex.key provisioned on
   # CT640 and authenticates over MCP (no shared-memory writes).
   local_hash=$(sha256sum "$tmp_key" | awk '{print $1}')
   [ "$hash_rc" -eq 0 ] && [ -n "$remote_hash" ] && [ "$local_hash" = "$remote_hash" ] \
     || { echo "Staged key does not match CT640 agent-codex.key; existing key left untouched" >&2; exit 1; }
   "$wrapper" --agent codex --server "https://192.168.1.76:49374" \
     --token-file "$tmp_key" --ca-file "$cfg_dir/ca.crt" \
     --workspace mailerblend --project platform-infra status >/dev/null \
     || { echo "Staged key failed CT640 authentication; existing key left untouched" >&2; exit 1; }
   # Verify ownership (SHA-256 match to CT640's dedicated agent-codex.key above,
   # plus server-attributed write/read probe) in a subshell with explicit
   # fail-closed exits (`set -e` is ignored on the left of `||`), so the final
   # PVE postflight ALWAYS runs afterward.
   gate_rc=0
   (
     probe_path="scratch/codex-key-owner-$(basename "$tmp_key").md"
     "$wrapper" --agent codex --server "https://192.168.1.76:49374" \
       --token-file "$tmp_key" --ca-file "$cfg_dir/ca.crt" \
       --workspace mailerblend --project platform-infra write \
       --path "$probe_path" --title "Codex key ownership probe" --body "Ownership verification probe." || exit 1
     "$wrapper" --agent codex --server "https://192.168.1.76:49374" \
       --token-file "$tmp_key" --ca-file "$cfg_dir/ca.crt" \
       --workspace mailerblend --project platform-infra read --path "$probe_path" \
       | head -n 5 | grep -q '^author: agent-codex ' || exit 1
     "$wrapper" --agent codex --server "https://192.168.1.76:49374" \
       --token-file "$tmp_key" --ca-file "$cfg_dir/ca.crt" \
       --workspace mailerblend --project platform-infra write \
       --path "$probe_path" --title "Superseded Codex key probe" --body "Disposable ownership probe; no operational content." \
       || echo "Warning: probe tombstone update failed (ownership already verified)" >&2
   ) || gate_rc=$?
   # Final PVE integrity check after all privileged PVE operations, on both success and failure.
   final_rc=0
   final_state=$("${ssh_pve[@]}" "$root_check") || final_rc=$?
   if [ "$final_rc" -ne 0 ] || [ "$pre_state" != "$final_state" ]; then
     printf 'P0 FINAL INTEGRITY CHECK FAILED (rc=%s) — preserve evidence, notify PO, and open a P0 issue per Rule 18:\nPRE:   %s\nFINAL: %s\n' "$final_rc" "$pre_state" "$final_state" >&2
     exit 1
   fi
   [ "$gate_rc" -eq 0 ] || { echo "Ownership verification failed; existing key left untouched" >&2; exit "$gate_rc"; }
   mv -fT "$tmp_key" "$cfg_dir/agent-codex.key"
   trap - EXIT
   echo "agent-codex.key verified, authenticated, installed, and PVE root state unchanged"
   ```

   Install both `agent-codex.key` and `ca.crt` in the **exact WSL distribution
   and Unix user** the MCP client launches (for example `wsl -d Ubuntu` default
   user), honoring `AI_MEMORY_CONFIG_DIR` if the client overrides it; `wsl.exe`
   does not inherit credentials from another distribution or user.

2. **Verify the installed credential authenticates (from the repository root):**

   Use the same `AI_MEMORY_CONFIG_DIR` (or default `~/.config/infra-agent-memory`)
   that the MCP launcher will use; this checks authentication, while step 1's
   probe verifies server-side account ownership:

   ```bash
   terraform/proxmox/services/infra-agent-memory/bin/memory --agent codex \
     --workspace mailerblend --project platform-infra status
   ```

3. **Register the MCP server in the intended client:**

   If you installed the key into a non-default `AI_MEMORY_CONFIG_DIR` during
   step 1, set that absolute Linux path explicitly as `"AI_MEMORY_CONFIG_DIR"`
   in the `env` block of every MCP launcher below (VS Code Remote–WSL, Cursor,
   and Windows-native Codex do not inherit a separate delivery shell's variables).
   - **Windows-host VS Code native MCP (`.vscode/mcp.json`):** use the top-level
     `servers` schema with `type: stdio` in `services/infra-agent-memory/clients/vscode/codex-mcp.json`
     (native bridge) or `clients/vscode/codex-public-adapter-mcp.json` (semantic
     `memory.*` adapter). `WSLENV=AI_MEMORY_REPO_ROOT/pu:AI_MEMORY_CONFIG_DIR`
     translates the Windows `${workspaceFolder}` into a WSL path and forwards
     `AI_MEMORY_CONFIG_DIR`. If you overrode `AI_MEMORY_CONFIG_DIR` during key
     delivery, set its Linux WSL path explicitly in the Windows server's `env`
     (for example `"AI_MEMORY_CONFIG_DIR": "/home/jainer/.config/infra-agent-memory"`),
     because `WSLENV` does not read variables set only in a separate WSL shell.
   - **VS Code Remote–WSL:** the MCP subprocess already runs inside WSL, so
     `${workspaceFolder}` is a Linux path. Use `servers` → `type: stdio` →
     `command: "python3"`, `cwd: "${workspaceFolder}/terraform/proxmox/services/infra-agent-memory"`,
     `args: ["bin/memory", "--agent", "codex", "mcp-bridge"]`, and
     `env: { "AI_MEMORY_SERVER_URL": "https://192.168.1.76:49374", "AI_MEMORY_AGENT": "codex" }`.
   - **Cursor / `mcpServers`-schema clients:** merge
     `services/infra-agent-memory/clients/codex-mcp-config.json` or
     `codex-public-adapter-mcp-config.json`. Replace `<WINDOWS_CHECKOUT_PATH>`
     with the absolute Windows checkout path before starting the client; it is
     forwarded to WSL via `WSLENV=AI_MEMORY_REPO_ROOT/pu:AI_MEMORY_CONFIG_DIR`
     in the client `env`.
   - **Codex CLI and Codex IDE extension (`~/.codex/config.toml`):** both share
     the Codex MCP configuration (not VS Code's MCP host). Replace
     `<CHECKOUT_PATH>` with the absolute Linux path of the exact checkout or
     worktree you intend to certify (keep the quotes for paths with spaces).
     When Codex runs inside Linux/WSL, launch `bash` directly:

   Register both servers if you intend to certify both the native bridge and
   the public `memory.*` adapter (for a single path, register just that one):

   ```toml
   [mcp_servers.infra-agent-memory]
   command = "bash"
   args = ["-c", "cd \"$1/terraform/proxmox/services/infra-agent-memory\" && exec python3 bin/memory --agent codex mcp-bridge", "_", "<CHECKOUT_PATH>"]
   env_vars = ["AI_MEMORY_CONFIG_DIR"]
   env = { AI_MEMORY_SERVER_URL = "https://192.168.1.76:49374", AI_MEMORY_AGENT = "codex" }

   [mcp_servers.infra-agent-memory-public]
   command = "python3"
   cwd = "<CHECKOUT_PATH>/terraform/proxmox/services/infra-agent-memory"
   args = ["bin/memory-adapter"]
   env_vars = ["AI_MEMORY_CONFIG_DIR"]
   env = { AI_MEMORY_SERVER_URL = "https://192.168.1.76:49374", AI_MEMORY_AGENT = "codex" }
   ```

     For a Windows-native Codex extension session, launch through WSL instead
     (using a Windows checkout path in `env` and `WSLENV` `/pu` translation):

   ```toml
   [mcp_servers.infra-agent-memory]
   command = "wsl"
   args = ["--distribution", "Ubuntu", "--exec", "bash", "-c", "cd \"$AI_MEMORY_REPO_ROOT/terraform/proxmox/services/infra-agent-memory\" && exec python3 bin/memory --agent codex mcp-bridge"]
   env_vars = ["AI_MEMORY_CONFIG_DIR"]
   env = { AI_MEMORY_SERVER_URL = "https://192.168.1.76:49374", AI_MEMORY_AGENT = "codex", AI_MEMORY_REPO_ROOT = "C:\\path\\to\\mailerblend-platform-infra", WSLENV = "AI_MEMORY_REPO_ROOT/pu:AI_MEMORY_CONFIG_DIR" }

   [mcp_servers.infra-agent-memory-public]
   command = "wsl"
   args = ["--distribution", "Ubuntu", "--exec", "bash", "-c", "cd \"$AI_MEMORY_REPO_ROOT/terraform/proxmox/services/infra-agent-memory\" && exec python3 bin/memory-adapter --agent codex"]
   env_vars = ["AI_MEMORY_CONFIG_DIR"]
   env = { AI_MEMORY_SERVER_URL = "https://192.168.1.76:49374", AI_MEMORY_AGENT = "codex", AI_MEMORY_REPO_ROOT = "C:\\path\\to\\mailerblend-platform-infra", WSLENV = "AI_MEMORY_REPO_ROOT/pu:AI_MEMORY_CONFIG_DIR" }
   ```

4. **Live certification (gated on step 1):** The earlier provider-quota block
   was lifted by Product Owner direction on 2026-12-11. Once `agent-codex.key`
   is installed, start a fresh Codex session and first run live `tools/list` in
   that client for every registered server, confirming and recording the expected
   native (`memory_query`, `memory_read_page`, ...) or adapter (`memory.search`,
   ...) tool names. Then run the checks for the server(s) you registered
   (registering both is required for full dual-path acceptance):
   - **Native bridge (`infra-agent-memory`):** invoke read-only `memory_query`
     with explicit `workspace: "mailerblend"`, `project: "platform-infra"`, and
     query `"Codex access"`. Confirm it returns
     `handoffs/codex-access-and-coordination-2026-12-11.md`, then call read-only
     `memory_read_page` with that `path`, `workspace`, and `project`, and confirm
     its frontmatter has `last_modified_by.username == "agent-kimi"`. Reading
     Kimi's page proves project access, not caller identity. Read-only queries
     emit no caller-attributed page, so for reproducible server-side attribution
     (after the read-only checks pass), write one uniquely scoped page via
     `memory_write_page` to `scratch/codex-native-cert-<fresh-uuid>.md` and read
     it back with `memory_read_page`, confirming its frontmatter has
     `last_modified_by.username == "agent-codex"`; then overwrite that exact path
     with a tombstone body (`"Superseded certification probe"`). Alternatively,
     correlate the call timestamp with `agent-codex` in CT640's container auth log.
     Process arguments alone (`--agent codex`) only select a key filename and
     are not sufficient evidence of the authenticated account.
   - **Public adapter (`infra-agent-memory-public`):** invoke `memory.search`
     scoped to `workspace: "mailerblend"`, `project: "platform-infra"`, query
     `"Codex access"`, and a fresh unique `correlation_id` (for example a UUID).
     Because `emit_event` can spool locally on failure, do not treat search hits
     or older events as a write pass: confirm on CT640 that the `memory.retrieved`
     page under `_events/` carrying that exact `correlation_id` was persisted with
     server-recorded author `agent-codex`.
   - **Adapter-only setup:** certify the adapter check alone and record native
     L1 as untested; do not claim full native certification from one path.
   Record the session evidence in #361; protocol-level wrapper tests alone do
   not certify native client integration.

## Operating instructions

### When starting a task

Query memory for the subsystem, technology or past decision you are about to
work on. Read full pages when a snippet looks relevant.

```bash
memory --agent kimi search "CT640 TLS"
memory --agent kimi read --path decisions/ct640-tls.md
memory --agent mca search "MCP wrapper"
```

### When completing a task

Write durable knowledge that another agent (or a future session of the same
agent) can trust and reuse. Prefer `decisions/` for architectural choices,
`lessons/` for gotchas and `findings/` for verified facts.

```bash
memory --agent kimi write \
  --path decisions/ct640-tls.md \
  --title "Use pinned CA for CT640 memory client" \
  --kind decision \
  --tag tls \
  --tag ct640 \
  --body "# Decision\n\nTrust the self-signed CA certificate shipped in ~/.config/infra-agent-memory/ca.crt."
```

For short, low-value notes that do not need to survive, skip memory. Do not use
memory as a chat log or task tracker.

### Daily operations reference

| Operation | Command |
|---|---|
| Search | `memory --agent kimi search "TLS trust"` |
| Read by path | `memory --agent mca read --path decisions/kimi-tls-trust.md` |
| Read by query | `memory --agent mca read "TLS pinned CA"` |
| Write decision | `memory --agent kimi write --path decisions/....md --title "..." --kind decision --body "..."` |
| Write lesson | `memory --agent mca write --path lessons/....md --title "..." --kind gotcha --body-file /tmp/lesson.md` |
| Recent pages | `memory --agent kimi recent --limit 5` |
| Begin handoff | `memory --agent kimi handoff-begin --summary "..." --next-steps "..."` |
| List/accept handoff | `memory --agent kimi handoff-list; memory --agent kimi handoff-accept --id <id>` |
| Raw JSON | `memory --agent kimi --json read --path decisions/....md` |

> Note: `--json` is a global option and must appear **before** the subcommand.

## Multi-project access and declarative grants

Every project on CT640 is `restricted`: each agent (`agent-codex`, `agent-kimi`,
`agent-mca`, or a future agent) needs an explicit `read` or `write` grant per
`<workspace>/<project>`. Having a valid `agent-codex.key` for
`mailerblend/platform-infra` does **not** grant access to other projects such as
`mailerblend/linkedin-sourcing`.

Grants are declared in `services/infra-agent-memory/project-grants.json` and
reconciled idempotently with `services/infra-agent-memory/apply-project-grants.sh`
(strict SSH to CT640; never uses root credentials on the client):

```bash
# Dry-run drift check (exit 1 if a declared grant is missing)
services/infra-agent-memory/apply-project-grants.sh --check

# Grant or verify a single project/agent after PO approval
services/infra-agent-memory/apply-project-grants.sh --apply \
  --project mailerblend/linkedin-sourcing --agent codex
```

The tool is monotonic and additive: declared levels are minimum effective levels
(it upgrades grants, verifies projects are `restricted`, and never downgrades
`write` to `read` or revokes unlisted grants). After granting, allow a
few seconds for the MCP server permission cache to refresh, then verify with
`memory --agent <agent> --workspace <ws> --project <proj> status` and a scoped
write/read probe. Full onboarding and revocation steps for Codex or any new AI
agent: [`services/infra-agent-memory/docs/project-onboarding.md`](../../services/infra-agent-memory/docs/project-onboarding.md).

## Project scope

The repository root contains `.ai-memory.toml` with
`workspace = "mailerblend"` and `project = "platform-infra"`. The wrapper reads
this file when `--workspace` and `--project` are not supplied. Override with:

```bash
memory --agent kimi --workspace agent-memory-test --project cross-agent search "test"
```

## Verified synthetic acceptance tests

The following protocol-level cross-key scenarios were executed against the
dedicated synthetic project `agent-memory-test/cross-agent`:

| Step | Result |
|---|---|
| Kimi key writes a decision | ✅ `decisions/kimi-tls-trust.md` |
| Kimi key retrieves that decision via search | ✅ |
| MCA key retrieves the Kimi-authored decision | ✅ |
| MCA key writes a separate finding | ✅ `findings/mca-mcp-wrapper.md` |
| Kimi key retrieves the MCA-authored finding | ✅ |
| Author identity preserved | ✅ `frontmatter.last_modified_by.username` shows `agent-kimi` / `agent-mca` |
| Negative project isolation | ✅ MCA key rejected from `agent-memory-test/isolated` (only Kimi is granted) |
| Handoff supported | ✅ `memory_handoff_begin` works; same-operator accept works |
| Cross-operator handoff accept | ⚠️ requires root token (`any_owner` is root-only) |
| Persistence across independent calls | ✅ pages survive independent tool calls |

Full evidence: `services/infra-agent-memory/tests/acceptance-wsl-client.md`.

## Runtime backport note

`compose.yml` and `restore.sh` now run the ai-memory container as `user: 0:0`
/ `--user 0:0`. This matches the host-side fix required on CT640 because the
container must read secrets and bind to the data volume under the current
LXC/AppArmor `unconfined` setup. This increases privilege inside the container;
compensating controls are the unprivileged LXC, the AppArmor exception scoped to
CT640, restricted project grants and the absence of LLM/embedding providers.
Least-privilege remediation is tracked in #330.

## Limitations

- This wrapper uses the **MCP HTTP API**, not a native MCP client. Native MCP
  client integration is tracked in #332.
- `memory_handoff_accept` for another operator's handoff is root-only in
  multi-user mode. Cross-agent batons can therefore be implemented as durable
  pages or as same-operator handoffs.
- Codex provider quota was restored on 2026-12-11; live certification is
  pending operator delivery of `agent-codex.key` and tracked in #361.
- The TLS certificate is self-signed; clients must trust the pinned CA file.
- Project authorization enforcement and least-privilege runtime are tracked in
  #329 and #330.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `server URL is not the approved HTTPS origin` | URL is HTTP or points elsewhere | Use the approved endpoint only |
| `redirect rejected` / `HTTP 3xx` | Server returned a redirect | Endpoint or network path has changed; verify with the operator |
| `credential file permissions too permissive` | Key/CA readable by group/other | `chmod 600` the credential files |
| `token does not look like a native ai-memory API key` | Token missing `aim_` prefix | Reinstall the key from the approved channel |
| `JSON-RPC error: not authorized` | Agent lacks project grant (or cache not yet refreshed) | Check `project-grants.json` and run `apply-project-grants.sh --apply` after PO approval; retry after a few seconds; do not bypass |
| `admin operation is root-only` | Using CLI `/admin/*` endpoints | Use this MCP wrapper instead of `ai-memory search`/`read-page` |
