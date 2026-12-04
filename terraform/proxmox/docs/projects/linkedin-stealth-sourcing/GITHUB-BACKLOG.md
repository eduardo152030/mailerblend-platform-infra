# GitHub delivery backlog

**Verified live after PO reconciliation:** 2026-12-03. Root [#173](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173); audit PR [#237](https://github.com/eduardo152030/mailerblend-platform-infra/pull/237).
**Authority:** GitHub. Target: PRODUCT-REQUIREMENTS.md + ADR-001…005 + IMPLEMENTATION-WAVES.md. Historical AS-IS defects remain open.

**Counts:** 51 open including #216 superseded-pending-review: P0=10, P1=34, P2=7, P3=0. Active required: 50 (P0=10, P1=34, P2=6).

## Functional Epics

| Epic | Scope |
|---|---|
| [#174 LSS-00](https://github.com/eduardo152030/mailerblend-platform-infra/issues/174) | PO decisions/ADRs and audit review recorded; implementation remains open. |
| [#175 LSS-01](https://github.com/eduardo152030/mailerblend-platform-infra/issues/175) | ADR-004: daily/RPO24/RTO4/30-day protected recovery; #240 qualifies QA early. |
| [#176 LSS-02](https://github.com/eduardo152030/mailerblend-platform-infra/issues/176) | Separate draft/manual/relationship/qualification states; truthful USER_REPORTED provenance. |
| [#177 LSS-03](https://github.com/eduardo152030/mailerblend-platform-infra/issues/177) | Human review/edit/copy/profile-link and manual action reports; no dispatch. |
| [#178 LSS-04](https://github.com/eduardo152030/mailerblend-platform-infra/issues/178) | KEEP/REFACTOR authorized enrichment; #238 retires browser worker; #216 supersession pending PO. |
| [#179 LSS-05](https://github.com/eduardo152030/mailerblend-platform-infra/issues/179) | #218 replaces invitation workflow; n8n never calls LinkedIn/browser outreach; #221 now P2 internal quotas/reminders. |
| [#180 LSS-06](https://github.com/eduardo152030/mailerblend-platform-infra/issues/180) | Sistenovo config #239 and retained packs; historical prices/SLAs/details not automatically current. |
| [#181 LSS-07](https://github.com/eduardo152030/mailerblend-platform-infra/issues/181) | Manual-only security, #240 isolated QA, RPO/RTO and separate PO/deployment acceptance. |

## Issues

| Issue | Epic | Pri. | Disposition | Blocked by |
|---|---|---|---|---|
| [#31](https://github.com/eduardo152030/mailerblend-platform-infra/issues/31) Remove legacy Budibase runtime and exclusive dependencies safely | #175 | P2 | KEEP AS IS | #192 |
| [#65](https://github.com/eduardo152030/mailerblend-platform-infra/issues/65) Validate all authorized LinkedIn write-operation contracts | #177 | P1 | UPDATE ACCEPTANCE CRITERIA | #204, #205, #206, #207, #208, #209 |
| [#190](https://github.com/eduardo152030/mailerblend-platform-infra/issues/190) Document Sistenovo identity migration and provenance requirements | #174 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA | — |
| [#191](https://github.com/eduardo152030/mailerblend-platform-infra/issues/191) Reconcile CT619/CT620 disk and runtime inventory drift | #175 | P2 | KEEP AS IS | — |
| [#192](https://github.com/eduardo152030/mailerblend-platform-infra/issues/192) Make CRM, n8n and worker builds reproducible and source-complete | #175 | P1 | UPDATE ACCEPTANCE CRITERIA | — |
| [#193](https://github.com/eduardo152030/mailerblend-platform-infra/issues/193) Implement scheduled backups and isolated restore rehearsals for LSS state | #175 | P1 | UPDATE ACCEPTANCE CRITERIA | — |
| [#194](https://github.com/eduardo152030/mailerblend-platform-infra/issues/194) Add service and workflow observability with actionable alerts | #175 | P2 | UPDATE ACCEPTANCE CRITERIA + DEPENDENCIES | #192, #203 |
| [#195](https://github.com/eduardo152030/mailerblend-platform-infra/issues/195) Prevent false invitation records and reconcile legacy imports | #176 | P0 | UPDATE ACCEPTANCE CRITERIA | — |
| [#196](https://github.com/eduardo152030/mailerblend-platform-infra/issues/196) Separate draft approval from user-reported outreach | #176 | P0 | UPDATE ACCEPTANCE CRITERIA | — |
| [#197](https://github.com/eduardo152030/mailerblend-platform-infra/issues/197) Implement explainable data-driven lead scoring | #176 | P1 | UPDATE ACCEPTANCE CRITERIA + DEPENDENCIES | #225, #239 |
| [#198](https://github.com/eduardo152030/mailerblend-platform-infra/issues/198) Replace review-count pack classification and resolve unassigned leads | #176 | P1 | UPDATE ACCEPTANCE CRITERIA + DEPENDENCIES | #225, #239 |
| [#199](https://github.com/eduardo152030/mailerblend-platform-infra/issues/199) Make lead import atomic, canonical and idempotent | #176 | P1 | KEEP AS IS | #195 |
| [#200](https://github.com/eduardo152030/mailerblend-platform-infra/issues/200) Implement separated draft, action and commercial lifecycle states | #176 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA | — |
| [#201](https://github.com/eduardo152030/mailerblend-platform-infra/issues/201) Bind draft approvals to authenticated humans and content versions | #176 | P0 | UPDATE ACCEPTANCE CRITERIA | #196 |
| [#202](https://github.com/eduardo152030/mailerblend-platform-infra/issues/202) Make knowledge-base query reads side-effect free | #176 | P1 | KEEP AS IS | — |
| [#203](https://github.com/eduardo152030/mailerblend-platform-infra/issues/203) Create an auditable manual action ledger with explicit provenance | #176 | P0 | UPDATE SCOPE + ACCEPTANCE CRITERIA | #195, #196, #200, #201 |
| [#204](https://github.com/eduardo152030/mailerblend-platform-infra/issues/204) Implement authorized manual lead import in the React UI | #177 | P1 | KEEP AS IS | #199 |
| [#205](https://github.com/eduardo152030/mailerblend-platform-infra/issues/205) Implement safe lead editing and archival in the React UI | #177 | P1 | KEEP AS IS | #200 |
| [#206](https://github.com/eduardo152030/mailerblend-platform-infra/issues/206) Build the human review, copy and manual action workspace | #177 | P0 | UPDATE SCOPE + ACCEPTANCE CRITERIA | #201, #203 |
| [#207](https://github.com/eduardo152030/mailerblend-platform-infra/issues/207) Implement conversation and user-reported outreach recording | #177 | P1 | UPDATE ACCEPTANCE CRITERIA + DEPENDENCIES | #196, #200, #203 |
| [#208](https://github.com/eduardo152030/mailerblend-platform-infra/issues/208) Implement qualification, meeting and outcome operations | #177 | P1 | UPDATE ACCEPTANCE CRITERIA + DEPENDENCIES | #229, #228 |
| [#209](https://github.com/eduardo152030/mailerblend-platform-infra/issues/209) Enable governed LinkedIn configuration writes | #177 | P2 | UPDATE SCOPE + DEPENDENCIES | #202, #239 |
| [#210](https://github.com/eduardo152030/mailerblend-platform-infra/issues/210) Make dashboards distinguish proposals, manual reports and verified events | #177 | P2 | UPDATE ACCEPTANCE CRITERIA | #195, #203 |
| [#211](https://github.com/eduardo152030/mailerblend-platform-infra/issues/211) Publish authorized enrichment contracts and retire browser route contracts | #178 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA | #192 |
| [#212](https://github.com/eduardo152030/mailerblend-platform-infra/issues/212) Add durable idempotent research and enrichment jobs | #178 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA + DEPENDENCIES | #211 |
| [#213](https://github.com/eduardo152030/mailerblend-platform-infra/issues/213) Add synthetic normalization and enrichment contract tests | #178 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA | #211 |
| [#214](https://github.com/eduardo152030/mailerblend-platform-infra/issues/214) Bound enrichment batches, timeouts and external API cost | #178 | P1 | KEEP AS IS | #211 |
| [#215](https://github.com/eduardo152030/mailerblend-platform-infra/issues/215) Minimize and purge legacy browser sessions and evidence | #178 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA | #190 |
| [#216](https://github.com/eduardo152030/mailerblend-platform-infra/issues/216) Harden browser isolation and readiness semantics | #178 | P2 | SUPERSEDED — PENDING PO REVIEW | — |
| [#217](https://github.com/eduardo152030/mailerblend-platform-infra/issues/217) Version sanitized n8n workflow definitions and reconciliation | #179 | P1 | UPDATE ACCEPTANCE CRITERIA | #192 |
| [#218](https://github.com/eduardo152030/mailerblend-platform-infra/issues/218) Replace invitation workflow with human-assistance orchestration | #179 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA + DEPENDENCIES | #217, #201, #203, #231 |
| [#219](https://github.com/eduardo152030/mailerblend-platform-infra/issues/219) Preserve source, pack and research context through orchestration | #179 | P1 | UPDATE ACCEPTANCE CRITERIA + DEPENDENCIES | #218, #198, #225, #239 |
| [#220](https://github.com/eduardo152030/mailerblend-platform-infra/issues/220) Remove automatic dispatch and orchestrate manual action recording | #179 | P0 | UPDATE SCOPE + ACCEPTANCE CRITERIA | #218, #201, #203, #231 |
| [#221](https://github.com/eduardo152030/mailerblend-platform-infra/issues/221) Apply authorized API quotas and human follow-up cooldowns | #179 | P2 | UPDATE SCOPE + ACCEPTANCE CRITERIA + PRIORITY + DEPENDENCIES | #218, #227, #214 |
| [#222](https://github.com/eduardo152030/mailerblend-platform-infra/issues/222) Add safe retry, error handling and recovery to workflows | #179 | P1 | UPDATE ACCEPTANCE CRITERIA | #218, #212 |
| [#223](https://github.com/eduardo152030/mailerblend-platform-infra/issues/223) Add mocked orchestration contract and recovery tests | #179 | P1 | UPDATE ACCEPTANCE CRITERIA | #219, #220, #221, #213 |
| [#224](https://github.com/eduardo152030/mailerblend-platform-infra/issues/224) Migrate workflow imports to the authenticated service contract | #179 | P1 | KEEP AS IS | #218, #199 |
| [#225](https://github.com/eduardo152030/mailerblend-platform-infra/issues/225) Reconcile retained commercial packs with current Sistenovo offering | #180 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA | #190 |
| [#226](https://github.com/eduardo152030/mailerblend-platform-infra/issues/226) Govern Sistenovo templates for manual commercial outreach | #180 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA + DEPENDENCIES | #225, #239 |
| [#227](https://github.com/eduardo152030/mailerblend-platform-infra/issues/227) Implement qualification and manual conversation lifecycle | #180 | P1 | UPDATE SCOPE + ACCEPTANCE CRITERIA | #200, #225 |
| [#228](https://github.com/eduardo152030/mailerblend-platform-infra/issues/228) Integrate Cal.com meetings with verified idempotent callbacks | #180 | P1 | KEEP AS IS | #227 |
| [#229](https://github.com/eduardo152030/mailerblend-platform-infra/issues/229) Implement atomic CRM opportunity conversion | #180 | P1 | KEEP AS IS | #227 |
| [#230](https://github.com/eduardo152030/mailerblend-platform-infra/issues/230) Restrict CT620 exposure and authenticate remaining enrichment APIs | #181 | P0 | UPDATE SCOPE + ACCEPTANCE CRITERIA | — |
| [#231](https://github.com/eduardo152030/mailerblend-platform-infra/issues/231) Enforce manual-only outreach and remove prohibited automation | #181 | P0 | UPDATE SCOPE + ACCEPTANCE CRITERIA | — |
| [#232](https://github.com/eduardo152030/mailerblend-platform-infra/issues/232) Build synthetic E2E for manual-only commercial journeys | #181 | P1 | UPDATE ACCEPTANCE CRITERIA + DEPENDENCIES | #223, #65, #228, #229, #240 |
| [#233](https://github.com/eduardo152030/mailerblend-platform-infra/issues/233) Implement privacy, retention and outreach suppression controls | #181 | P1 | UPDATE ACCEPTANCE CRITERIA | #190, #215 |
| [#234](https://github.com/eduardo152030/mailerblend-platform-infra/issues/234) Validate isolated QA and controlled production release | #181 | P1 | UPDATE ACCEPTANCE CRITERIA | #232, #193, #194, #235 |
| [#235](https://github.com/eduardo152030/mailerblend-platform-infra/issues/235) Prove manual-only authorization and zero automated outreach | #181 | P0 | UPDATE ACCEPTANCE CRITERIA + DEPENDENCIES | #230, #224, #201, #203, #238 |
| [#238](https://github.com/eduardo152030/mailerblend-platform-infra/issues/238) Retire linkedin-worker browser automation and preserve authorized enrichment | #178 | P0 | NEW — PO reconciliation | #218, #230, #215 |
| [#239](https://github.com/eduardo152030/mailerblend-platform-infra/issues/239) Implement versioned Sistenovo commercial configuration with legacy provenance | #180 | P1 | NEW — PO reconciliation | #192, #190 |
| [#240](https://github.com/eduardo152030/mailerblend-platform-infra/issues/240) Qualify CT637 or an isolated alternative for LSS QA | #181 | P1 | NEW — PO reconciliation | #192 |

## Native dependency graph

```mermaid
flowchart TD
  R173["Root #173"]
  R173 --> E174["Epic #174"]
  R173 --> E175["Epic #175"]
  R173 --> E176["Epic #176"]
  R173 --> E177["Epic #177"]
  R173 --> E178["Epic #178"]
  R173 --> E179["Epic #179"]
  R173 --> E180["Epic #180"]
  R173 --> E181["Epic #181"]
  I192["#192"] --> I31["#31"]
  I204["#204"] --> I65["#65"]
  I205["#205"] --> I65["#65"]
  I206["#206"] --> I65["#65"]
  I207["#207"] --> I65["#65"]
  I208["#208"] --> I65["#65"]
  I209["#209"] --> I65["#65"]
  E174 --> I190["#190"]
  E175 --> I191["#191"]
  E175 --> I192["#192"]
  E175 --> I193["#193"]
  I192["#192"] --> I194["#194"]
  I203["#203"] --> I194["#194"]
  E176 --> I195["#195"]
  E176 --> I196["#196"]
  I225["#225"] --> I197["#197"]
  I239["#239"] --> I197["#197"]
  I225["#225"] --> I198["#198"]
  I239["#239"] --> I198["#198"]
  I195["#195"] --> I199["#199"]
  E176 --> I200["#200"]
  I196["#196"] --> I201["#201"]
  E176 --> I202["#202"]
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
  I203["#203"] --> I207["#207"]
  I229["#229"] --> I208["#208"]
  I228["#228"] --> I208["#208"]
  I202["#202"] --> I209["#209"]
  I239["#239"] --> I209["#209"]
  I195["#195"] --> I210["#210"]
  I203["#203"] --> I210["#210"]
  I192["#192"] --> I211["#211"]
  I211["#211"] --> I212["#212"]
  I211["#211"] --> I213["#213"]
  I211["#211"] --> I214["#214"]
  I190["#190"] --> I215["#215"]
  E178 --> I216["#216"]
  I192["#192"] --> I217["#217"]
  I217["#217"] --> I218["#218"]
  I201["#201"] --> I218["#218"]
  I203["#203"] --> I218["#218"]
  I231["#231"] --> I218["#218"]
  I218["#218"] --> I219["#219"]
  I198["#198"] --> I219["#219"]
  I225["#225"] --> I219["#219"]
  I239["#239"] --> I219["#219"]
  I218["#218"] --> I220["#220"]
  I201["#201"] --> I220["#220"]
  I203["#203"] --> I220["#220"]
  I231["#231"] --> I220["#220"]
  I218["#218"] --> I221["#221"]
  I227["#227"] --> I221["#221"]
  I214["#214"] --> I221["#221"]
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
  I239["#239"] --> I226["#226"]
  I200["#200"] --> I227["#227"]
  I225["#225"] --> I227["#227"]
  I227["#227"] --> I228["#228"]
  I227["#227"] --> I229["#229"]
  E181 --> I230["#230"]
  E181 --> I231["#231"]
  I223["#223"] --> I232["#232"]
  I65["#65"] --> I232["#232"]
  I228["#228"] --> I232["#232"]
  I229["#229"] --> I232["#232"]
  I240["#240"] --> I232["#232"]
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
  I238["#238"] --> I235["#235"]
  I218["#218"] --> I238["#238"]
  I230["#230"] --> I238["#238"]
  I215["#215"] --> I238["#238"]
  I192["#192"] --> I239["#239"]
  I190["#190"] --> I239["#239"]
  I192["#192"] --> I240["#240"]
```

## Critical path

`#196 → #201 → #203 → #218 → #220 → #223 → #232 → #234`; parallel `#192 → #240`, `#190+#192 → #239 → #197/#198`, and `#238 → #235`. See IMPLEMENTATION-WAVES.md for exact PR/QA/rollback gates.
