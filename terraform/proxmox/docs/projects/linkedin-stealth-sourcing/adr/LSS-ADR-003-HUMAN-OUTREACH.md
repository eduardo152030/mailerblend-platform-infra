# LSS-ADR-003 — AI-Assisted Research with Attended Browser Outreach

- **Status:** APPROVED and binding; amended 2026-12-14; target implementation pending.
- **Decision date:** 2026-12-03; commercial outreach amendment 2026-12-14.
- **Product Owner approval:** PO-DECISION-03, issue #231; outreach policy update on PR #429 / issue #416.

## Context

The AS-IS worker exposes browser login/search/invite/check routes, persistent
sessions, anti-detection flags and screenshots. Historical n8n invokes invite
directly. On 2026-12-14 the Product Owner refined the commercial outreach policy:
Sistenovo keeps human review, approval and supervision, while allowing an
attended Chromium/Playwright browser integration to execute the Connect/Send
clicks from the CRM workspace under a strict internal daily budget.

## Decision

We respect and adhere to LinkedIn's policies. Anti-detection/stealth flags,
CAPTCHA or restriction evasion, unauthorized scraping, background/unattended
outreach and external-outreach retries remain prohibited.

The workflow automates discovery through authorized sources (CRM contacts with
GDPR and marketing consent, or authorized manual import), selection and
deduplication of relevant professionals, and invitation preparation. We avoid
duplicates, irrelevant contacts and unwanted communications.

Sistenovo sets an **internal commercial cap of 10 connection requests per day
and 50 per week, Monday through Friday (Europe/Madrid)**, shared across GUARDIAN, MOTOR and FORTALEZA (`DAILY_INVITES_GLOBAL=10`).
This limit of 10 requests is an internal commercial decision, not an official
LinkedIn limit and not an authorization to automate LinkedIn's platform.

Initial connection notes using the approved A/B/C templates are **pre-approved by
commercial policy** (PO decision 2026-12-14, PR #430); no per-lead human approval
is required before sending. Post-acceptance commercial messages still require
human review and approval. Outreach executes through the Playwright runner
(`attended_send.py --queue --confirm-send`) in a visible browser session
authenticated personally by the operator: open profile → **More → Connect →
Add a note → Send**, verify the real **Pending** state and update the CRM
automatically. Draft approval never means
delivery. Recorded reports use `evidence_source=USER_REPORTED` and
`verification_status=UNVERIFIED` unless a separately authorized verification
mechanism proves delivery.

We only contact professionals with subsequent messages after they have accepted
our connection request (`ACCEPTED` or `REPLIED`). Complete commercial research
and external enrichment start only after a valid acceptance.

Persist a normalized lead before post-acceptance enrichment for recoverability.
Draft, action, relationship, qualification, meeting and outcome states are
separate dimensions backed by an append-only event ledger; do not blindly extend
the legacy lead enum.

### Capability disposition

| Capability | Disposition |
|---|---|
| Playwright Connect/Send from pre-approved A/B/C draft | ALLOW in visible operator-authenticated browser (no anti-detection flags), exact template digest check, 10/day and 50/week weekday-only shared cap, and verified Pending receipt |
| `/login`, `/job/invite`, background/headless browser messaging | DISABLE, then REMOVE from supported target |
| `/search/people` and unauthorized browser scraping | DISABLE; REPLACE WITH AUTHORIZED SOURCE or human import |
| `/job/check-connection` | REMOVE; use user-reported acceptance or future authorized verification |
| Browser sessions/HTML/screenshots | DISABLE; minimize/protect then remove unnecessary historical data |
| Anti-detection flags/account-restriction bypass | REMOVE; never replace with another evasion |
| Invitation scheduling/retries | REMOVE; n8n may schedule internal research and reminders only |
| CT620 signals-worker | KEEP/REFACTOR with contracts, auth, quotas and permitted sources, gated after valid acceptance |
| CT620 linkedin-worker | NOT REQUIRED in target; retain stopped only for reversible transition, then REMOVE |
| n8n | KEEP/REFACTOR for discovery, selection, invitation drafts, post-acceptance research and reminders |

## Alternatives considered

- **Approval-gated unattended automatic invite:** rejected explicitly by the PO.
- **Stealth automation with lower budgets:** rejected; limits do not make it permitted.
- **Strictly manual browser clicks without attended integration:** superseded on
  2026-12-14 by the attended Chromium/Playwright flow, keeping human approval.
- **Fully manual research and data entry:** rejected as unnecessarily limited; authorized AI research remains valuable.

## Consequences

The historical canonical workflow cannot become production by adding one gate.
It must be replaced at the boundary. The shared 10/day cap is enforced in CRM
(`linkedin_rate_limits`) and checked by n8n before proposing invitations.
Complete commercial research runs only after valid acceptance. CT620 retains
company enrichment only.

## Security and privacy implications

Remove privileged background browser attack surface and unnecessary sessions.
Human approvals and reports require JWT actor attribution. User reports are not
provider proof. Production workflows must be technically incapable of calling
prohibited background routes or exceeding the shared internal cap.

## Affected GitHub issues

  #195/#196, #200/#201/#203, #206/#207/#210, #211–#223, #230/#231/#235 and **#238**
(browser-worker retirement). #216 is proposed superseded by #238. Outreach policy
amendment tracked in #416 / PR #429.

## Implementation requirements

- Disable prohibited background paths before workflow replacement; preserve rollback artifacts.
- Provide profile links (**Abrir perfil**) and copy-approved-text (**Copiar**) operations in the human workspace for the attended Chromium/Playwright flow (**Conectar → Añadir nota → Enviar**).
- Enforce `DAILY_INVITES_GLOBAL=10` shared across GUARDIAN, MOTOR and FORTALEZA.
- Store actor, timestamps, lead/action/approval references, evidence and verification.
- Record sent/accepted/replied reports without promoting verification status.
- Restrict n8n to authorized internal/provider endpoints with strict test spies.

## Acceptance criteria

- [ ] Zero unattended/background LinkedIn invitations or messages; only attended Chromium/Playwright execution from approved CRM drafts.
- [ ] Daily connection requests never exceed 10 in total across GUARDIAN, MOTOR and FORTALEZA.
- [ ] Approved drafts enter AWAITING_MANUAL_ACTION, never SENT.
- [ ] User reports remain visibly USER_REPORTED/UNVERIFIED.
- [ ] Prohibited routes are unreachable or absent and anti-detection is removed.
- [ ] Complete commercial research and subsequent messages require valid acceptance.
- [ ] Research/reminder retries never produce external LinkedIn actions.
- [ ] CT620 enrichment remains functional under isolated tests.
