# Implementation waves — approved target

**Authoritative target:** ADR-001…005 and PRODUCT-REQUIREMENTS.md. GitHub issues
remain authoritative for status. This roadmap supersedes automatic-dispatch phases;
it authorizes no implementation or deployment.

## Wave 0 — Decisions, reconciliation and independent audit review

- **Issues/artifacts:** PO decisions affecting #190/#193/#225/#231/#234; root #173;
  PR #237; ADR-001…005; BACKLOG-RECONCILIATION; PR237-INDEPENDENT-REVIEW.
- **Dependencies:** original audit baseline; no implementation issue closes here.
- **PR boundary:** documentation/ADRs/backlog metadata only (this PR).
- **Acceptance/QA:** decisions match PO text; all issues/deps/labels verified;
  Markdown links/secrets and full Mermaid rendering checked; review findings recorded.
- **Risk/rollback:** misreading a decision as implementation; revert documentation
  commits without changing production or closing issues.
- **DoD:** five ADRs and target flow reviewed, issue dispositions visible, PR review
  complete and PO merge approval requested. Production remains BLOCKED.

## Wave 1 — Containment and data/action integrity

- **Exact issues:** #195, #196, #200, #201, #203, #230, #231.
- **Dependencies:** #201←#196; #203←#195/#196/#200/#201; #230/#231 independent.
  #238 physical retirement waits for Wave 4, but Wave 1 must contain current paths.
- **Critical path:** #196 → #201 → #203; parallel #195/#200 and #230/#231.
- **PR boundaries:** one backend defect/contract per PR; corrective data migration
  separate from application code; CT620 network/auth change separate and reversible.
- **Acceptance tests:** import/approval never creates sent history; legacy 67 rows
  reconcile without evidence destruction; separated state matrix; JWT/content-bound
  approval; USER_REPORTED remains UNVERIFIED; anonymous CT620 calls fail; static
  and mocked tests show zero LinkedIn dispatch/retry.
- **QA:** synthetic database copy/fixtures only, strict provider spies and role matrix.
- **Production risks:** misleading historical correction, partial writes, locking
  administrative access, accidental live browser calls.
- **Rollback:** backup + migration reverse/reconciliation, append-only remediation,
  restore previous network path only if safe; prohibited routes stay disabled on uncertainty.
- **DoD:** code/review/tests complete, migration rehearsal and security negatives pass;
  production evidence claimed only after separately authorized deployment.

## Wave 2 — Reproducibility, recovery, observability and early QA qualification

- **Exact issues:** #191, #192, #193, #194, #31, #240.
- **Dependencies:** #194←#192+#203; #31←#192; #240←#192; #191/#192/#193 independent.
  Qualifying #240 early replaces the former late-QA assumption.
- **Critical path:** #192 → (#194, #240); #193 runs in parallel and gates release.
- **PR boundaries:** inventory/docs, immutable build provenance, backup runner per
  service, monitoring rules, conditional QA overlay, and Budibase cleanup all separate.
- **Acceptance tests:** repeat builds/provenance; daily protected backups, measured
  capacity and 30-day retention; timed isolated restore demonstrates RPO24/RTO4;
  firing/resolved backup-age and service/manual-funnel alerts; CT637 capacity,
  project isolation, synthetic credentials and default-deny egress or alternative.
- **QA:** #240 uses existing CT637 only after gap assessment; no production data
  or changes to unrelated QA workloads.
- **Production risks:** secret loss (especially n8n key), capacity underestimation,
  backup overload, alert payload leakage and legacy dependency removal.
- **Rollback:** disable new schedules/alerts while retaining copies; restore configs;
  remove only LSS QA overlay; defer #31 if any rollback dependency remains.
- **DoD:** restore timing/capacity evidence, reproducible artifacts, useful alerts,
  independent QA qualification and no unexplained inventory drift.

## Wave 3 — Commercial configuration, research, qualification and backend

- **Exact issues:** #190, #197, #198, #199, #202, #211, #212, #213, #214, #215,
  #225, #226, #227, #239. Privacy #233 may start here and completes in Wave 6.
- **Dependencies:** #239←#190+#192; #197/#198←#225+#239; #226←#225+#239;
  #227←#200+#225; #199←#195; #211←#192; #212/#213/#214←#211; #215←#190.
- **Critical path:** #190+#192 → #239 → #197/#198/#226; parallel #211→#212/#213/#214.
- **Parallel work:** commercial inventory/config, import/query backend, authorized
  enrichment, evidence cleanup and pack requirement reconciliation.
- **PR boundaries:** additive commercial schema/config and dry-run migration separate;
  scoring, classification, import, query reads, worker contracts/jobs/tests and
  evidence retention each independently reviewable.
- **Acceptance tests:** Sistenovo/new and historical fixtures; three-pack golden/
  missing/stale/conflict evidence; deterministic versioned weights; no fixed 50/60/70
  or review-count default; import concurrency; read-only GET; internal restart/retry;
  provider quotas; no new browser session/evidence.
- **QA:** synthetic packs and authorized provider mocks, no production commercial
  claims. Missing current pack information is recorded, not invented.
- **Risks:** unapproved prices/SLAs/ICP thresholds, destructive reclassification,
  data loss from premature session deletion and provider cost.
- **Rollback:** versioned config fallback, dry-run/reversible migrations, score history,
  preserve required legacy evidence and disable enrichment quotas/jobs safely.
- **DoD:** evidence-linked qualification and configuration pass isolated tests;
  unresolved commercial details have PO decision requests; no production rewrite.

## Wave 4 — Human workspace and safe n8n orchestration

- **Exact issues:** #204, #205, #206, #207, #209, #210, #65, #217, #218, #219,
  #220, #221, #222, #223, #224, #238. #216 is proposed superseded by #238, not implemented.
- **Dependencies:** #218←#217+#201+#203+#231; #219←#218+#198+#225+#239;
  #220←#218+#201+#203+#231; #221←#218+#214+#227; #222←#218+#212;
  #223←#219+#220+#221+#213; #238←#230+#218+#215; UI follows backend contracts.
- **Critical path:** #217 → #218 → #219/#220 → #223; #238 follows target parity.
  UI #206 and n8n replacement can proceed in parallel after Wave 1.
- **PR boundaries:** workflow export, replacement workflow, UI review/copy/report
  slice, reminders/quotas, service import, worker retirement and orchestration tests
  separately. Never activate historical workflows.
- **Acceptance tests:** roles, exact-content approval, copy/profile link,
  USER_REPORTED action, internal reminders, source provenance and strict zero
  login/search/invite/check/browser-message calls with idempotent internal retry.
- **QA:** browser network denial plus n8n strict request journal; #65 validates writes.
- **Risks:** hidden legacy node reactivation, false report verification and premature
  worker removal.
- **Rollback:** workflows inactive, restore sanitized definitions for audit, disable
  UI writes and retain reversible artifacts; never enable autonomous outreach.
- **DoD:** complete human manual workflow and safe orchestration pass; #216 disposition
  remains PO-reviewed; no external automation is supported.

## Wave 5 — Commercial conversion

- **Exact issues:** #208, #228, #229, building on #207/#227 and #65.
- **Dependencies:** #228/#229←#227; #208←#228+#229.
- **Critical path:** #227 → (#228 ∥ #229) → #208.
- **PR boundaries:** signed Cal.com webhook/integration, contact/opportunity
  transaction-or-saga and outcome UI are separate PRs with contract tests.
- **Acceptance/QA:** valid/invalid/replayed signatures, booking/reschedule/cancel/
  outage, existing-contact and concurrent conversion; actual event/opportunity IDs,
  no false CONVERTED, truthful outcome history.
- **Production risks:** Cal.com personal data, duplicate meetings/opportunities and
  partial conversion.
- **Rollback:** disable new webhook/conversion flags, preserve verified events,
  reconcile via append-only reversal; never delete commercial history.
- **DoD:** isolated provider/CRM failure and replay matrices pass and UI exposes
  actual verified references.

## Wave 6 — Isolated E2E, security, recovery and production acceptance

- **Exact issues:** #232, #233, #234, #235; #240 was qualified in Wave 2.
- **Dependencies:** #232←#240+#223+#65+#228+#229;
  #235←#230+#224+#201+#203+#238; #233←#190+#215;
  #234←#232+#193+#194+#235.
- **Critical path:** #240 → #232 → #234; #238 → #235 → #234; #193 must also complete.
- **PR boundaries:** privacy/retention, E2E harness, negative security suite and
  release/rollback runbook are independent. Production deployment is a later PR/change.
- **Acceptance/QA:** full synthetic three-pack manual-only journeys, restore-safe
  suppression, zero automatic LinkedIn actions, RPO24/RTO4 timed restore, rollback,
  independent technical review and explicit PO acceptance.
- **Production risks:** environment cross-talk, hidden production credentials/data,
  unsupported provider verification and false acceptance from stale logs.
- **Rollback:** release flags remain off; no deployment without separate authorization;
  halt/rollback/restore runbooks are rehearsed and preserve evidence.
- **DoD:** every acceptance-matrix row has current-run evidence, required P0/P1 are
  resolved, P2 variances/supersession are PO-approved, and separate deployment +
  post-deploy verification remain explicit.

## Global critical path and first implementation selection

`#196 → #201 → #203 → #218 → #220 → #223 → #232 → #234`, with parallel
`#192 → #240`, `#190+#192 → #239 → #197/#198`, and `#238 → #235`.

**First recommended implementation wave:** Wave 1, starting #195, #196, #200,
  #230 and #231 in parallel; then #201 and #203. Begin with isolated tests and a
corrective-migration rehearsal, never production data mutation. Wave 0 must be
merged/approved before implementation PRs are treated as accepted.
