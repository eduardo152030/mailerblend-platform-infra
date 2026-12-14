# Product requirements — approved decisions and target flow

**Date:** 2026-12-03. **Status:** principles approved; commercial detail and implementation pending.
Historical observations remain in the original audit documents.

## Approved mission

> LinkedIn Stealth Sourcing helps Sistenovo identify, research, qualify and convert relevant B2B commercial opportunities through AI-assisted intelligence, explainable scoring, contextual message preparation and human-supervised attended outreach.
>
> AI researches and proposes. Humans review, approve and supervise commercial outreach through the attended Chromium/Playwright browser integration.

This is a decision-support assistant, not an autonomous LinkedIn bot. The original
mission remains historical context.

### Outreach policy (amended 2026-12-14)

- We respect and adhere to LinkedIn's policies; anti-detection, unauthorized scraping and unattended/background outreach remain prohibited.
- The workflow automates discovery via authorized sources (consented CRM contacts or authorized manual import), selection/deduplication of relevant professionals, and invitation preparation.
- Internal commercial cap: **10 connection requests per day in total**, shared across GUARDIAN, MOTOR and FORTALEZA (`DAILY_INVITES_GLOBAL=10`). This is an internal commercial decision, not an official LinkedIn limit and not an authorization to automate LinkedIn's platform.
- Attended outreach from the CRM lead card via Chromium/Playwright: **Abrir perfil → Copiar → pegar en LinkedIn → Conectar → Añadir nota → Enviar**.
- Subsequent messages are sent only to professionals who accepted the connection request; complete commercial research starts only after valid acceptance.
- Duplicates, irrelevant contacts and unwanted communications are excluded.

## Commercial source boundary

The detailed source is `services/infra-composable-crm/database-schemas/11_linkedin_populate_knowledge_base.sql`,
explicitly “Núcleo Tecnológico”. Sistenovo sources found cover CRM, attribution,
brand and QA, not a current pack catalog. Details below are **historical hypotheses
requiring reconciliation**, not approved prices, guarantees, services or ICP rules.

### GUARDIAN

- **Proposition/services:** historically proactive operational IT, updates,
  onboarding, issue resolution and equipment monitoring; development, large projects
  and unlimited on-site support were excluded historically.
- **ICP/industries/company:** historically local/simple digital professional services,
  clinics, training centers and academies; small operating businesses without internal IT.
  Size/revenue thresholds are not current-approved.
- **Decision roles:** Founder, CEO, Director or owner with low technical involvement.
- **Pains/positive signals:** disruptions, chaotic onboarding, late updates and
  uncertain asset/security state; authorized hiring/growth or continuity evidence.
- **Negative/disqualifiers:** one-off reactive support, price-only buying or no
  operational ownership. Historical budget cutoffs require PO review.
- **Research depth:** BASIC, then MEDIUM for substantiated fit/need; no invasive collection.
- **Proposed weights:** company fit 30, operational need 25, role fit 15,
  corroborating signals 15, evidence quality/freshness 15.
- **Evidence:** normalized identity, authorized industry/size/location, role source,
  dated operational/growth evidence, freshness and conflicts.
- **Messaging:** Sistenovo-branded continuity/onboarding question; no unsupported SLA,
  price or outcome promise.
- **Conversion:** research → reviewed hypothesis → manual outreach → reported reply
  → discovery qualification → Cal.com → scoped opportunity/outcome.

### MOTOR

- **Proposition/services:** historically connect SaaS/tools, automate repetitive
  processes, improve performance, audit stack and prioritize technology. Whether it
  includes GUARDIAN requires current PO confirmation.
- **ICP/industries/company:** historically agencies/digital/service businesses with
  repetitive processes, growing toolsets and limited technical leadership.
- **Decision roles:** Founder, CEO, COO or general director with process ownership.
- **Pains/positive signals:** copied data, fragmented information, slow CRM,
  disconnected tools, chaotic growth; authorized expansion/tooling evidence.
- **Negative/disqualifiers:** one-off scripting-only request, no process owner or
  incompatible scope; historical contract/budget terms remain unapproved.
- **Research depth:** MEDIUM; DEEP only for proportional authorized stack/process evidence.
- **Proposed weights:** process/integration need 30, company fit 20, tooling/growth 20,
  role fit 15, evidence quality/freshness 15.
- **Evidence:** company/role identity, sourced process/tooling claims, growth/change
  evidence and an explicit integration hypothesis.
- **Messaging:** verified workflow-friction question; never imply private stack access.
- **Conversion:** research → process hypothesis → manual outreach → reported reply
  → process qualification → meeting → integration opportunity.

### FORTALEZA

- **Proposition/services:** historically critical infrastructure, continuity,
  security, scalability and technical leadership. Historical 24/7/SLA/security
  delivery claims are not current-approved.
- **ICP/industries/company:** historically industry, logistics, serious eCommerce
  and other IT-dependent operations with critical systems and limited leadership capacity.
- **Decision roles:** CEO, COO, general director or accountable/overloaded CTO.
- **Pains/positive signals:** outage cost, continuity/security concern, scaling risk
  and key-person dependency; authorized expansion/compliance/incident evidence.
- **Negative/disqualifiers:** no actual criticality/ownership or incompatible risk
  expectations; do not assume all startups are disqualified.
- **Research depth:** DEEP only when authorized/proportional; never security testing,
  vulnerability probing or unsupported incident inference.
- **Proposed weights:** criticality/continuity 30, security/risk need 25,
  company fit 15, role fit 15, evidence quality/freshness 15.
- **Evidence:** dated business-criticality source, role accountability, authorized
  public compliance/infrastructure signals and corroboration/conflicts.
- **Messaging:** evidence-grounded continuity/risk question; no fear claims, guarantees,
  SLA or unsupported incident reference.
- **Conversion:** research → risk hypothesis → manual outreach → reported reply
  → business-impact qualification → meeting → risk-scoped opportunity.

## Commercial information still required

For each pack the PO must supply/approve current included/excluded services,
industries/geographies, size/revenue thresholds if any, roles, positive/negative
signals, evidence sources, disqualification, research depth, final weights, pricing,
SLAs/guarantees, message claims and sales stages. These gaps do not block containment
or data-integrity work.

## Persistence and state architecture

Normalize and persist the lead **before enrichment**, after authorized import and
duplicate detection. This preserves source provenance and enables recoverable
enrichment without repeating imports or fabricating a score. Initial records carry
`research_status=RESEARCH_REQUIRED`; authoritative classification/scoring occurs
only after evidence is available. Enrichment jobs reference the durable lead ID
and their own idempotency key.

Do not place every conceptual state into the legacy `linkedin_leads.status` enum.
Use compatible bounded dimensions plus append-only events during migration:

| Dimension | Target states / semantics |
|---|---|
| Draft | PROPOSED → PENDING_REVIEW → APPROVED or REJECTED; edits supersede approval |
| Manual action | AWAITING_MANUAL_ACTION → USER_REPORTED_SENT; optional EXTERNALLY_VERIFIED_SENT only with authorized proof |
| Relationship | user/authorized evidence for ACCEPTED and REPLIED, each with provenance |
| Qualification | UNQUALIFIED → QUALIFIED or DISQUALIFIED with actor/rationale |
| Meeting | NONE → BOOKED/CANCELLED from verified Cal.com events |
| Commercial outcome | CONVERTED → CLOSED, linked to real opportunity and outcome history |

Every event stores authenticated actor, lead, action type, occurred/reported times,
evidence source, verification status and approval reference when applicable.
`USER_REPORTED` never becomes independent provider verification. Existing statuses
map explicitly during #200/#227; no blind enum additions or historical rewrite.

## Target end-to-end flow

| # | Stage / responsible component | Input → output and persistent record | Actor / authorization boundary | Verification and failure handling | Acceptance / issue |
|---|---|---|---|---|---|
| 1 | Authorized discovery or manual import — UI/import service | Authorized source/manual payload → normalized candidate + source provenance | Human editor or scoped import service; never LinkedIn browser automation | Reject unauthorized/malformed source; source retry uses import key | Only authorized/manual inputs; #199/#204/#224 |
| 2 | Company normalization — CRM API | Candidate → canonical company/name/domain/location fields | Same import actor; validated schema | Invalid/conflicting identity enters review; no silent merge | Stable normalized fixture; #199/#211 |
| 3 | Duplicate detection — CRM PostgreSQL | Canonical keys + import key → existing/new lead reference | Transactional service boundary | Concurrent replay returns same IDs; ambiguous company match enters review | Canonical variants/races pass; #199 |
| 4 | Company enrichment — CT620 signals + job store | Durable lead ID → authorized Places/PageSpeed/web signals + provenance | Scoped enrichment service; permitted providers only | Durable bounded internal retries, partial evidence and quota errors; no lead loss | Restart/quota/timeout tests; #211–#214/#230 |
| 5 | Pack classification — CRM qualification service | Evidence + pack config → pack/confidence/rationale or REVIEW | Service computes; editor may override with reason | Missing/conflict means unclassified; deterministic versioned result | No review-count shortcut/default; #198/#225 |
| 6 | Explainable scoring — CRM qualification service | Evidence + versioned weights → score/breakdown | Authoritative backend only; clients cannot set score | Missing/stale evidence explicit; same inputs/version reproduce result | Golden per-pack tests; #197/#225 |
| 7 | CRM persistence — PostgreSQL/API | Lead/evidence/classification/score versions → committed current state + history | Atomic service transaction with actor/import/job keys | Rollback or recoverable saga; no external-action attempt created | Import/enrichment writes no invite history; #195/#199/#203 |
| 8 | AI commercial proposal — authorized AI/n8n | Evidence, pack, Sistenovo template → draft + rationale | Service can propose only; no approval/dispatch permission | Missing variables block rendering; provider failure leaves retryable draft job | Sourced, editable, no invented claims; #218/#219/#226 |
| 9 | Human review/edit/approval — React CRM | Draft → final content version + approval/rejection | Authenticated human editor/admin; approval binds JWT subject and content hash | Edit/replay/stale version invalidates approval; decision atomic | Approved means manual-action ready only; #201/#206 |
| 10 | Attended commercial outreach — human + Chromium/Playwright | Approved text + LinkedIn profile link → Abrir perfil → Copiar → Conectar → Añadir nota → Enviar | Human approves exact content and supervises the attended browser session; max 10 invites/day shared across packs | No unattended send/retry; closing browser loses no CRM draft | Zero unattended sends; #206/#231/#238/#416 |
| 11 | User-reported action recording — CRM UI/API | Human report + occurred time → action event | JWT human; matching lead/approval required | Duplicate report idempotent; `USER_REPORTED/UNVERIFIED`, corrections append events | Never displayed as provider-verified; #203/#207 |
| 12 | Conversation management — CRM UI/API | Manual/authorized messages/replies → timeline + provenance | Editor records; service cannot fabricate SENT/RECEIVED | Manual notes and verified events separate; replay safe | Draft/report/provider evidence distinct; #196/#207 |
| 13 | Lead qualification — CRM/human | Conversation/evidence → QUALIFIED/DISQUALIFIED + next action | Human decision with role/rationale | Illegal transitions rejected; suppression blocks future proposals | State matrix and reminder tests; #200/#227/#233 |
| 14 | Follow-up reminders — n8n/CRM | Approved next-action date → internal reminder | Human-owned task; no message generation-to-send pipeline | Internal retry idempotent; cooldown changes reminder, not outreach | No external calls; #220/#221/#222 |
| 15 | Cal.com scheduling — CRM/Cal.com | Qualified lead/booking link → verified booking event | Human shares/schedules; signed Cal.com webhook is authorized integration | Signature/replay/outage/cancel/reschedule handled idempotently | Actual event ID only after verification; #228 |
| 16 | CRM opportunity creation — CRM transaction/saga | Qualified lead + meeting/evidence → contact/opportunity | Authorized human/service with conversion permission | Concurrency/replay/failure cannot duplicate or falsely mark CONVERTED | Atomic/saga recovery tests; #229 |
| 17 | Outcome tracking — CRM UI/PostgreSQL | Meeting/opportunity/human outcome → outcome history and CLOSED state | Human records with actor/rationale; actual references required | Reversal appends history; failed dependencies leave recoverable state | BOOKED/CONVERTED/CLOSED evidence truthful; #208/#210/#229 |

### Flow invariants

- Enrichment occurs after durable initial persistence; research results never justify
  automatic outreach.
- Draft approval, manual execution, user-reported action and external verification
  are different events and actors.
- n8n can automate authorized-source discovery, selection, invitation drafts,
  post-acceptance research/enrichment, qualification and reminders, never
  unattended LinkedIn invitations/messages or background browser interaction.
- Complete commercial research and subsequent messages start only after valid acceptance.
- Every failure before manual action leaves a recoverable proposal; every failure
  while recording a report is idempotent and never changes evidence provenance.
