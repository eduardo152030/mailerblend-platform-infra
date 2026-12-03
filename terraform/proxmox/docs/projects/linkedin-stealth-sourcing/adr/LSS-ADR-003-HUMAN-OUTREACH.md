# LSS-ADR-003 — AI-Assisted Research with Human-Controlled Outreach

- **Status:** APPROVED and binding; target implementation pending.
- **Decision date:** 2026-12-03.
- **Product Owner approval:** PO-DECISION-03, issue #231.

## Context

The AS-IS worker exposes browser login/search/invite/check routes, persistent
sessions, anti-detection flags and screenshots. Historical n8n invokes invite
directly. These capabilities conflict with the approved product: an intelligent
prospecting assistant, not an autonomous LinkedIn outreach bot.

## Decision

AI may research from authorized sources, enrich, classify, score and prepare
editable drafts. A human reviews, approves, copies text, opens the profile and
performs all LinkedIn outreach manually. Draft approval never means delivery.
Manual reports use `evidence_source=USER_REPORTED` and
`verification_status=UNVERIFIED`; independent provider verification requires a
separate authorized mechanism. Automated LinkedIn outreach, scraping not explicitly
authorized, anti-detection and external-outreach retries are prohibited.

Persist a normalized lead before enrichment for recoverability. Draft, action,
relationship, qualification, meeting and outcome states are separate dimensions
backed by an append-only event ledger; do not blindly extend the legacy lead enum.

### Capability disposition

| Capability | Disposition |
|---|---|
| `/login`, `/job/invite`, browser messaging | DISABLE, then REMOVE from supported target |
| `/search/people` and browser scraping | DISABLE; REPLACE WITH AUTHORIZED SOURCE or human import |
| `/job/check-connection` | REMOVE; use user-reported acceptance or future authorized verification |
| Browser sessions/HTML/screenshots | DISABLE; minimize/protect then remove unnecessary historical data |
| Anti-detection flags/account-restriction bypass | REMOVE; never replace with another evasion |
| Invitation scheduling/retries | REMOVE; n8n may schedule internal research and reminders only |
| CT620 signals-worker | KEEP/REFACTOR with contracts, auth, quotas and permitted sources |
| CT620 linkedin-worker | NOT REQUIRED in target; retain stopped only for reversible transition, then REMOVE |
| n8n | KEEP/REFACTOR for research, enrichment, drafts, persistence and reminders; no LinkedIn outreach |

## Alternatives considered

- **Approval-gated automatic invite:** rejected explicitly by the PO.
- **Stealth automation with lower budgets:** rejected; limits do not make it permitted.
- **Fully manual research and data entry:** rejected as unnecessarily limited; authorized AI research remains valuable.

## Consequences

The historical canonical workflow cannot become production by adding one gate.
It must be replaced at the boundary. CT620 retains company enrichment only.
No automatic invite budget is needed; API quotas and follow-up cooldowns remain.

## Security and privacy implications

Remove privileged browser attack surface and unnecessary sessions. Human actions
require JWT actor attribution. User reports are not provider proof. Production
workflows must be technically incapable of calling prohibited routes.

## Affected GitHub issues

  #195/#196, #200/#201/#203, #206/#207/#210, #211–#223, #230/#231/#235 and **#238**
(browser-worker retirement). #216 is proposed superseded by #238.

## Implementation requirements

- Disable prohibited paths before workflow replacement; preserve rollback artifacts.
- Provide profile links and copy-approved-text operations in the human workspace.
- Store actor, timestamps, lead/action/approval references, evidence and verification.
- Record manual sent/accepted/replied reports without promoting verification status.
- Restrict n8n to authorized internal/provider endpoints with strict test spies.

## Acceptance criteria

- [ ] Supported production workflows make zero automatic LinkedIn invitations/messages.
- [ ] Approved drafts enter AWAITING_MANUAL_ACTION, never SENT.
- [ ] Manual reports remain visibly USER_REPORTED/UNVERIFIED.
- [ ] Prohibited routes are unreachable or absent and anti-detection is removed.
- [ ] Research/reminder retries never produce external LinkedIn actions.
- [ ] CT620 enrichment remains functional under isolated tests.
