# API and end-to-end contract matrix

> **Historical contracts vs approved target:** worker routes and business calls
> below are AS-IS observations. PO-DECISION-03 prohibits their use for automated
> LinkedIn research/outreach. Target contracts are defined in
> [PRODUCT-REQUIREMENTS.md](PRODUCT-REQUIREMENTS.md): durable import before
> enrichment, draft approval → AWAITING_MANUAL_ACTION, human copy/profile action,
> then USER_REPORTED/UNVERIFIED activity. No automatic dispatch or outreach retry.

**Verification:** Git/running CRM OpenAPI and deployed worker source, 2026-12-03. Business endpoints were not invoked; deployed does not mean working.

## Worker routes (VERIFIED deployed source)

| Method/path | Request/response summary | Auth and side effects | State |
|---|---|---|---|
| GET `:3000/health` | status/service/port/session path/credential-presence | none; information exposure | observed 200; readiness incomplete |
| POST `:3000/login` | credentials/session behavior; JSON result/screenshots | none; real LinkedIn login | deployed, not called |
| GET `:3000/search/people` | usage response | none | implemented |
| POST `:3000/search/people` | `{query, limit, geo_urn?}` → `{ok, query, results[], count}` | IP memory limiter; browser search/HTML/screenshots | deployed, not called |
| POST `:3000/job/invite` | lead URL/message identifiers; browser result | no auth, approval or global limiter; external invite | deployed, not called |
| POST `:3000/job/check-connection` | `{linkedin_url, lead_id}` | none; browser read | deployed, not called |
| GET/POST `:3000/job/search` | absent | GET probe returned 404 | **broken historical contract** |
| GET `:3001/health` | service/version/provider capability booleans | none | observed 200 |
| POST `:3001/enrich` | company/site/pack → Places/PageSpeed/web signals | no auth; paid/external requests | deployed, not called |
| POST `:3001/enrich/places` | company/location/pack → Places and score boost | no auth; external requests | deployed, not called |
| POST `:3001/enrich/batch` | company list → item results | no auth/global cost budget | deployed, not called |

Signals uses per-request timeouts (Places/web 10s, PageSpeed 30s); Node browser
operations use 15–60s waits. Schemas are implicit, job keys/durable retry are
absent and workers do not reference Redis. See #211–#216.

## Business flow contract matrix

| Step | Producer → consumer | Method/endpoint | Persistent record / idempotency | Failure/retry | Verification |
|---|---|---|---|---|---|
| Discovery query | n8n → CRM KB | GET `/knowledge-base/context/{pack}`; optional GET `/queries/{pack}` | KB; latter writes history by default | no workflow retry/error policy | implemented; execution unverified; GET defect |
| People discovery | n8n → Node | POST `/search/people` | results only; no job key | timeout 500; no durable recovery | deployed, working unknown |
| Legacy discovery | archived n8n → Node | POST `/job/search` | none | 404 | **broken** |
| Enrichment | n8n → Flask | POST `/enrich/places` (also `/enrich`, `/enrich/batch`) | lead PATCH later; no request key | partial external failure; unbounded batch policy | deployed, unverified |
| Pack/segment | n8n context → import | expressions and `/context/{pack}` | lead pack/segment | cross-node reference defects | structural; canonical logging broken |
| Scoring | CRM internal | `_calculate_lead_score` | score/breakdown | deterministic placeholder | **defective semantics verified** |
| CRM import | n8n → CRM | POST `/v1/linkedin-sourcing/leads/import` | lead + false attempt; exact URL unique; no batch key | per-item catch, non-atomic | deployed; integrity broken |
| Service import | service → CRM | POST `/leads/import/service` | same logic | token 401 fail closed | OpenAPI deployed; consumer migration unverified |
| Human review | CRM → React | GET leads/snapshot/attempts/KB/templates/etc. | none expected | UI load errors | current components read-only |
| Draft approval | UI/n8n → CRM | POST `/approvals`, `/{id}/approve`, `/{id}/reject` | approval; approve also false SENT conversation | multi-write non-atomic | unsafe; no live approvals |
| Authorized invite | n8n → Node | POST `/job/invite` | no approval receipt/action key | browser errors; blind replay risk | approval missing; never called |
| Verified result | Node → n8n → CRM | response then PATCH lead/activity/stats | timestamps/activity/counters | crash splits updates; no proof contract | unverified/insufficient |
| Connection check | client → Node | POST `/job/check-connection` | no durable proof | browser timeout | deployed, unverified |
| Conversation | CRM API | POST/GET `/conversations`, lead snapshot | conversation; no event key | arbitrary SENT accepted | implemented; zero live rows |
| Qualification | human → CRM | lead PATCH + conversation fields | status/intent/next action | unconstrained transitions | partial |
| Meeting | UI/API → Cal.com | **no implementation found** | only calendar fields | none | **missing** #228 |
| Outcome | human → CRM | POST/GET `/outcomes` | outcome/calendar strings | no external verification | storage implemented; zero rows |
| Opportunity | outcome → CRM | no conversion endpoint found | nullable FK only | no atomic/saga behavior | **missing** #229 |

## CRM authentication and schemas

`main.py:60-106` attaches project access to LinkedIn routers. With
`CRM_AUTH_ENABLED=1`, bearer JWT requires `linkedin_sourcing` viewer for reads or
editor/admin for writes. Live anonymous `/leads` returned 401. If that setting is
off, project checks bypass; production returned 401, so anonymous open access was
not observed. `/import/service` compares `X-LinkedIn-Import-Token` using
constant-time comparison and fails closed if expected/token is missing.

Pydantic write models use permissive optional strings/dictionaries rather than
complete domain schemas. FastAPI OpenAPI enumerates routes, but workers lack
versioned equivalents. Human actor fields (`approved_by`, `sent_by`,
`recorded_by`) are payload text rather than derived JWT identity. This is an
integrity defect, not proof of public exploitation.

## Required retry and verification policy

Reads may retry only within explicit side-effect-free contracts. Mutations need
idempotency keys and transactional or recoverable-saga state. External dispatch
must carry an approval receipt and action key; timeout after dispatch becomes
`UNKNOWN/RECONCILE`, never blind retry or success. Provider evidence must remain
separate from proposals and human notes. Issues #203, #212, #220–#223 and #235
own these gates.

## Verification commands

Read-only examples: LAN curl of CRM `/openapi.json` and anonymous `/leads`;
`grep`/numbered source reads of deployed worker routes; GET `/job/search` only,
which returned 404 without a provider call. No POST business route was probed.
