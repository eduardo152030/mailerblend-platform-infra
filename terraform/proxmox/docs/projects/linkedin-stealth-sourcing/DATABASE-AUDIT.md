# Database and CRM data-integrity audit

> **PO reconciliation:** all schemas, counts and defects below remain AS-IS. The
> approved target separates draft, manual action, relationship, qualification,
> meeting and commercial-outcome dimensions with append-only provenance events;
> it does not blindly add all conceptual states to the legacy lead enum. Manual
> reports are USER_REPORTED/UNVERIFIED and approval never proves delivery.
> See [ADR-002](adr/LSS-ADR-002-PACKS-QUALIFICATION.md) and [ADR-003](adr/LSS-ADR-003-HUMAN-OUTREACH.md).

**Evidence:** current Git/running-image source and read-only CT618 PostgreSQL metadata/aggregates, 2026-12-03.
**No records were created, updated or deleted.**

## Live objects (VERIFIED)

Fourteen tables exist: `linkedin_leads`, `linkedin_attempts`,
`linkedin_approvals`, `linkedin_conversations`, `linkedin_outcomes`,
`linkedin_activity_log`, `linkedin_cooldowns`, `linkedin_invite_templates`,
`linkedin_knowledge_base`, `linkedin_queries_kb`, `linkedin_query_history`,
`linkedin_query_generator_config`, `linkedin_rate_limits`, `linkedin_segments`.
Functions cover query generation/reservation/reset, template selection/stats,
invite counts/caps and cooldown status.

| Table | Integrity verified | Important gap |
|---|---|---|
| leads | UUID PK; unique exact `linkedin_url`; score 0–100; pack/status/research checks; FK to contacts/templates | URL is not canonicalized; null pack allowed; no state-transition or optimistic-lock constraint |
| attempts | UUID PK; lead FK cascade; type/result checks | Import writes completed invite; no action key/provider proof |
| approvals | UUID PK; lead FK cascade; approved/date indexes | No unique pending action/version; actor text is client-controlled |
| conversations | UUID PK; lead FK cascade; direction check | `SENT` can be inserted without delivery evidence |
| outcomes | UUID PK; lead FK cascade; nullable opportunity FK `ON DELETE SET NULL`; outcome check | Outcome write does not create/link an opportunity or verify calendar event |

Approvals, attempts, conversations and outcomes cascade on lead deletion. The UI
should default to archival, not erase commercial history (#205).

## Aggregate state (VERIFIED; no personal rows exported)

| Metric | Count |
|---|---:|
| Leads / attempts | 67 / 67 |
| `INVITE / COMPLETED` attempts | 67 |
| Leads with `invite_sent_at` | 0 |
| Approvals / conversations / outcomes | 0 / 0 / 0 |
| GUARDIAN score 50 | 24 |
| MOTOR score 60 | 25 |
| FORTALEZA score 70 | 16 |
| Null pack score 0 | 2 |
| Lead status | all 67 `NEW` |

This proves misleading activity history, not actual invitations. The old rows
have no `imported_by` metadata; filtering only `imported_by=api` misses them.
Issue #195 requires an evidence-preserving corrective migration/report.

## Source defects

### Scoring and pack assignment

`api/app/routers/v1/linkedin_leads.py:46-86` contains explicit TODO placeholders:
GUARDIAN=50, MOTOR=60 and FORTALEZA=70. Breakdown values are constants, not
computed from `lead_data`. `_auto_classify_pack` uses only
`places_user_ratings_total` (`<50`, `50..200`, `>200`); missing values become 0
and therefore GUARDIAN. Running-image source matches this file. Live score
aggregates confirm the effect. `LeadPatch` also accepts authoritative
`lead_score` and `score_breakdown` from clients. See #197/#198.

### Import and deduplication

`linkedin_leads.py:104-259` performs per-item duplicate SELECT then lead INSERT
then attempt INSERT. There is no encompassing transaction or request idempotency
key. Exact URL uniqueness helps at the database but does not normalize trailing
slashes/case/query variants or return stable replay semantics. If the attempt
insert fails after lead insertion, retry sees a duplicate and cannot atomically
repair the batch. See #199.

The same running code creates `INVITE/COMPLETED` at lines 215-232. This is not a
worker result and must never be interpreted as outreach.

### Lifecycle and approvals

Allowed statuses include NEW, SCORING, INVITE_QUEUED, INVITE_SENT, PENDING,
ACCEPTED, NO_ACCEPT, RECYCLE_RETRY, ENGAGE_LATER, ARCHIVED and CONVERTED. CHECK
constraints validate vocabulary only; PATCH can jump between them. No transition
actor/version policy exists (#200).

`linkedin_approvals.py:175-268` updates approval, lead and conversation in
separate statements. It trusts `approved_by` payload/default `api` and inserts a
`SENT` conversation merely because a human approved text. It neither calls a
sender nor binds invite vs message approval. See #196/#201. Approval creation
requires an ACCEPTED lead, so it cannot represent pre-connection invite approval.

### Queries with GET side effects

`linkedin_knowledge_base.py:548-594` exposes GET `/queries/{pack}` with
`reserve=True` and `persist_generated=True`; lines 580-584 insert generated rows
and reserve history. Therefore a nominal read can mutate state and retries can
change query allocation. The audit did not call it (#202).

## Conversion and CRM relationships

`contacto_id` and `oportunidad_id` are valid relational hooks. However
`OutcomeWrite` and its INSERT record calendar strings/outcome only; they do not
create a Cal.com event, contact or opportunity. `CONVERTED` can therefore be a
manual label without commercial conversion. Issues #227–#229 define the missing
transactional/saga and verification contracts.

## Required tests and acceptance

Use synthetic copies for migration rehearsal. Prove atomic import under failure,
canonical duplicate/replay behavior, complete state-transition matrix, JWT-bound
atomic approvals, no SENT/COMPLETED record without provider evidence, read-only
GET and concurrent budget/action uniqueness. Acceptance must include aggregate
reconciliation of all 67 legacy attempts and two unclassified leads, with no
claim that either historical invitations or acceptance occurred.
