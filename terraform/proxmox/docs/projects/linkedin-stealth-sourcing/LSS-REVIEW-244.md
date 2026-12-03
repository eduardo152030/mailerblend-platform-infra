# PR #244 review evidence and independent handoff

## review-02 — current candidate handoff

- Base: `d9d5cf739b007c989cd090fc159ad36002756830`; inicio post-sync `eeac563b79b18b98506d0943e4db8e696818ea67`.
- La sesión Cline actual sincronizó/ejecutó pruebas; no es revisión independiente. El HEAD final exacto y diff se verifican en cuerpo PR/API por una sesión separada.
- #244: 58 passed, 2 pre-existing #246 fixture failures, 0 skipped. Las 16 PHASE3 y 12 pruebas Wave 1 PostgreSQL se ejecutaron.
- Temporal #244 + #253: **60 passed, 0 failed, 0 skipped**. No se publicó ni fusionó el árbol temporal.
- Sin cambio de aplicación en esta ronda documental/post-sync; sin CT637/producción.
- Siguiente revisor: contrastar diff completo, migración 28/rollback, 13 focused, suite completa y CI del HEAD final. #253 debe integrarse/revisarse por su propio PR; no copiar el fix a #244.

La evidencia review-01 siguiente es histórica y sus skips/rojos ya no describen el resultado local actual; sí conserva los hallazgos de diseño que deben contrastarse.

# Histórico — review-01

**Original HEAD:** `e80946db3bbf94cb868a17a1354485076772b6a5`.
**Base:** `06e45713a02c3f1d6829035c815de213809bf7dc`.

## Findings and remediations

| Severity | Finding | Remediation/evidence |
|---|---|---|
| Critical | Rollback dropped post-migration ledger/lifecycle activity | Rollback now refuses after any event or non-default/versioned lifecycle; new-activity test proves preservation. Forward recovery required thereafter |
| High | Legacy selector could reclassify ambiguous rows with extra evidence | Exact metadata key shape/source required; ambiguous provider-ID, legitimate timestamped, unrelated and already-corrected controls remain intact |
| High | MESSAGE/INVITE and qualification/meeting/conversion could form invalid cross-state combinations | Relationship/action-type and QUALIFIED→BOOKED→CONVERTED invariants enforced |
| Medium | approve/reject race and lifecycle replay lacked explicit coverage | Race test yields one decision; replay returns current state without another event |
| Medium | SYSTEM_MIGRATION could request VERIFIED via helper | Only AUTHORIZED_PROVIDER may use VERIFIED; user reports remain UNVERIFIED |
| High | Full suite was not green and integration skips were not classified | Two identical baseline failures isolated in #246; all 16 skips are unexecuted PHASE3 PostgreSQL integration, not passes |

## Test evidence

- Focused Wave 1: **13 passed**, exit 0, Python 3.12/PostgreSQL 16 socket-only.
- Full suite: **42 passed, 16 skipped, 2 failed**, exit 1.
- Baseline and candidate failing cases are the same two
  `test_shared_snapshot_rejects_granular_or_fixture_permissions[google|microsoft]`.
  Both exit 1; shared cause is consent-v1 fixture vs consent-v2 authority predicate.
- All 16 skips: `Set PHASE3_PG_SOCKET to an isolated cluster`; no integration result claimed.
- OpenAPI=92 paths, Ruff E9/F and compile/import PASS.
- Migration interruption/unexpected schema, forward/repeat/rollback/reapply and
  post-write rollback guard PASS.

## Compatibility and later issues

Approval decisions now require exact draft digest; INVITE/MESSAGE state prerequisites
and direct status/SENT/outcome bypass restrictions require later #206/#207/#208/#218/
  #220/#227/#228/#229 consumer updates. Current dedicated UI is read-only and historical
n8n workflows inactive; no consumer acceptance is claimed. Unrelated Sistenovo full-suite
behavior shows no introduced failure, but the pre-existing red suite remains a gate.

## Verdict

**BLOCKED — DEPENDENCY OR QUALITY GATE.** Focused implementation is locally sound after
remediation, but full suite is not green (#246), 16 integration tests are unexecuted,
and independent human review/QA remain. Do not merge until these gates are resolved or
a formally permitted repository exception is recorded.

## Rule 06 governance addendum

- Risk: HIGH (migration, authorization, audit history).
- Route: AI technical review/remediation in the same session; **not** model A/B independent review.
- Final base synchronized to `8f4844dc2b5048d9e8bbf3dd8d73721a175b1ce5`; a new report on exact final SHA is mandatory.
- Rollback owner/trigger: CRM operator stops on any post-migration activity; full rollback is forbidden after writes and forward recovery with verified backup is required.
- Open integration blocks: #246/red suite, 16 unexecuted integration cases, separate independent review and explicit owner acceptance of residual migration risks.
