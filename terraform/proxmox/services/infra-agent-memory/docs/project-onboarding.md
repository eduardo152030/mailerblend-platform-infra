# Project onboarding & authorization procedure

## 1. Repeatable onboarding procedure (no automatic provisioning)

1. **Identify canonical scope** `<workspace>/<project>` from `docs/project-catalog.md`.
2. **Verify repository context**: confirm local path + GitHub remote (`git remote -v`).
3. **Request PO approval** for workspace/project creation and per-agent grants.
4. **Provision via CT640 admin (operator only)** using native `ai-memory` project creation + `ai-memory user grant --user agent-<agent> --workspace <ws> --project <proj> --level read|write`. Never use root credentials from ordinary agent sessions.
5. **Add directory-level `.ai-memory.toml`** in the service directory:
   ```toml
   workspace = "mailerblend"
   project = "crm"
   ```
   Verify with `python3 bin/memory-resolve --workspace <ws> --project <proj>` (or from the service cwd) so resolution is atomic and deterministic.
6. **Verify isolation with a negative test**: another project's agent token must receive an authorization error.
7. **Run synthetic dry-run** before any real knowledge bootstrap.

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
