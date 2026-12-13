# Project onboarding & authorization procedure

## 1. Repeatable onboarding procedure (declarative & idempotent)

> **2026-12-13 update:** project grants are now managed declaratively in
> `services/infra-agent-memory/project-grants.json` and reconciled with
> `services/infra-agent-memory/apply-project-grants.sh` (`bin/memory-grants`).
> This applies equally to Codex, Kimi, MCA and any future agent. Agents never
> use root credentials or mutate PVE credentials (Rules 18 & 19).

### A. Grant an existing agent (e.g. Codex) access to a project

1. **Identify canonical scope** `<workspace>/<project>` from `docs/project-catalog.md`
   (for LinkedIn Stealth Sourcing: `mailerblend/linkedin-sourcing`).
2. **Obtain PO approval** for the specific `<agent>` → `<workspace>/<project>` grant
   and level (`read` or `write`).
3. **Edit `services/infra-agent-memory/project-grants.json`** in a dedicated worktree
   (Rule 03): add `"<agent>": "write"` (or `"read"`) under the target project's
   `grants` object.
4. **Check drift, apply, and verify idempotency** from `terraform/proxmox/`:

   ```bash
   services/infra-agent-memory/apply-project-grants.sh --check \
     --project mailerblend/linkedin-sourcing --agent codex   # exit 1 if missing
   services/infra-agent-memory/apply-project-grants.sh --apply \
     --project mailerblend/linkedin-sourcing --agent codex
   services/infra-agent-memory/apply-project-grants.sh --check   # OK: converged
   ```

   The runner connects to `infra-agent-memory` with strict SSH
   (`UserKnownHostsFile=$HOME/.ssh/known_hosts`, `StrictHostKeyChecking=yes`,
   `BatchMode=yes`), reads the root token only inside CT640, verifies every
   project is `restricted` (via a read-only SQLite query on CT640), and treats
   manifest levels as **minimum effective levels**: it upgrades missing/`read`
   grants up to `write`, never downgrades an existing `write` grant to `read`,
   and never revokes unlisted grants. If a listed project was accidentally left
   `open`, `--apply` restricts it (which removes effective access for users
   without an explicit grant); if an interruption leaves a newly created project
   open, the next `--check`/`--apply` detects it and applies `restrict_project`.
   Note: MCP permission changes can take a
   few seconds to propagate to the running server cache.
5. **Verify with the agent's own key** (read + write + attribution + negative test):

   ```bash
   W=services/infra-agent-memory/bin/memory
   $W --agent codex --workspace mailerblend --project linkedin-sourcing status
   $W --agent codex --workspace mailerblend --project linkedin-sourcing write \
     --path scratch/codex-cert-$(date +%Y%m%d).md --title "Access certification" \
     --kind fact --body "Verified read/write by agent-codex."
   $W --agent codex --workspace mailerblend --project linkedin-sourcing read \
     --path scratch/codex-cert-$(date +%Y%m%d).md   # expect author: agent-codex
   ```

6. **Verify negative isolation**: the same key must still be rejected on an
   ungranted restricted project (`JSON-RPC error: not authorized`, exit non-zero).

### B. Onboard a brand-new AI agent (any provider)

1. **Request PO approval** for agent name `<newagent>` (lowercase, e.g. `opencode`)
   and the exact projects/levels it needs. Also register its display identity in
   EVA/agent-notifications if Telegram notifications are requested (Rule 17).
2. **Create the user and dedicated API key on CT640 (operator-only)**, or let the
   script create the user once its grants are declared:

   ```sh
   # On CT640 (root operator only; secrets dir 0700, token 0400)
   cd /opt/infra-agent-memory && . ./preflight.sh && check_secrets
   docker compose exec -T ai-memory ai-memory user add-human \
     --username agent-<newagent> --email agent-<newagent>@infra.local --name "<newagent> agent"
   install -m 600 /dev/null secrets/agent-<newagent>.key
   docker compose exec -T ai-memory ai-memory api-key add \
     --username agent-<newagent> --label <newagent> | head -n 1 | tr -d '[:space:]' \
     > secrets/agent-<newagent>.key
   chmod 600 secrets/agent-<newagent>.key
   ```

3. **Declare grants** in `project-grants.json` and run `apply-project-grants.sh --apply`.
4. **Deliver the key out-of-band** to `~/.config/infra-agent-memory/agent-<newagent>.key`
   (`0600`, regular non-symlink file) together with the pinned `ca.crt` (`0644` or
   `0600`). Never commit or paste the key into chat, issues, or logs.
5. **Add client MCP config** (copy `clients/codex-mcp-config.json` or
   `codex-public-adapter-mcp-config.json` and change `--agent` / `AI_MEMORY_AGENT`),
   and add `<newagent>` to `ALLOWED_AGENTS` in `bin/memory` and `bin/memory-adapter`
   if required.
6. **Add a directory-level `.ai-memory.toml`** in the service directory when the
   scope differs from the repository root default:
   ```toml
   workspace = "mailerblend"
   project = "linkedin-sourcing"
   ```
   Verify atomic resolution with `python3 bin/memory-resolve` from that directory.
7. **Run read/write/attribution + negative isolation checks** (steps A5–A6),
   unit tests (`tests/test_project_grants.py`), and update
   `project-catalog.md` / `onboarding-matrix.md` and the canonical Outline page.

### C. Revoke or reduce access (operator action)

`apply-project-grants.sh` is intentionally additive and never deletes unlisted
grants. To revoke access, obtain PO approval and run the native admin command on
CT640 (and remove the entry from `project-grants.json` so `--check` stays green):

```sh
docker compose exec -T ai-memory ai-memory user revoke \
  --user agent-<agent> --workspace <ws> --project <proj>
```

## 2. Exact provisioning & authorization plan for PO approval [NOT EXECUTED]

| # | Workspace / project | GitHub repo / path | Proposed grants | PO decision |
|---|---|---|---|---|
| P1 | `mailerblend/platform-infra` | `mailerblend-platform-infra` (repo root) | `agent-kimi: write`, `agent-mca: write` | D1a: approve grant (recommended so `.ai-memory.toml` works from root), OR D1b: point root `.ai-memory.toml` at `platform/agent-memory-platform` |
| P2 | `mailerblend/crm` | `services/infra-composable-crm` | `agent-kimi: write`, `agent-mca: write` | D2 |
| P3 | `mailerblend/eva-assistant` | `services/infra-eva-assistant-bot`, `services/infra-pulpo` | `agent-kimi: write`, `agent-mca: write` | D3 |
| P4 | `mailerblend/linkedin-sourcing` | `services/infra-excraper` + `eduardo152030/job-application-bot` | `agent-kimi: write`, `agent-mca: write` | D4 |
| P5 | `sistenovo/platform` | `services/infra-sistenovo-qa`, `services/infra-sistenovo-edge` | `agent-kimi: write`, `agent-mca: write` | D5 |
| P6 | `gestifix/platform` | `services/infra-gestoria` | `agent-kimi: write`, `agent-mca: write` | D6 |
| P7 | `platform/shared-engineering` | shared infra runbooks/auth/monitoring | `agent-kimi: write`, `agent-mca: write` | D7 |
| P8 | `tradeintuit/journal` | `eduardo152030/tradeintuit-monorepo` | deferred until dedicated checkout decision | D8 (defer) |

**Grant policy:** no project is provisioned by agents automatically; grants are
scoped per project; cross-project access remains denied by default.
