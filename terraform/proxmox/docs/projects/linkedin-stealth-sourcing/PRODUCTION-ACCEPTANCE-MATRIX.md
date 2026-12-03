# Production acceptance matrix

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
| Human approval enforcement | #201 #203 #206 #220 #235 | Exact-content JWT approval, revocation/expiry and zero provider calls without receipt | **FAIL:** n8n bypass and worker no approval check | #196→#201→#203; UI/orchestration gates |
| Worker reliability | #211–#216 | Versioned schemas, durable job/restart tests, bounded provider cost and safe readiness | **UNVERIFIED/INSUFFICIENT:** process health only | #192→#211; ledger #203 for jobs |
| n8n orchestration | #217–#224 | One Git-managed canonical workflow with context/auth/approval/budget/recovery tests | **NOT READY:** all inactive, zero executions, known defects | #217→#218; P0 action/budget gates |
| CRM UI human operations | #204–#210 #65 | Role-based browser integration for all writes and truthful error/provenance states | **PARTIAL:** read-only React UI verified | Backend contracts; #65 final consumer validation |
| Commercial conversion | #226 #227 #229 #208 | Approved identity/templates and atomic contact/opportunity/outcome replay tests | **MISSING:** no conversion implementation; zero outcomes | #190/#225 and #200/#227 |
| Cal.com integration | #228 | Signed create/reschedule/cancel/replay/outage tests with actual event IDs | **MISSING:** only calendar fields | #227 qualification lifecycle |
| Synthetic E2E coverage | #213 #223 #232 | Hermetic full-flow current-run artifacts, strict provider call journals and network denial | **NOT EXECUTED:** plan only | #223/#65/#228/#229 |
| Security and privacy | #215 #230 #231 #233 #235 | Negative auth, compliant-source decision, retention/suppression/restore tests and scans | **FAIL/UNRESOLVED:** P0 worker and policy gaps | #190 identity/purpose; #230/#231 immediate |
| Observability | #194 #210 | Redacted SLOs, semantic funnel, alert firing/resolved and runbook drills | **PARTIAL:** infrastructure health only | #192; truthful ledger #195/#203 |
| Backup and restoration | #193 | Scheduled encrypted off-host jobs and isolated CRM/n8n/worker restore evidence | **NOT ACCEPTED:** no scheduled core CT jobs found | Backup design/owner RPO-RTO within #193 |
| Rollback | #193 #234 | Immutable artifact/data rollback rehearsal and reconciliation after restore | **UNVERIFIED** | #193 and full release preflight |
| QA acceptance | #65 #232 #234 | Independent reviewed synthetic/UAT evidence tied to SHA/environment; no false passes | **NOT EXECUTED** | E2E and write-consumer validation |
| Production release | #234 | Owner-approved canary with flags off, migration/backup/rollback and observation gates | **BLOCKED:** P0/P1 issues open; workflows remain inactive | #232/#193/#194/#235 and separate PO authorization |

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
