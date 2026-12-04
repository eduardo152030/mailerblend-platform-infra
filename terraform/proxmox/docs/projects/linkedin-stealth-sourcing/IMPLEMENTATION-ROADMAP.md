# Implementation roadmap

> **Superseded implementation sequence:** the dependency-driven target roadmap is
> [IMPLEMENTATION-WAVES.md](IMPLEMENTATION-WAVES.md), based on ADR-001…005.
> Everything below is the historical audit roadmap; any automatic-dispatch language
> is no longer approved. GitHub issue bodies/dependencies and the new waves govern.

**Authoritative backlog:** root Epic #173 and [GITHUB-BACKLOG.md](GITHUB-BACKLOG.md).
This sequence minimizes data/external-action risk; it does not authorize implementation or deployment.

## Phase 0 — Decisions and containment

**Issues:** #190, #225, #230, #231; preserve all workflows as inactive.

- Approve product/identity, pack/ICP and permitted provider policy.
- Authenticate workers and restrict network reachability before consumer migration.
- **Exit:** owner decisions recorded; anonymous/unapproved worker/provider calls
  fail in isolated negative tests; no evasion-based dispatch remains eligible.

Parallel: #191 inventory reconciliation and #192 source/build provenance.

## Phase 1 — Stop misleading records and establish contracts

**Issues:** #195, #196, #200, #201, #202, #203; then #199 and #211.

- Separate ingestion, approval and verified external effects.
- Introduce JWT-bound approvals, lifecycle policy and idempotent action ledger.
- Make imports atomic/canonical and KB reads side-effect free.
- Publish worker contracts and version live workflows (#217).
- **Exit:** synthetic import/approval produces no false activity; concurrent
  action/replay tests pass; all current routes have compatible schemas.

These are P0/P1 foundations and block activation regardless of later UI polish.

## Phase 2 — Qualification and reliable workers

**Issues:** #197, #198, #212–#216, #226, #227, #233.

- Implement approved scoring/classification and commercial templates.
- Add durable jobs, bounded enrichment, hermetic fixtures and evidence/session controls.
- Implement qualification/privacy/suppression semantics.
- **Exit:** all pack golden cases pass; parser/provider failures are hermetic;
  crash-after-side-effect reconciles; suppression survives restart/restore.

Parallel infrastructure: #193 backups and #194 observability; #31 legacy cleanup
only after dependency/rollback verification.

## Phase 3 — Human operations

**Issues:** #204–#210 and reused acceptance issue #65.

- Deliver manual import, safe edit/archive, exact-content approval workspace,
  conversations, outcomes, configuration and truthful dashboards.
- **Exit:** viewer/editor/admin browser matrix passes; approval content changes
  invalidate receipts; UI never calls workers directly; #65 has independent
  consumer/auth/idempotency evidence for every write.

## Phase 4 — Canonical orchestration

**Issues:** #218–#224 (with #217 from Phase 1).

- Select one 3 PACKS workflow, preserve immutable pack/query context, migrate to
  service import and add approval/budget gates and safe recovery.
- Run the strict mocked n8n harness before any activation request.
- **Exit:** three-pack traces, negative no-approval/no-budget cases, service auth,
  partial crashes and replay all pass with exact provider call counts.

Phases 3 and 4 can proceed in parallel after Phase 1 contracts stabilize.

## Phase 5 — Commercial conversion

**Issues:** #228 and #229, building on #227; complete #208 if not already done.

- Integrate signed Cal.com callbacks and atomic/recoverable CRM conversion.
- **Exit:** booking replay/reschedule/cancel/outage and concurrent opportunity
  conversion pass; failure never marks CONVERTED; actual references are visible.

## Phase 6 — Security/E2E and release acceptance

**Issues:** #232, #234, #235 plus all unresolved P0/P1 children.

- Run the full synthetic matrix and negative zero-side-effect suite.
- Rehearse backup/restoration, canary, observation, halt and rollback.
- Product Owner performs QA/UAT and separately authorizes production activation.
- **Exit:** every row in PRODUCTION-ACCEPTANCE-MATRIX links valid current
  evidence; no P0/P1 blocker remains; immutable artifacts/migrations and
  rollback are approved. Merge/deployment/activation are distinct decisions.

## Critical path

`#190 → #225 → (#197/#198/#227)` and
`#196 → #201 → #203 → (#206/#212/#220/#221) → #223 → #232 → #234`.
In parallel: `#192 → #211 → #212`, `#217 → #218 → #219`, and
`#227 → (#228/#229) → #232`. Security #230/#231 and ledger corrections #195/#196
start immediately.

## Change control

One issue/PR per independent objective, linked to its Epic and audit evidence.
Migrations require synthetic rehearsal, backup, rollback and aggregate
reconciliation. No issue may be marked production DONE from local tests alone.
Any scope/identity/provider-policy change returns to the Product Owner before
implementation; no silent migration of records, templates, domains or packs.
