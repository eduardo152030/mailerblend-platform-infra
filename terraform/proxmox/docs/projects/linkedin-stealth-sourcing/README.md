# LinkedIn Stealth Sourcing — audit

> **PO reconciliation 2026-12-03 / 2026-12-14:** the approved product is a Sistenovo AI-assisted
> research and commercial decision-support system with **human-supervised attended
> Chromium/Playwright outreach** (max 10 requests/day shared across packs; research and
> messages only after acceptance). AS-IS findings below remain historical evidence, not target design.
> See [Product Requirements](PRODUCT-REQUIREMENTS.md) and
> [ADR-003](adr/LSS-ADR-003-HUMAN-OUTREACH.md).

**Verification date:** 2026-12-03 (Europe/Madrid)
**Repository baseline:** `c0a2f46d2a3779c3a243ccdfcbad56360af5b717`
**Root Epic:** [#173](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173)
**Audit PR:** [#237](https://github.com/eduardo152030/mailerblend-platform-infra/pull/237)
**Status:** audit complete; implementation and production acceptance pending.

## Mission and scope

The approved mission is:

> LinkedIn Stealth Sourcing helps Sistenovo identify, research, qualify and convert relevant B2B commercial opportunities through AI-assisted intelligence, explainable scoring, contextual message preparation and human-supervised attended outreach.

The operating principle is **AI researches and proposes. Humans review, approve
and supervise attended commercial outreach.** The original research/qualification mission is
historical context; unattended LinkedIn invitations/messages and unauthorized
browser research are explicitly outside the target. Detailed requirements are in
[PRODUCT-REQUIREMENTS.md](PRODUCT-REQUIREMENTS.md).

This read-only audit covered CT618/619/620, indirect dependencies, CRM/API/UI,
14 live LinkedIn tables, 11 live n8n workflows and both CT620 workers. No login,
search, invitation, message, workflow execution, migration, deployment or
production write was performed. No secret values or lead records were exported.

## Status vocabulary

- **VERIFIED:** directly read from current source or production in this round.
- **DOCUMENTED BUT NOT REVERIFIED:** historical evidence not tested now.
- **INFERRED:** reasoned conclusion from evidence, explicitly not an observation.
- **BLOCKED:** an access or safety restriction prevented verification.
- **UNKNOWN:** insufficient evidence.

Implemented code, deployment, observed-working behavior and acceptance are
separate states. A health response is not business acceptance.

## Current verified implementation

| Area | Verified state | Production state |
|---|---|---|
| CRM | FastAPI routers for leads, attempts, approvals, conversations, outcomes, KB, templates, activity, limits and cooldowns | Running image's `linkedin_leads.py` hash matches Git; anonymous leads request returns 401 |
| UI | React 18.3 / Vite 5.4; dedicated LinkedIn read components | `crm-ui:sistenovo-l4` healthy; no running Budibase container |
| Database | 14 `linkedin_%` tables, PK/FK/check/index structures | 67 leads and attempts; zero approvals/conversations/outcomes |
| n8n | 11 definitions; canonical historical candidate `1lbacmAUQ2Hne7Fc` | All inactive, seven archived, zero execution rows |
| Workers | Node/Playwright and Flask routes inspected | Both health endpoints return 200 on LAN; business routes not invoked |

## Critical findings

1. **VERIFIED / P0:** ordinary import creates `INVITE / COMPLETED`. All 67 live
   leads are `NEW`, have no `invite_sent_at`, yet have one completed-invite
   attempt each. See [#195](https://github.com/eduardo152030/mailerblend-platform-infra/issues/195).
2. **VERIFIED / P0:** approving a draft creates a `SENT` conversation without a
   sender call. Actor identity is client-provided. See #196 and #201.
3. **VERIFIED / P0:** canonical n8n renders then directly calls `/job/invite`;
   no approval gate or enforced budget branch exists. See #220 and #221.
4. **VERIFIED / P0:** CT620 business routes lack worker authentication and ports
   bind to `0.0.0.0`. Public Internet exposure is **UNKNOWN**; LAN reachability
   is verified. See #230.
5. **VERIFIED / P1:** scores are fixed by pack; live distributions exactly match
   50/60/70, with two unclassified leads at zero. See #197 and #198.
6. **VERIFIED / P1:** Cal.com and opportunity creation are not implemented;
   calendar fields and an FK alone do not form an integration. See #228/#229.

## Documents

- [Product requirements and 17-stage target flow](PRODUCT-REQUIREMENTS.md)
- [Sistenovo identity and provenance inventory](SISTENOVO-IDENTITY-INVENTORY.md)
- [Five ADRs](adr/README.md), [issue reconciliation](BACKLOG-RECONCILIATION.md), [implementation waves](IMPLEMENTATION-WAVES.md), [independent PR review](PR237-INDEPENDENT-REVIEW.md)
- [Architecture](ARCHITECTURE.md) and [infrastructure inventory](INFRASTRUCTURE-INVENTORY.md)
- [Workflow audit](WORKFLOW-AUDIT.md), [API contracts](API-CONTRACT-MATRIX.md), [database audit](DATABASE-AUDIT.md)
- [Security and risks](SECURITY-AND-RISKS.md), [gap analysis](GAP-ANALYSIS.md)
- [Synthetic E2E plan](E2E-TEST-PLAN.md), [implementation roadmap](IMPLEMENTATION-ROADMAP.md)
- [GitHub backlog](GITHUB-BACKLOG.md), [production acceptance matrix](PRODUCTION-ACCEPTANCE-MATRIX.md)
- [Agent handoff](AGENT-HANDOFF.md), [executive status](EXECUTIVE-STATUS.md)

GitHub is authoritative for delivery. This documentation records audit evidence,
not a competing task backlog. No completion percentage is asserted.

## Evidence and safety

Representative commands were strict SSH read operations (`pct config`, `docker
ps/inspect`, `curl` health/OpenAPI), source/hash comparisons and read-only SQL
transactions returning metadata/aggregates. The temporary PostgreSQL reader used
SCRAM without printing credentials. Exact commands and limitations are in
[AGENT-HANDOFF.md](AGENT-HANDOFF.md). Legacy test scripts were inspected and not
run because they create, patch and delete records.
