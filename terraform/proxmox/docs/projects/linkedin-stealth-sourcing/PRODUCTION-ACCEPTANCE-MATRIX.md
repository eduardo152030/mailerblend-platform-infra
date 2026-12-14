# Production acceptance matrix

> **PO decisions 2026-12-03:** acceptance now requires manual-only LinkedIn outreach,
> Sistenovo versioned configuration with historical provenance, retained packs with
> explainable evidence, RPO24/RTO4/30-day daily protected backups, and qualified
> isolated QA. Approval is not sent; USER_REPORTED is not provider verification.
> Current AS-IS failures below remain unchanged until implementation evidence exists.

**Status date:** 2026-12-03. This matrix defines gates; it does not infer completion.
“Observed” audit evidence is not production acceptance. No percentage is calculated.

| Gate | Related issue(s) | Expected acceptance evidence | Current verification status | Blocking dependency |
|---|---|---|---|---|
| Infrastructure reconciliation | #191 #192 #31 | Automated Terraform/inventory/runtime diff; immutable artifact-to-commit map | **VERIFIED drift**; not accepted | Reproducible source/build baseline #192 |
| CRM database integrity | #195 #196 #199 #200 #201 #203 | Synthetic migration/replay/concurrency results and aggregate legacy reconciliation | **FAIL:** 67 false invite attempts and unsafe writes | #195/#196 first; pack/lifecycle downstream |
| API authentication and authorization | #201 #224 #230 #235 | Anonymous/viewer/editor/service/revoked matrix for every mutation and worker | **PARTIAL:** CRM anonymous 401; workers unauthenticated | #230/#201; consumer migration #224 |
| Meaningful scoring | #197 | Owner-approved weights, golden differentiation, bounds, provenance and missing-signal tests | **FAIL:** fixed 50/60/70 confirmed live | #225 commercial definitions |
| Pack and segment integrity | #198 #219 #225 | Three-pack/query traces, confidence/rationale and human override/remediation | **FAIL:** simplistic classifier, two null packs, broken canonical reference | #190→#225; #218 canonical selection |
| Deduplication/import idempotency | #199 | Canonical URL variants, batch replay, concurrency and crash injection | **PARTIAL:** exact URL unique only; non-atomic import | #195 ledger correction |
| Human approval and attended execution | #201 #203 #206 #220 #235 #416 | Exact-content JWT approval → AWAITING_MANUAL_ACTION; attended Chromium/Playwright Abrir perfil/Copiar/Enviar; 10/day shared cap; post-acceptance research; USER_REPORTED/UNVERIFIED report | **FAIL AS-IS:** direct invite path and false approval writes; target approved but not implemented | #196→#201→#203; #218/#220 orchestration |
| Worker reliability | #211–#216 | Versioned schemas, durable job/restart tests, bounded provider cost and safe readiness | **UNVERIFIED/INSUFFICIENT:** process health only | #192→#211; ledger #203 for jobs |
| n8n orchestration | #217–#224 | One Git-managed canonical workflow with context/auth/approval/budget/recovery tests | **NOT READY:** all inactive, zero executions, known defects | #217→#218; P0 action/budget gates |
| CRM UI human operations | #204–#210 #65 | Role-based browser integration for all writes and truthful error/provenance states | **PARTIAL:** read-only React UI verified | Backend contracts; #65 final consumer validation |
| Commercial conversion | #226 #227 #229 #208 | Approved identity/templates and atomic contact/opportunity/outcome replay tests | **MISSING:** no conversion implementation; zero outcomes | #190/#225 and #200/#227 |
| Cal.com integration | #228 | Signed create/reschedule/cancel/replay/outage tests with actual event IDs | **MISSING:** only calendar fields | #227 qualification lifecycle |
| Synthetic E2E coverage | #213 #223 #232 | Hermetic full-flow current-run artifacts, strict provider call journals and network denial | **NOT EXECUTED:** plan only | #223/#65/#228/#229 |
| Security and privacy | #215 #230 #231 #233 #235 | Negative auth, compliant-source decision, retention/suppression/restore tests and scans | **FAIL/UNRESOLVED:** P0 worker and policy gaps | #190 identity/purpose; #230/#231 immediate |
| Observability | #194 #210 | Redacted SLOs, semantic funnel, alert firing/resolved and runbook drills | **PARTIAL:** infrastructure health only | #192; truthful ledger #195/#203 |
| Backup and restoration | #193 | Daily encrypted off-host backups, 30-day retention, monitored age/failure/capacity and timed isolated restore proving RPO≤24h/RTO≤4h | **NOT ACCEPTED:** objectives approved; no scheduled core CT jobs or timed LSS restore found | Measured capacity, protected secret/key recovery and #193 implementation |
| Rollback | #193 #234 | Immutable artifact/data rollback rehearsal and reconciliation after restore | **UNVERIFIED** | #193 and full release preflight |
| QA acceptance | #240 #65 #232 #234 | Qualified CT637/alternative isolation and capacity; independent synthetic/UAT evidence tied to SHA/environment; separate credentials and no production egress | **NOT EXECUTED:** CT637 candidate observed; LSS qualification pending | #240→#232; write-consumer validation #65 |
| Production release | #234 | Owner-approved canary with flags off, migration/backup/rollback and observation gates | **BLOCKED:** P0/P1 issues open; workflows remain inactive | #232/#193/#194/#235 and separate PO authorization |

## Additional binding gates

| Gate | Related issue(s) | Expected evidence | Current status | Blocking dependency |
|---|---|---|---|---|
| Sistenovo identity and provenance | #190 #239 #226 | Versioned active Sistenovo config; historical identity/events preserved; reversible migration inventory | **APPROVED PRINCIPLE / NOT IMPLEMENTED** | #190+#192→#239; current commercial detail #225 |
| No automated LinkedIn outreach | #218 #220 #230 #231 #238 #235 | Static call graph, disabled/absent browser routes and strict workflow/network journals showing zero invitations/messages/browser actions/retries | **APPROVED PRINCIPLE / AS-IS PATHS STILL EXIST** | Wave 1 containment and Wave 4 replacement/retirement |

## Root Epic #173 closure conditions

- [ ] Every required P0 and P1 is resolved with environment-appropriate evidence.
- [ ] Every P2 deferral or supersession, including #216, has explicit PO approval.
- [ ] Supported production workflows cannot automate LinkedIn outreach or browser actions.
- [ ] CRM distinguishes proposed/review/approved/manual/reported/verified/accepted/replied/qualified/booked/converted/closed semantics truthfully.
- [ ] Historical false activity is reconciled without destroying evidence.
- [ ] Sistenovo configuration is approved; historical Nucleotecnológico provenance survives.
- [ ] Pack assignment and scoring are explainable, versioned and evidence-based.
- [ ] Infrastructure and workflow artifacts are reproducible and reconciled.
- [ ] Daily backups demonstrate RPO≤24h, RTO≤4h and 30-day retention.
- [ ] QA isolation/capacity/credentials and synthetic E2E pass reproducibly.
- [ ] Security, privacy, suppression and negative zero-side-effect gates pass.
- [ ] Cal.com events and qualified CRM opportunity conversion work idempotently.
- [ ] Operations, monitoring, restoration and rollback are verified.
- [ ] Independent technical review and explicit PO acceptance are recorded.
- [ ] Production deployment is separately authorized and post-deployment checks pass.

## Release decision rule

All gates must link current evidence at the claimed environment level. P0 and P1
are not optional enhancements. P2 reliability/maintainability gates remain required
unless the Product Owner explicitly records a scope-specific variance; no such
variance is assumed. P3 count is zero.

## Evidence levels

1. **Local:** unit/static/build checks.
2. **Isolated integration/QA:** synthetic services and provider mocks.
3. **Deployed:** artifact/configuration observed in the target environment.
4. **Observed working:** behavior tested with safe current-run evidence.
5. **Accepted:** independent review and Product Owner acceptance.

A lower level never substitutes for a higher one. In particular, all n8n
workflows remain inactive and no external outreach is part of acceptance without
separate explicit authorization.
