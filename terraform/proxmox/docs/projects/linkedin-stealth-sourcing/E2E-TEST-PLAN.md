# Synthetic E2E test strategy

**Status:** PLAN ONLY. No scenario here was executed by the audit. Providers must
be mocked and production endpoints/credentials unreachable. Tracking: #213, #223, #232, #235.

## Safety architecture

Use an isolated namespace with synthetic PostgreSQL, n8n, CRM API/UI and workers.
Replace LinkedIn, Places, PageSpeed, Cal.com and Telegram with strict doubles.
Deny egress by default; fail on any non-mock destination. Use generated
credentials and IDs such as `synthetic-guardian-001`, reserved example domains,
and no real profiles, customers or screenshots.

Provider spies record methods, paths, idempotency/approval headers and call
counts, never secret values. Database journals contain only synthetic IDs/state.
Publish commit, environment, workflow/API versions, seed hash and artifact hash.

## Test layers

1. **Unit:** parser fixtures, scoring/classification, URL canonicalization,
   transitions, rendering and retry classification.
2. **Contract:** schemas, auth, provider errors and side-effect-free reads.
3. **Integration:** transactions, queue leases, approval/action ledger, n8n and conversion.
4. **Browser:** roles, stale drafts, accessibility and failures; block direct CT620 calls.
5. **E2E/recovery:** all packs through meeting/opportunity and every side-effect crash boundary.

## Required scenarios

| ID | Synthetic scenario | Expected evidence |
|---|---|---|
| PARSE-01 | Multilingual/malformed/missing search cards | Stable null-safe parsing, zero network |
| PACK-01 | Multiple queries/shuffled results per pack | Actual pack/query/segment retained throughout |
| PACK-02 | Missing/conflicting ICP/review counts | UNCLASSIFIED/review, never default GUARDIAN |
| SCORE-01 | Different/stale/missing signals | Explainable bounded versioned score and differentiation |
| IMPORT-01 | New batch and canonical URL duplicates | Atomic counts/results, no activity |
| IMPORT-02 | Same key and concurrent submissions | Same IDs, one persisted effect |
| IMPORT-03 | Crash after lead write | Rollback/recovery, no orphan/false attempt |
| AUTH-01 | Anonymous/viewer/editor/service/revoked identities | Only intended operations; bad token fails |
| READ-01 | KB preview/navigation | Zero database mutations/reservations |
| APPR-01 | Pending/rejected/approved exact content | JWT actor/one decision; no SENT before verified dispatch |
| APPR-02 | Edit/stale/double/replay | Invalidation/conflict; no duplicate dispatch |
| ACTION-01 | Approved dispatch and verified result | One key/provider call/verified ledger result |
| ACTION-02 | Direct worker call without approval | Rejected before browser/provider invocation |
| ACTION-03 | Timeout after provider effect | UNKNOWN/RECONCILE; no blind retry/success |
| LIMIT-01 | Concurrent packs at caps | Atomic cap never exceeded; no provider call on rejection |
| COOL-01 | Active/expired cooldown/failed reservation | Correct gate/state/audit reason |
| N8N-01 | 400/401/429/500/malformed responses | Correct retry/backoff/error/DLQ |
| N8N-02 | Crash around import/invite/result writes | Idempotent resume; no duplicate lead/action/stats |
| ENRICH-01 | Empty/partial/quota/timeout | Bounded partial result, no fabricated signals/cost loop |
| QUEUE-01 | Restart/duplicate delivery/stale lease | Durable state and safe reconciliation |
| UI-01 | Import/edit/archive/conflicts | Roles, history preservation and useful errors |
| UI-02 | Approval/conversation/outcome workspace | Correct provenance; no unverified SENT/COMPLETED |
| CAL-01 | Valid/invalid/replayed booking webhooks | One actual mapping; invalid/replay has no mutation |
| CAL-02 | Reschedule/cancel/outage | Idempotent update/recoverable unknown state |
| CRM-01 | Existing/new contact; concurrent conversion | One contact/opportunity/outcome; failure not CONVERTED |
| PRIV-01 | Opt-out/deletion/export/restore | Suppression survives retry/restart/restore |
| OBS-01 | Provider/queue/database failures | Redacted telemetry and firing/resolved alerts |
| REL-01 | Immutable canary/halt/rollback | Flags off by default; reversible artifacts/data |

## Acceptance rules

Pass requires current-run exit 0, complete final summary and a unique current-run
artifact. Historical logs, HTTP 200, healthchecks or residual-process absence are
insufficient. Negative tests assert both the response and absence of database and
provider effects. Production UAT is separate, explicitly authorized and never
requires bulk outreach. Any unexpected external call halts release.

## Execution order

Parser/scoring/import/auth/approval/action tests; worker/n8n failures; UI and
Cal.com/CRM conversion; privacy/observability; isolated restore and rollback.
Do not run legacy `LinkedIn_Stealth_Sourcing_test_all_state_v*.sh`: inspection
shows POST, PATCH and DELETE against configured targets.
