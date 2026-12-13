# Project-by-project onboarding matrix (2026-12-10)

## Provisioned & granted scopes (verified via `ai-memory project grants`)

| Workspace / project | Repository / service path | Authorized agents (verified) | Negative tests | Onboarding status |
|---|---|---|---|---|
| `mailerblend/platform-infra` | Repo root `.ai-memory.toml` | `agent-kimi: write`, `agent-mca: write` (`agent-codex: write` pre-existing from initial setup; no new Codex credentials distributed) | — | **Active** |
| `platform/agent-memory-platform` | `services/infra-agent-memory` | `agent-kimi: write`, `agent-mca: write` | — | **Active** (cand-001/002 ingested) |
| `mailerblend/crm` | `services/infra-composable-crm/.ai-memory.toml` | `agent-kimi: write`, `agent-mca: write` | CRM marker invisible in Gestifix (0 hits) | **Active** — genuine Kimi lesson persisted (see daily-use) |
| `mailerblend/eva-assistant` | `services/infra-eva-assistant-bot/.ai-memory.toml` | `agent-kimi: write`, `agent-mca: write` | Restricted project marker | **Active** |
| `mailerblend/linkedin-sourcing` | `services/infra-excraper/.ai-memory.toml` | `agent-codex: write` (added & live-verified 2026-12-13), `agent-kimi: write`, `agent-mca: write` | Codex denied on `agent-memory-test/isolated`; Codex read/write OK | **Active** (personal `job-application-bot` kept separate/deferred) |
| `sistenovo/platform` | `services/infra-sistenovo-qa/.ai-memory.toml`, `services/infra-sistenovo-edge/.ai-memory.toml` | `agent-kimi: write`, `agent-mca: write` | Restricted project marker | **Active** (AWS CDK `nucleotecnologico-leads-backend` noted; no local checkout) |
| `gestifix/platform` | `services/infra-gestoria/.ai-memory.toml` | `agent-kimi: write`, `agent-mca: write` | CRM disclosure check OK | **Active** (GitHub `gestorias` has no local checkout) |
| `platform/shared-engineering` | CT633/610/611 shared docs | `agent-kimi: write`, `agent-mca: read` (D7 control) | **MCA write DENIED** (server-enforced) | **Active** (read for MCA) |
| `tradeintuit/journal` (D8 deferred) | `/home/jainer/work/tradeintuit` | None (restricted, root-only) | MCA read DENIED; **write probe auto-created empty project** (see note) | **Deferred** — probe finding reported |

## Shared services boundary

`services/infra-pulpo` (CT619 n8n + agent-notifications) supports multiple
business projects; it intentionally has **no** single `.ai-memory.toml` —
workflows there must pass the business scope explicitly (e.g. CRM vs EVA).

## Negative-test & auto-creation finding (reported honestly)

- Existing restricted projects properly reject unauthorized agents at the server
  level (verified with both agent tokens).
- Writing to a **non-existent** project (`tradeintuit/journal`) auto-created it
  with creator access (upstream `ai-memory` behavior). The probe page delete hit
  a libgit2 owner check, and upstream CLI has no `project delete` command. The
  project was immediately set to `restricted` with **zero grants** (root-only),
  containing no business data. This finding is logged for #329 / #361.
