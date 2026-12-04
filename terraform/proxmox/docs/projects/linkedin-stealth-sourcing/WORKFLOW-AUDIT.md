# n8n workflow audit

> **Target boundary approved 2026-12-03:** no n8n execution may perform LinkedIn
> browser interaction, invitations or messages. Historical nodes below remain AS-IS
> defects. Replace—not merely gate—the canonical workflow per [ADR-003](adr/LSS-ADR-003-HUMAN-OUTREACH.md)
> and #218/#220; retain only authorized research, enrichment, qualification,
> persistence, drafts, manual-report processing and human follow-up reminders.

**Live evidence:** CT619 PostgreSQL `BEGIN TRANSACTION READ ONLY`, 2026-12-03.
**Result:** 11 workflows, 0 active, 7 archived, 0 execution rows. No workflow was run.

## Inventory

| ID | Name | Active | Archived | Nodes | Trigger count | Main contract observations |
|---|---|---:|---:|---:|---:|---|
| `6LfQZcdmgGZlvMV9` | 1. LinkedIn Search & Import | no | yes | 12 | 0 | `/job/search`, fixed GUARDIAN KB |
| `VUgMxma2MzEgHE6g` | 1. LinkedIn Search & Import | no | yes | 13 | 1 | `/job/search`, pack expression |
| `6lleHw1NpjRyvSbY` | 1. LinkedIn Search & Import (FIXED) | no | yes | 10 | 0 | incomplete/legacy import and KB flow |
| `GdGq0Me9pqFPEqWk` | 1. LinkedIn Search & Invite (OPTIMIZED) | no | yes | 32 | 0 | `/job/search` and `/job/invite`, fixed GUARDIAN template |
| `1lbacmAUQ2Hne7Fc` | 1. LinkedIn Search & Invite - 3 PACKS | no | no | 42 | 0 | historical canonical; `/search/people`; no approval gate |
| `b25FRkdahggQtnuW` | 1. LinkedIn Search & Invite - 3 PACKS | no | no | 38 | 0 | duplicate; includes `Current Query` |
| `wezH45QWFXjqC3ep` | 1. LinkedIn Search & Invite - 3 PACKS | no | no | 38 | 0 | duplicate |
| `4C4d7KFmUd5md3J5` | 2. Lead Enrichment | no | yes | 10 | 0 | Places enrichment and lead PATCH |
| `I5ZFvl8PWNBxQorw` | EVA - Telegram Human Reminders | no | no | 7 | 1 | Telegram credential; not LSS canonical |
| `qAnooe37jJj73Bu0` | LinkedIn Sourcing - Health Check | no | yes | 9 | 0 | CRM limits/cooldown reads |
| `Nvt9mlRzuz33Ldu6` | LinkedIn Sourcing - Health Check SIMPLE | no | yes | 6 | 0 | CRM limits read |

Credential **names only:** `Header Auth account 2` on CRM requests and `Telegram
account` on EVA. Values and credential IDs were not exported. No canonical Git
workflow definition exists, so live/Git parity is **VERIFIED missing** (#217).

## Three “3 PACKS” candidates

| Candidate | Structural finding | Readiness |
|---|---|---|
| 42-node `1lbacm…` | Uses supported `/search/people`; carries multi-pack KB logic and extra nodes; `Log Activity` references `$('Current Query')`, which is absent | Broken/unverified; historical canonical only |
| 38-node `b25FRk…` | Similar flow and has `Current Query`; no durable execution evidence | Unverified duplicate |
| 38-node `wezH45…` | Similar node set; no evidence establishing independent improvements | Unverified duplicate |

All three have **zero node retry policies and zero alternate error handlers**.
The repository Notes claim of budget control is not supported by the connection
graph: `Check Rate Limits -> Set All Packs`; there is no IF/gate. The flow does not
enforce the returned capacity.

## Canonical control-flow defects (VERIFIED)

1. `Schedule -> Check Rate Limits -> Set All Packs` proceeds without a budget
   decision. Random delays are not reservations or atomic limits (#221).
2. `Render Message -> Delay Invites -> Send Invite` calls `/job/invite` with no
   approval node, human receipt or revocation check (#220).
3. `Import Leads` calls `/leads/import`, not `/leads/import/service`; equivalence
   of `Header Auth account 2` with current GoTrue/service-token contracts is
   **UNVERIFIED** (#224).
4. Pack is assigned from `Loop Queries` while attached search context and other
   nodes use different item references. `Current Query` is absent in the 42-node
   candidate, making activity logging structurally broken. Actual pack retention
   is not execution-verified (#219).
5. After invite, the flow updates lead state, increments template `sent` stats
   and logs activity. There is no action idempotency key, independent provider
   proof or crash reconciliation; retry can duplicate external effects.
6. Workflow settings save neither success nor error execution data. Together with
   zero recorded executions, there is no operational debugging baseline (#222).

## Knowledge-base and pack contracts

The canonical flow calls `/knowledge-base/context/{current_pack}` and extracts
`ICP_DEFINITION[0].content.linkedin_search_queries`; it does **not** use
`/knowledge-base/queries/{pack}`. The latter is a live authenticated GET whose
defaults reserve and persist generated queries, an unsafe mutation contract
(#202). Search query shape and pack-specific behavior are implemented in source,
but no live query was requested because the default GET writes.

## Side effects and production classification

- Search: external LinkedIn read/browser action — not invoked.
- Import/PATCH/activity/template stats: CRM writes — not invoked.
- Invite: external commercial action — not invoked.
- Enrichment: Google API cost — not invoked.
- Schedule triggers: inactive; zero executions observed.

Every workflow is **not production-ready**. Selection/consolidation (#218), Git
versioning, context, service auth, approval, budget, recovery and hermetic tests
must pass before separate activation authorization. Historical “11 inactive,
zero executions” remains true live, but no execution means no working E2E claim.
