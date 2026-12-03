# Gap analysis

> **Reconciled 2026-12-03:** original findings remain valid AS-IS, but target
> remediations follow five ADRs and manual-only outreach. See
> [BACKLOG-RECONCILIATION.md](BACKLOG-RECONCILIATION.md) for every issue,
> including new #238/#239/#240 and proposed supersession #216. Counts and graph
> in [GITHUB-BACKLOG.md](GITHUB-BACKLOG.md) supersede earlier totals.

**Basis:** verified findings on 2026-12-03. Dependencies and full acceptance criteria are authoritative in GitHub.

| Missing capability / defect | Component / severity | Dependencies | Suggested remediation and acceptance summary | Issue |
|---|---|---|---|---|
| Product/identity contract absent | Shared P1 | none | Owner ratifies mission, identity/domain/data boundaries and audience | #190 |
| Inventory/resource drift | CT619/620 P2 | none | Reconcile 10G live vs 16/20G YAML; automated no-drift report | #191 |
| Non-reproducible/source-incomplete deployments | Shared P1 | none | Version Node source/locks, pin images, map artifacts to commits | #192 |
| Scheduled backups/restores absent | Shared P1 | none | Encrypted off-host backups, RPO/RTO and isolated restores | #193 |
| Business observability absent | Shared P2 | #192 | Redacted queue/approval/action/outcome SLOs and alert drills | #194 |
| Legacy Budibase artifacts remain | CT618 P2 | #192 | Verify consumers/rollback, authorized cleanup and reconciliation | #31 |
| False import invitations | CT618 P0 | none | Stop attempt creation; account for 67 legacy rows without claiming sends | #195 |
| Approval creates unsent SENT message | CT618 P0 | none | Decision-only approval; verified delivery writes separately | #196 |
| Fixed scores/client score override | CT618 P1 | #225 | Versioned explainable scoring and golden/property tests | #197 |
| Simplistic pack assignment/two null packs | CT618 P1 | #225 | ICP/confidence/review; no missing-data GUARDIAN default | #198 |
| Non-atomic/non-idempotent import | CT618 P1 | #195 | Canonical URLs, batch keys, transactions and replay tests | #199 |
| Unconstrained lead transitions | CT618 P1 | none | State machine, actor/reason, locking and matrix tests | #200 |
| Spoofable/non-atomic approvals | CT618 P0 | #196 | JWT actor, action/content version, expiry and atomic decisions | #201 |
| GET query endpoint mutates | CT618 P1 | none | Read-only preview and explicit idempotent POST mutation | #202 |
| No verified action ledger | CT618 P0 | #195/#196/#200/#201 | Approval-bound unique actions, evidence and unknown/reconcile state | #203 |
| UI manual import absent | CT618 P1 | #199 | Authorized import, duplicate/error display and role tests | #204 |
| UI safe edit/archive absent | CT618 P1 | #200 | Preserve history, conflict detection and no default cascade deletion | #205 |
| Human approval workspace absent | CT618 P0 | #201/#203 | Exact-content review/receipt and zero direct worker calls | #206 |
| Conversation operations absent | CT618 P1 | #196/#200 | Distinguish drafts/manual notes/verified provider events | #207 |
| Outcome operations absent | CT618 P1 | #229 | Verified meeting/opportunity references and idempotent outcomes | #208 |
| Configuration writes absent | CT618 P2 | #202 | Versioned role-controlled KB/template/limit/cooldown editing | #209 |
| Misleading dashboards | CT618 P2 | #195/#203 | Separate imports/proposals/attempts/verified sends/conversions | #210 |
| Historical write acceptance open | Shared P1 | #204–#209 | Reused #65 verifies every consumer, role and idempotency contract | #65 |
| Worker schemas absent | CT620 P1 | #192 | Machine-readable versioned routes, errors and compatibility | #211 |
| No durable jobs/safe retry | CT620 P1 | #211/#203 | Persistent job keys/leases/DLQ and crash/restart tests | #212 |
| Safe worker test suite absent | CT620 P1 | #211 | Hermetic parser/enrichment fixtures with network disabled | #213 |
| Enrichment cost/resource bounds absent | CT620 P1 | #211 | Batch/global deadlines, quotas, cache and circuit breaker | #214 |
| Session/evidence governance absent | CT620 P1 | #190 | Encryption, redaction, retention/deletion and backup policy | #215 |
| Browser containment/readiness weak | CT620 P2 | #192 | Sandbox/minimal capabilities and side-effect-free readiness | #216 |

| Live-only workflow definitions | CT619 P1 | #192 | Sanitized Git exports, drift detection and isolated restore | #217 |
| Three competing canonical workflows | CT619 P1 | #217 | Compare/fix/select one; preserve rollback exports | #218 |
| Pack/query context defects | CT619 P1 | #218/#198/#225 | Immutable context across split/batch/retry; three-pack traces | #219 |
| Direct unapproved invitations | CT619 P0 | #218/#201/#203/#231 | Approval-receipt gate, revocation/stale checks and zero-call negatives | #220 |
| Budget/cooldown bypass | CT619 P0 | #218/#203 | Atomic global/per-pack reservations and concurrency tests | #221 |
| No workflow recovery policy | CT619 P1 | #218/#212 | Retry classes, error branches, DLQ and safe replay | #222 |
| No orchestration E2E | CT619 P1 | #219/#220/#221/#213 | Strict mocked n8n harness and call-count assertions | #223 |
| Legacy import consumer contract | CT619 P1 | #218/#199 | `/import/service`, credential rotation and fail-closed tests | #224 |
| Packs/ICPs/prices not currently approved | Shared P1 | #190 | Owner-versioned offers, ICPs, weights and exclusions | #225 |
| Template identity/governance missing | Shared P1 | #225 | Approved templates, rendering and suppression/A-B rules | #226 |
| Qualification lifecycle missing | CT618 P1 | #200/#225 | Evidence-based states, suppression and next actions | #227 |
| Cal.com missing | Shared P1 | #227 | Signed idempotent booking/reschedule/cancel/reconciliation | #228 |
| CRM opportunity conversion missing | CT618 P1 | #227 | Atomic/saga contact+opportunity+outcome with replay tests | #229 |
| Worker auth/network restriction missing | CT620 P0 | none | Service identity, allowlists and negative network/auth matrix | #230 |
| Platform compliance decision missing | Shared P0 | none | Remove/disable evasion; approve permitted provider/manual paths | #231 |
| Full synthetic E2E absent | Shared P1 | #223/#65/#228/#229 | Hermetic discovery-to-conversion and recovery evidence | #232 |
| Privacy/suppression missing | Shared P1 | #190/#215 | Purpose/retention/rights and restore-safe opt-out enforcement | #233 |
| Controlled release absent | Shared P1 | #232/#193/#194/#235 | Immutable canary, flags-off, UAT, halt and rollback evidence | #234 |
| Negative side-effect tests absent | Shared P0 | #230/#224/#201/#203 | Strict auth/replay/direct-worker tests with provider/database journals | #235 |

## Overall readiness

**VERIFIED:** infrastructure and substantial storage/API/UI building blocks exist.
**VERIFIED:** no observed working E2E chain and multiple P0 blockers exist.
**UNKNOWN:** real provider behavior and external delivery. No completion
percentage is provided; use the acceptance matrix and issue evidence instead.
