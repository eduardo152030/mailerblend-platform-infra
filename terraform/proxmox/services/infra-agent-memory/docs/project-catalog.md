# Canonical AI-Memory project catalog (2026-12-10)

Legend: **[CONFIRMED]** = verified in filesystem/Git/CT inventory today;
**[PROPOSED]** = suggested AI-Memory organization, **not provisioned or granted**.

## 1. Confirmed platform scope (already granted)

| Field | Value |
|---|---|
| Canonical identity | `platform/agent-memory-platform` **[CONFIRMED — granted]** |
| Repository / local path | `mailerblend-platform-infra` → `/home/jainer/work/mailerblend-platform-infra` (main checkout); worktrees under `/home/jainer/work/mailerblend-platform-infra-*` |
| GitHub | https://github.com/eduardo152030/mailerblend-platform-infra |
| Service / CT | CT640 `infra-agent-memory` (192.168.1.76:49374), ai-memory v3.7.4 |
| Authorized agents | `agent-kimi` (write), `agent-mca` (write); `agent-codex` (identity exists; quota restored 2026-12-11; key delivery and live certification pending in #361) |
| Outline | `https://infra-doc.mailerblend.com` (CT633; collection for infra/platform governed by Rule 16) |
| Sources | Git, `.clinerules`, `docs/inventory/*`, runbooks, ADRs, issues/PRs |
| Onboarding status | Active; client configs merged (#372), Rule 19 active |

## 2. Repository default scope (CONFIRMED config, NO grant today)

- Root `.ai-memory.toml` declares `workspace = "mailerblend"`, `project = "platform-infra"`.
- **[GAP]** Neither `agent-kimi` nor `agent-mca` has a grant on `mailerblend/platform-infra`. Working from the repo root with omitted scope currently fails authorization unless agents pass `platform/agent-memory-platform` explicitly.
- **[PROPOSED]** Either (a) grant `platform-infra` read/write to Kimi/MCA and use it for general repo engineering, or (b) keep `platform/agent-memory-platform` for AI-Memory only and onboard `mailerblend/platform-infra` separately. **PO decision D1 required.**

## 3. Business / product projects inside `mailerblend-platform-infra`

| Project (confirmed service) | CT / containers (from `docs/inventory/LXC-INVENTORY.md`) | Repo / path | [PROPOSED] AI-Memory scope | Authorized agents | Status |
|---|---|---|---|---|---|
| Mailerblend CRM | CT618 `infra-composable-crm` (budibase-app, crm-api, supabase-db); CT639 `infra-auth` | monorepo: `services/infra-composable-crm`; GitHub also has legacy `crm-core`, `Mailerblend-ui` | `mailerblend/crm` | Kimi, MCA (write granted) | **Onboarded** |
| EVA Assistant | CT622 `infra-eva-assistant-bot` (eva-api, eva-scheduler, eva-postgres); CT619 `infra-pulpo` (n8n + agent-notifications) | monorepo: `services/infra-eva-assistant-bot`, `services/infra-pulpo` | `mailerblend/eva-assistant` | Kimi, MCA (write granted) | **Onboarded** |
| LinkedIn Stealth Sourcing | CT620 `infra-excraper` (linkedin-worker, signals-worker, redis) | monorepo: `services/infra-excraper` **[CONFIRMED]** | `mailerblend/linkedin-sourcing` | Codex, Kimi, MCA (write granted; Codex verified 2026-12-13) | **Onboarded** |
| Job Application Bot (personal tool — **NOT** Stealth Sourcing) | none (local Playwright bot) | `/home/jainer/work/job-application-bot` → `eduardo152030/job-application-bot` (applies to job vacancies via LinkedIn; unrelated to B2B lead sourcing) | deferred / separate personal scope | None | Deferred (not combined with sourcing) |
| Sistenovo | CT637 `infra-sistenovo-qa`, CT638 `infra-sistenovo-edge`; AWS CDK lead ingest `nucleotecnologico-leads-backend` (Núcleo Tecnológico → CRM API; no local checkout) | monorepo: `services/infra-sistenovo-qa`, `services/infra-sistenovo-edge` **[CONFIRMED local]**; website frontend repo not yet identified in local checkouts | `sistenovo/platform` | Kimi, MCA (write granted) | **Onboarded** (monorepo) |
| Gestifix / Gestoría | CT623 `infra-gestoria` (Odoo 17 + Postgres, Spanish l10n addons) | monorepo: `services/infra-gestoria` **[CONFIRMED local]**; GitHub `eduardo152030/gestorias` (no local checkout found; remote mapping proposed only) | `gestifix/platform` | Kimi, MCA (write granted) | **Onboarded** (monorepo) |
| TradeIntuit Journal (discovered) | CT624 web, CT625 db, CT626 api | separate repo `/home/jainer/work/tradeintuit` → `eduardo152030/tradeintuit-monorepo` | `tradeintuit/journal` | None | **Onboarded** |
| Shared reusable engineering knowledge | CT633 Outline, CT610/611 monitoring, CT630 llm, shared auth/email | monorepo: `services/infra-knowledge`, `services/infra-pulpo` | `platform/shared-engineering` | Kimi, MCA (write granted) | **Onboarded** |

## 4. Multi-project single-repo mapping [PROPOSED]

Keep the repository root `.ai-memory.toml` minimal (repo default only) and add
**service-level `.ai-memory.toml`** files (e.g., `services/infra-composable-crm/.ai-memory.toml`)
so `bin/memory-resolve` picks the nearest directory's scope when working inside
a service. Do not mix unrelated business knowledge in one project.

> Inventory note: `docs/inventory/LXC-INVENTORY.md` status column is stale for
> some rows (e.g., marks CT633/CT640 "Declarado, no desplegado" while individual
> fiches confirm OPERATIONAL). Trust per-CT fiches and live health checks.
