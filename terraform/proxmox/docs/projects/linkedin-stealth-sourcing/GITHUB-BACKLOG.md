# GitHub delivery backlog

**Verified live:** 2026-12-03. Root: [#173](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173).
**Audit PR:** [#237](https://github.com/eduardo152030/mailerblend-platform-infra/pull/237).
**Authority:** GitHub issues and native relationships; this file is an index, not a competing backlog.

## Functional Epics

| Epic | Priority | Scope |
|---|---|---|
| [#174 LSS-00](https://github.com/eduardo152030/mailerblend-platform-infra/issues/174) | P1 | Discovery & Technical Audit |
| [#175 LSS-01](https://github.com/eduardo152030/mailerblend-platform-infra/issues/175) | P1 | Infrastructure & IaC |
| [#176 LSS-02](https://github.com/eduardo152030/mailerblend-platform-infra/issues/176) | P0 | CRM Backend & Data Integrity |
| [#177 LSS-03](https://github.com/eduardo152030/mailerblend-platform-infra/issues/177) | P1 | CRM Frontend & Human Operations |
| [#178 LSS-04](https://github.com/eduardo152030/mailerblend-platform-infra/issues/178) | P1 | Discovery & Enrichment Workers |
| [#179 LSS-05](https://github.com/eduardo152030/mailerblend-platform-infra/issues/179) | P0 | n8n Workflow Orchestration |
| [#180 LSS-06](https://github.com/eduardo152030/mailerblend-platform-infra/issues/180) | P1 | Commercial Lifecycle & Conversion |
| [#181 LSS-07](https://github.com/eduardo152030/mailerblend-platform-infra/issues/181) | P0 | Security, E2E & Production Release |

## Implementation and acceptance issues (48)

Priorities: P0=10, P1=32, P2=6, P3=0. All are open/TODO; none is implemented by the audit.

| Issue | Epic | Pri. | Blocked by | Acceptance summary |
|---|---|---|---|---|
| [#190](https://github.com/eduardo152030/mailerblend-platform-infra/issues/190) Ratify product requirements and Nucleotecnológico/Sistenovo identity boundaries | LSS-00 | P1 | — | Owner approves mission, target audience and expected outcomes |
| [#191](https://github.com/eduardo152030/mailerblend-platform-infra/issues/191) Reconcile CT619/CT620 disk and runtime inventory drift | LSS-01 | P2 | — | Automated inventory diff reports no unexplained resource drift |
| [#192](https://github.com/eduardo152030/mailerblend-platform-infra/issues/192) Make CRM, n8n and worker builds reproducible and source-complete | LSS-01 | P1 | — | Every running artifact maps to a commit and immutable digest |
| [#193](https://github.com/eduardo152030/mailerblend-platform-infra/issues/193) Implement scheduled backups and isolated restore rehearsals for LSS state | LSS-01 | P1 | — | Scheduled backups cover CT618/619/620 and monitored failures alert |
| [#194](https://github.com/eduardo152030/mailerblend-platform-infra/issues/194) Add service and workflow observability with actionable alerts | LSS-01 | P2 | [#192](https://github.com/eduardo152030/mailerblend-platform-infra/issues/192) | Alerts cover process readiness, queue age, failures, approvals and external-action verification |
| [#31](https://github.com/eduardo152030/mailerblend-platform-infra/issues/31) Remove legacy Budibase runtime and exclusive dependencies safely | LSS-01 | P2 | [#192](https://github.com/eduardo152030/mailerblend-platform-infra/issues/192) | No active consumer or required rollback dependency remains |
| [#195](https://github.com/eduardo152030/mailerblend-platform-infra/issues/195) Prevent false invitation-completed records during lead import | LSS-02 | P0 | — | Synthetic import creates no INVITE, sent timestamp or completed external action |
| [#196](https://github.com/eduardo152030/mailerblend-platform-infra/issues/196) Stop approval decisions from creating unverified sent conversations | LSS-02 | P0 | — | Approving a draft creates no SENT conversation or external timestamp |
| [#197](https://github.com/eduardo152030/mailerblend-platform-infra/issues/197) Implement explainable data-driven lead scoring | LSS-02 | P1 | [#225](https://github.com/eduardo152030/mailerblend-platform-infra/issues/225) | Identical inputs and scoring version reproduce identical results |
| [#198](https://github.com/eduardo152030/mailerblend-platform-infra/issues/198) Replace review-count pack classification and resolve unassigned leads | LSS-02 | P1 | [#225](https://github.com/eduardo152030/mailerblend-platform-infra/issues/225) | Review count alone cannot determine a pack |
| [#199](https://github.com/eduardo152030/mailerblend-platform-infra/issues/199) Make lead import atomic, canonical and idempotent | LSS-02 | P1 | [#195](https://github.com/eduardo152030/mailerblend-platform-infra/issues/195) | Canonical URL variants deduplicate without corrupting existing links |
| [#200](https://github.com/eduardo152030/mailerblend-platform-infra/issues/200) Enforce a valid lead lifecycle state machine | LSS-02 | P1 | — | Illegal/skipped transitions are rejected with stable errors |
| [#201](https://github.com/eduardo152030/mailerblend-platform-infra/issues/201) Bind approval decisions to authenticated humans atomically | LSS-02 | P0 | [#196](https://github.com/eduardo152030/mailerblend-platform-infra/issues/196) | approved_by derives from authenticated subject, never payload |
| [#202](https://github.com/eduardo152030/mailerblend-platform-infra/issues/202) Make knowledge-base query reads side-effect free | LSS-02 | P1 | — | GET performs no INSERT/UPDATE/DELETE under any query parameters |
| [#203](https://github.com/eduardo152030/mailerblend-platform-infra/issues/203) Create a verified idempotent external-action ledger | LSS-02 | P0 | [#195](https://github.com/eduardo152030/mailerblend-platform-infra/issues/195), [#196](https://github.com/eduardo152030/mailerblend-platform-infra/issues/196), [#200](https://github.com/eduardo152030/mailerblend-platform-infra/issues/200), [#201](https://github.com/eduardo152030/mailerblend-platform-infra/issues/201) | No dispatch exists without a matching valid approval |
| [#204](https://github.com/eduardo152030/mailerblend-platform-infra/issues/204) Implement authorized manual lead import in the React UI | LSS-03 | P1 | [#199](https://github.com/eduardo152030/mailerblend-platform-infra/issues/199) | Editors can import synthetic valid leads and see per-item outcomes |
| [#205](https://github.com/eduardo152030/mailerblend-platform-infra/issues/205) Implement safe lead editing and archival in the React UI | LSS-03 | P1 | [#200](https://github.com/eduardo152030/mailerblend-platform-infra/issues/200) | Editors correct allowed fields without overriding authoritative scores |
| [#206](https://github.com/eduardo152030/mailerblend-platform-infra/issues/206) Build the human approval workspace for external actions | LSS-03 | P0 | [#201](https://github.com/eduardo152030/mailerblend-platform-infra/issues/201), [#203](https://github.com/eduardo152030/mailerblend-platform-infra/issues/203) | Every decision displays lead, pack, query, draft and intended action |
| [#207](https://github.com/eduardo152030/mailerblend-platform-infra/issues/207) Implement conversation review and verified human recording | LSS-03 | P1 | [#196](https://github.com/eduardo152030/mailerblend-platform-infra/issues/196), [#200](https://github.com/eduardo152030/mailerblend-platform-infra/issues/200) | Draft, approved, dispatched, verified and received entries are visually distinct |
| [#208](https://github.com/eduardo152030/mailerblend-platform-infra/issues/208) Implement qualification and commercial outcome operations | LSS-03 | P1 | [#229](https://github.com/eduardo152030/mailerblend-platform-infra/issues/229) | Authorized users record each supported outcome with required rationale |
| [#209](https://github.com/eduardo152030/mailerblend-platform-infra/issues/209) Enable governed LinkedIn configuration writes | LSS-03 | P2 | [#202](https://github.com/eduardo152030/mailerblend-platform-infra/issues/202) | Only authorized editors change versioned configuration |
| [#210](https://github.com/eduardo152030/mailerblend-platform-infra/issues/210) Make operational dashboards reflect verified commercial truth | LSS-03 | P2 | [#195](https://github.com/eduardo152030/mailerblend-platform-infra/issues/195), [#203](https://github.com/eduardo152030/mailerblend-platform-infra/issues/203) | Import volume is never presented as outreach |
| [#65](https://github.com/eduardo152030/mailerblend-platform-infra/issues/65) Validate all authorized LinkedIn write-operation contracts | LSS-03 | P1 | [#204](https://github.com/eduardo152030/mailerblend-platform-infra/issues/204), [#205](https://github.com/eduardo152030/mailerblend-platform-infra/issues/205), [#206](https://github.com/eduardo152030/mailerblend-platform-infra/issues/206), [#207](https://github.com/eduardo152030/mailerblend-platform-infra/issues/207), [#208](https://github.com/eduardo152030/mailerblend-platform-infra/issues/208), [#209](https://github.com/eduardo152030/mailerblend-platform-infra/issues/209) | Every write consumer has a versioned request/response and authorization contract |
| [#211](https://github.com/eduardo152030/mailerblend-platform-infra/issues/211) Publish versioned worker request and response contracts | LSS-04 | P1 | [#192](https://github.com/eduardo152030/mailerblend-platform-infra/issues/192) | All routes/methods and success/error schemas are machine-readable |
| [#212](https://github.com/eduardo152030/mailerblend-platform-infra/issues/212) Add durable idempotent job execution and bounded retries | LSS-04 | P1 | [#211](https://github.com/eduardo152030/mailerblend-platform-infra/issues/211), [#203](https://github.com/eduardo152030/mailerblend-platform-infra/issues/203) | Job IDs and idempotency keys survive worker restart in isolated tests |
| [#213](https://github.com/eduardo152030/mailerblend-platform-infra/issues/213) Add synthetic parser and enrichment contract tests | LSS-04 | P1 | [#211](https://github.com/eduardo152030/mailerblend-platform-infra/issues/211) | Parser fixtures cover language, punctuation, missing fields and malformed DOM |
| [#214](https://github.com/eduardo152030/mailerblend-platform-infra/issues/214) Bound enrichment batches, timeouts and external API cost | LSS-04 | P1 | [#211](https://github.com/eduardo152030/mailerblend-platform-infra/issues/211) | Batch size and response size have enforced documented limits |
| [#215](https://github.com/eduardo152030/mailerblend-platform-infra/issues/215) Protect browser sessions and evidence with retention controls | LSS-04 | P1 | [#190](https://github.com/eduardo152030/mailerblend-platform-infra/issues/190) | Session/evidence permissions and encryption are verified |
| [#216](https://github.com/eduardo152030/mailerblend-platform-infra/issues/216) Harden browser isolation and readiness semantics | LSS-04 | P2 | [#192](https://github.com/eduardo152030/mailerblend-platform-infra/issues/192) | Browser sandbox and minimal capabilities are enabled or an accepted isolation equivalent is evidenced |
| [#217](https://github.com/eduardo152030/mailerblend-platform-infra/issues/217) Version sanitized n8n workflow definitions and reconciliation | LSS-05 | P1 | [#192](https://github.com/eduardo152030/mailerblend-platform-infra/issues/192) | All 11 current workflows are represented or explicitly excluded with reason |
| [#218](https://github.com/eduardo152030/mailerblend-platform-infra/issues/218) Select and consolidate the canonical 3 PACKS workflow | LSS-05 | P1 | [#217](https://github.com/eduardo152030/mailerblend-platform-infra/issues/217) | A documented comparison covers all three candidates and archived predecessors |
| [#219](https://github.com/eduardo152030/mailerblend-platform-infra/issues/219) Preserve pack, query and segment context through orchestration | LSS-05 | P1 | [#218](https://github.com/eduardo152030/mailerblend-platform-infra/issues/218), [#198](https://github.com/eduardo152030/mailerblend-platform-infra/issues/198), [#225](https://github.com/eduardo152030/mailerblend-platform-infra/issues/225) | Every generated lead retains its actual pack and originating query/hash |
| [#220](https://github.com/eduardo152030/mailerblend-platform-infra/issues/220) Require explicit human approval before every external action | LSS-05 | P0 | [#218](https://github.com/eduardo152030/mailerblend-platform-infra/issues/218), [#201](https://github.com/eduardo152030/mailerblend-platform-infra/issues/201), [#203](https://github.com/eduardo152030/mailerblend-platform-infra/issues/203), [#231](https://github.com/eduardo152030/mailerblend-platform-infra/issues/231) | No schedule/manual retry can reach dispatch without a valid matching approval |
| [#221](https://github.com/eduardo152030/mailerblend-platform-infra/issues/221) Enforce atomic invitation budgets and cooldowns | LSS-05 | P0 | [#218](https://github.com/eduardo152030/mailerblend-platform-infra/issues/218), [#203](https://github.com/eduardo152030/mailerblend-platform-infra/issues/203) | Rate-limit response cannot be ignored by the workflow |
| [#222](https://github.com/eduardo152030/mailerblend-platform-infra/issues/222) Add safe retry, error handling and recovery to workflows | LSS-05 | P1 | [#218](https://github.com/eduardo152030/mailerblend-platform-infra/issues/218), [#212](https://github.com/eduardo152030/mailerblend-platform-infra/issues/212) | Transient reads retry with bounded backoff; external actions never blind-retry |
| [#223](https://github.com/eduardo152030/mailerblend-platform-infra/issues/223) Add mocked orchestration contract and recovery tests | LSS-05 | P1 | [#219](https://github.com/eduardo152030/mailerblend-platform-infra/issues/219), [#220](https://github.com/eduardo152030/mailerblend-platform-infra/issues/220), [#221](https://github.com/eduardo152030/mailerblend-platform-infra/issues/221), [#213](https://github.com/eduardo152030/mailerblend-platform-infra/issues/213) | CI runs without production credentials or network |
| [#224](https://github.com/eduardo152030/mailerblend-platform-infra/issues/224) Migrate workflow imports to the authenticated service contract | LSS-05 | P1 | [#218](https://github.com/eduardo152030/mailerblend-platform-infra/issues/218), [#199](https://github.com/eduardo152030/mailerblend-platform-infra/issues/199) | All canonical imports use /import/service and the documented header |
| [#225](https://github.com/eduardo152030/mailerblend-platform-infra/issues/225) Approve current GUARDIAN, MOTOR and FORTALEZA commercial definitions | LSS-06 | P1 | [#190](https://github.com/eduardo152030/mailerblend-platform-infra/issues/190) | Each pack has owner-approved offer, ICP, disqualifiers and signal weights |
| [#226](https://github.com/eduardo152030/mailerblend-platform-infra/issues/226) Govern commercial templates under the approved business identity | LSS-06 | P1 | [#225](https://github.com/eduardo152030/mailerblend-platform-infra/issues/225) | Every active template maps to approved pack/identity/version |
| [#227](https://github.com/eduardo152030/mailerblend-platform-infra/issues/227) Implement governed qualification and conversation lifecycle | LSS-06 | P1 | [#200](https://github.com/eduardo152030/mailerblend-platform-infra/issues/200), [#225](https://github.com/eduardo152030/mailerblend-platform-infra/issues/225) | Qualification states require approved evidence and actor attribution |
| [#228](https://github.com/eduardo152030/mailerblend-platform-infra/issues/228) Integrate Cal.com meetings with verified idempotent callbacks | LSS-06 | P1 | [#227](https://github.com/eduardo152030/mailerblend-platform-infra/issues/227) | Only qualified/authorized leads receive booking proposals |
| [#229](https://github.com/eduardo152030/mailerblend-platform-infra/issues/229) Implement atomic CRM opportunity conversion | LSS-06 | P1 | [#227](https://github.com/eduardo152030/mailerblend-platform-infra/issues/227) | One qualified lead cannot create duplicate contacts/opportunities under replay |
| [#230](https://github.com/eduardo152030/mailerblend-platform-infra/issues/230) Authenticate workers and restrict network exposure | LSS-07 | P0 | — | Anonymous and wrong-identity calls to every non-health route fail closed |
| [#231](https://github.com/eduardo152030/mailerblend-platform-infra/issues/231) Define a compliant external-action policy and disable stealth evasion | LSS-07 | P0 | — | Owner records permitted/prohibited discovery and outreach methods |
| [#232](https://github.com/eduardo152030/mailerblend-platform-infra/issues/232) Build the synthetic end-to-end acceptance harness | LSS-07 | P1 | [#223](https://github.com/eduardo152030/mailerblend-platform-infra/issues/223), [#65](https://github.com/eduardo152030/mailerblend-platform-infra/issues/65), [#228](https://github.com/eduardo152030/mailerblend-platform-infra/issues/228), [#229](https://github.com/eduardo152030/mailerblend-platform-infra/issues/229) | Discovery-to-opportunity journeys pass for all three packs |
| [#233](https://github.com/eduardo152030/mailerblend-platform-infra/issues/233) Implement privacy, retention and outreach suppression controls | LSS-07 | P1 | [#190](https://github.com/eduardo152030/mailerblend-platform-infra/issues/190), [#215](https://github.com/eduardo152030/mailerblend-platform-infra/issues/215) | Approved data inventory names purpose, owner and retention per store |
| [#234](https://github.com/eduardo152030/mailerblend-platform-infra/issues/234) Publish a controlled QA, release and rollback runbook | LSS-07 | P1 | [#232](https://github.com/eduardo152030/mailerblend-platform-infra/issues/232), [#193](https://github.com/eduardo152030/mailerblend-platform-infra/issues/193), [#194](https://github.com/eduardo152030/mailerblend-platform-infra/issues/194), [#235](https://github.com/eduardo152030/mailerblend-platform-infra/issues/235) | Every acceptance-matrix gate links passing evidence and owner approval |
| [#235](https://github.com/eduardo152030/mailerblend-platform-infra/issues/235) Prove negative authorization and zero unintended side effects | LSS-07 | P0 | [#230](https://github.com/eduardo152030/mailerblend-platform-infra/issues/230), [#224](https://github.com/eduardo152030/mailerblend-platform-infra/issues/224), [#201](https://github.com/eduardo152030/mailerblend-platform-infra/issues/201), [#203](https://github.com/eduardo152030/mailerblend-platform-infra/issues/203) | Anonymous/viewer/revoked callers cannot mutate CRM or invoke workers |

## Dependency graph

```mermaid
flowchart TD
  R173["Root Epic #173"]
  R173 --> E174["LSS-00 #174"]
  R173 --> E175["LSS-01 #175"]
  R173 --> E176["LSS-02 #176"]
  R173 --> E177["LSS-03 #177"]
  R173 --> E178["LSS-04 #178"]
  R173 --> E179["LSS-05 #179"]
  R173 --> E180["LSS-06 #180"]
  R173 --> E181["LSS-07 #181"]
  I192["#192"] --> I194["#194"]
  I192["#192"] --> I31["#31"]
  I225["#225"] --> I197["#197"]
  I225["#225"] --> I198["#198"]
  I195["#195"] --> I199["#199"]
  I196["#196"] --> I201["#201"]
  I195["#195"] --> I203["#203"]
  I196["#196"] --> I203["#203"]
  I200["#200"] --> I203["#203"]
  I201["#201"] --> I203["#203"]
  I199["#199"] --> I204["#204"]
  I200["#200"] --> I205["#205"]
  I201["#201"] --> I206["#206"]
  I203["#203"] --> I206["#206"]
  I196["#196"] --> I207["#207"]
  I200["#200"] --> I207["#207"]
  I229["#229"] --> I208["#208"]
  I202["#202"] --> I209["#209"]
  I195["#195"] --> I210["#210"]
  I203["#203"] --> I210["#210"]
  I204["#204"] --> I65["#65"]
  I205["#205"] --> I65["#65"]
  I206["#206"] --> I65["#65"]
  I207["#207"] --> I65["#65"]
  I208["#208"] --> I65["#65"]
  I209["#209"] --> I65["#65"]
  I192["#192"] --> I211["#211"]
  I211["#211"] --> I212["#212"]
  I203["#203"] --> I212["#212"]
  I211["#211"] --> I213["#213"]
  I211["#211"] --> I214["#214"]
  I190["#190"] --> I215["#215"]
  I192["#192"] --> I216["#216"]
  I192["#192"] --> I217["#217"]
  I217["#217"] --> I218["#218"]
  I218["#218"] --> I219["#219"]
  I198["#198"] --> I219["#219"]
  I225["#225"] --> I219["#219"]
  I218["#218"] --> I220["#220"]
  I201["#201"] --> I220["#220"]
  I203["#203"] --> I220["#220"]
  I231["#231"] --> I220["#220"]
  I218["#218"] --> I221["#221"]
  I203["#203"] --> I221["#221"]
  I218["#218"] --> I222["#222"]
  I212["#212"] --> I222["#222"]
  I219["#219"] --> I223["#223"]
  I220["#220"] --> I223["#223"]
  I221["#221"] --> I223["#223"]
  I213["#213"] --> I223["#223"]
  I218["#218"] --> I224["#224"]
  I199["#199"] --> I224["#224"]
  I190["#190"] --> I225["#225"]
  I225["#225"] --> I226["#226"]
  I200["#200"] --> I227["#227"]
  I225["#225"] --> I227["#227"]
  I227["#227"] --> I228["#228"]
  I227["#227"] --> I229["#229"]
  I223["#223"] --> I232["#232"]
  I65["#65"] --> I232["#232"]
  I228["#228"] --> I232["#232"]
  I229["#229"] --> I232["#232"]
  I190["#190"] --> I233["#233"]
  I215["#215"] --> I233["#233"]
  I232["#232"] --> I234["#234"]
  I193["#193"] --> I234["#234"]
  I194["#194"] --> I234["#234"]
  I235["#235"] --> I234["#234"]
  I230["#230"] --> I235["#235"]
  I224["#224"] --> I235["#235"]
  I201["#201"] --> I235["#235"]
  I203["#203"] --> I235["#235"]
  E174 --> I190["#190"]
  E175 --> I191["#191"]
  E175 --> I192["#192"]
  E175 --> I193["#193"]
  E176 --> I195["#195"]
  E176 --> I196["#196"]
  E176 --> I200["#200"]
  E176 --> I202["#202"]
  E181 --> I230["#230"]
  E181 --> I231["#231"]
```

## Critical path and parallel streams

- Product/commercial: #190 → #225 → #197/#198/#227 → #228/#229 → #232 → #234.
- Action integrity: #196 → #201 → #203 → #206/#212/#220/#221 → #223 → #232.
- Source/contracts: #192 → #211 → #212; #192 → #217 → #218 → #219.
- Immediate independent P0 containment: #195, #230 and #231.
- QA prerequisites: #65, #223, #228, #229 → #232; #193/#194/#235 and #232 → #234.

## Verification

- Root native sub-issues exactly match 8 functional Epics.
- All 48 implementation issues exactly match their declared Epic sub-issues.
- Every native blocked-by set and issue-body dependency equals the graph; cycle check passed.
- Project/type/component/priority labels, open state and exact-title uniqueness passed.
- Reused #31 and #65 preserve historical context; no historical issue was closed.

## Product Owner decisions

#190 identity/product boundaries; #225 packs/ICPs/prices; #231 permitted providers and stealth/manual/API policy. Production activation is a separate decision after #234.
