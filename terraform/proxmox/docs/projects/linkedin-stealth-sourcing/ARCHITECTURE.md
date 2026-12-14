# Architecture

> **AS-IS vs TO-BE:** the deployed component graph and audit findings are AS-IS
> observations. The former approval-gated automatic-invite sequence is superseded.
> The binding TO-BE is [ADR-003](adr/LSS-ADR-003-HUMAN-OUTREACH.md): authorized-source
> discovery, selection, invitation drafts, attended Chromium/Playwright outreach
> (10 requests/day shared across packs), post-acceptance research/messages,
> user-reported activity and internal reminders only.

**Status:** VERIFIED source/live reconciliation on 2026-12-03; business flow is not accepted.
**Baseline:** `c0a2f46d2a3779c3a243ccdfcbad56360af5b717`.

## Deployed component graph

```mermaid
flowchart LR
  Operator[Human operator] -->|HTTPS + GoTrue JWT| Proxy[CT109 reverse proxy]
  Proxy --> UI[CT618 React/Vite CRM UI]
  Proxy --> API[CT618 FastAPI CRM API]
  UI -->|same-origin authenticated API| API
  API --> PG[(CT618 PostgreSQL 16)]
  Auth[CT618 GoTrue] --> API
  N8N[CT619 n8n 2.8.3] --> NPG[(CT619 PostgreSQL 16)]
  N8N -->|CRM HTTP credentials, contract mismatch pending| API
  N8N -->|HTTP LAN| LW[CT620 linkedin-worker]
  N8N -->|HTTP LAN| SW[CT620 signals-worker]
  LW --> Browser[Persistent Playwright session]
  LW --> Evidence[Screenshots and HTML]
  SW --> Places[Google Places]
  SW --> PageSpeed[Google PageSpeed]
  Redis[(CT620 Redis)] -. configured but unused by inspected workers .- LW
  API --> Contacts[CRM contacts/opportunities]
  Cal[Cal.com: missing] -. required integration .- API
  Mon[CT610 Prometheus/Alertmanager] -->|health/exporters| API
  Mon --> LW
  Mon --> SW
```

## Approved TO-BE business architecture

```mermaid
sequenceDiagram
  participant S as Authorized source / manual import
  participant C as CRM API + PostgreSQL
  participant W as CT620 authorized enrichment
  participant N as n8n internal orchestration
  participant H as Human operator
  participant L as LinkedIn (attended Chromium/Playwright)
  participant M as Cal.com / CRM opportunity

  S->>C: Normalize + deduplicate + idempotent import with provenance
  C-->>N: Durable lead ID + invitation template (no research yet)
  N->>C: Prepare invitation draft (max 10/day shared across packs)
  C-->>H: Review and approve exact invitation draft
  H->>C: Approve exact content → AWAITING_MANUAL_ACTION
  C-->>H: Abrir perfil + Copiar → Conectar → Añadir nota → Enviar
  H->>L: Attended Chromium/Playwright send supervised by operator
  H->>C: Report action USER_REPORTED / UNVERIFIED
  H->>C: Confirm valid acceptance (ACCEPTED)
  C-->>N: RESEARCH_REQUIRED unlocked only after acceptance
  N->>W: Bounded authorized enrichment job
  W-->>C: Evidence + source/freshness, partial failure recoverable
  C->>C: Versioned pack classification + explainable score
  N->>C: Post-acceptance message draft + rationale
  H->>C: Record reply and qualification with provenance
  H->>M: Schedule meeting / create qualified opportunity
  M-->>C: Verified Cal.com event and actual opportunity/outcome
```

CT620 `linkedin-worker` is not required in this architecture. n8n schedules
discovery, selection, invitation drafts, post-acceptance research and internal
reminders, never unattended external LinkedIn outreach. Initial persistence
precedes post-acceptance enrichment for recoverability; see
[PRODUCT-REQUIREMENTS.md](PRODUCT-REQUIREMENTS.md).

## Historical proposed architecture (superseded)

```mermaid
sequenceDiagram
  participant N as n8n canonical workflow
  participant W as Discovery/enrichment workers
  participant C as CRM API/PostgreSQL
  participant H as Human operator
  participant P as Approved external provider
  participant M as Cal.com/CRM conversion

  N->>W: Side-effect-controlled discovery request
  W-->>N: Synthetic/verified provider result + context
  N->>C: Idempotent import {pack, query, segment}
  C-->>H: Explainable score, research and draft proposal
  H->>C: Approve exact action/content version
  C-->>N: Signed/authenticated approval receipt
  N->>W: Dispatch with action idempotency key + approval
  W->>P: Separately authorized compliant action
  P-->>W: Actual result/evidence
  W-->>C: Verified or unknown outcome, never assumed success
  C-->>H: Conversation and qualification queue
  H->>M: Authorized meeting/opportunity conversion
  M-->>C: Idempotent event/opportunity references
```

The second diagram is the **target contract**, not observed behavior. The live
canonical workflow skips the human approval/receipt steps.

## Responsibilities and trust boundaries

| Component | Current responsibility | Boundary finding |
|---|---|---|
| CT618 API | Source-of-truth access and CRM mutations | GoTrue project roles are enforced when auth is enabled; anonymous live request returned 401. Service import has a separate token. |
| CT618 UI | Human read-only LinkedIn screens | Dedicated components contain read calls only; write helpers remain in the shared API library. |
| CT619 n8n | Scheduling/orchestration | All workflows inactive. Definitions/credentials are live-only; no Git exports. |
| CT620 Node | Browser login/search/invite/check | No auth middleware or approval verification. Privileged external-action boundary is exposed to reachable LAN clients. |
| CT620 Flask | Places/PageSpeed/web signals | No auth; external API cost and batch bounds need enforcement. |
| PostgreSQL/Redis | Persistence | CRM constraints are real; Redis is not referenced by worker code and is not a durable job protocol. |
| CT109/CT610 | Proxy/monitoring | Indirect dependencies. Public exposure of CT620 was not established. |

## Product domains and identity

Historical KB seed file `services/infra-composable-crm/database-schemas/11_linkedin_knowledge_base.sql`
defines GUARDIAN (operational continuity), MOTOR (integration/efficiency and
external CTO support) and FORTALEZA (critical infrastructure/security/virtual
CTO), including ICPs, pains, prices, disqualifiers and search queries. These are
**DOCUMENTED BUT NOT REVERIFIED** as current offerings. The current Product
Owner mission does not itself approve those prices or templates.

`Nucleo_tecnologico` remains in CRM authorization/expense constants while the
active UI release is Sistenovo-branded. No evidence authorizes silently changing
domains, templates or customer records. Issues #190 and #225 govern this decision.

## Data domains

Core lead/attempt/approval/conversation/outcome tables are supplemented by KB,
query pool/history/generator configuration, segments, templates, activity, rate
limits and cooldowns. `contacto_id` and `oportunidad_id` provide CRM links, but
the current outcome write path does not create opportunities.

## Reconciliation limits

No external LinkedIn request was made, so browser selectors, session validity,
actual invite delivery and acceptance are **UNKNOWN**. Health probes establish
only process responses. No public network scan or destructive recovery test was
performed; backup-job absence is verified, restoration capability remains
**UNVERIFIED** until #193 completes.
