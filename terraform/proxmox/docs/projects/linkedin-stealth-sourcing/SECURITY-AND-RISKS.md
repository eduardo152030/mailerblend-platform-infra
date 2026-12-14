# Security and operational risks

> **Approved control, not implemented evidence:** PO-DECISION-03 (amended 2026-12-14)
> prohibits unattended/background LinkedIn outreach, unauthorized browser research,
> anti-detection and external-outreach retries. Only attended Chromium/Playwright
> execution from approved CRM drafts is allowed, capped at 10 requests/day shared
> across GUARDIAN, MOTOR and FORTALEZA (an internal commercial decision, not a
> LinkedIn limit), with research and messages gated on valid acceptance. AS-IS risks
> below remain open until #230/#231/#238 and dependent gates pass. CT620 retains
> authorized enrichment only; n8n retains discovery/draft/post-acceptance research
> and reminder orchestration. See ADR-003.

**Assessment date:** 2026-12-03. Severity reflects production readiness, not a
claim that exploitation occurred. No secret values or personal lead rows were read.

| Priority / status | Finding and impact | Remediation / issue |
|---|---|---|
| P0 VERIFIED | **Misleading commercial ledger:** 67 import-generated completed invites with zero invite timestamps; approvals also create unsent SENT messages. Metrics, budgets and human decisions can be poisoned. | #195, #196, #203; preserve/reconcile history, never infer sends |
| P0 VERIFIED | **No human-action enforcement:** canonical n8n directly invites; worker does not validate approval. Schedule/manual replay could cause unauthorized outreach if activated. | #201, #206, #220, #235; keep inactive and fail closed |
| P0 VERIFIED | **Unauthenticated worker capabilities:** LAN-published login/search/invite/check/enrichment routes have no service auth. Reachable clients could trigger browser actions or paid APIs. | #230 plus network allowlists; public exposure remains UNKNOWN |
| P0 VERIFIED | **Budget/cooldown not enforced:** rate-status response has no conditional branch; in-memory/delays cannot prevent concurrent/replay overrun. | #203/#221; atomic reservations tied to action keys |
| P0 VERIFIED | **Stealth/platform risk:** browser disables automation-controlled features and simulates human delays. No approved compliance decision exists. | #231; remove/disable evasion and select permitted source/manual/API path |
| P1 VERIFIED | **Actor spoofing and partial transactions:** approved_by/sent_by are payload strings; approval and import write sequences are non-atomic. | #199/#201/#203; JWT subjects, transactions/sagas, audit events |
| P1 VERIFIED | **Duplicate external actions:** no durable action/job idempotency; crash after invite before CRM update can lead to replay. | #203/#212/#222; unknown/reconcile state, no blind retry |
| P1 VERIFIED | **Sensitive session/evidence:** persistent browser profile, screenshots and full search HTML on host mounts; no LSS retention policy. | #215/#233; minimization, redaction, encryption, retention and suppression |
| P1 VERIFIED | **Recovery gap:** no scheduled PVE jobs for the three CTs; no current isolated n8n/worker restore evidence. | #193/#234; encrypted off-host backups and restore/rollback drills |
| P1 VERIFIED | **Supply/reproducibility:** mutable n8n latest, startup npm/pip installs and production-only Node source. | #192; immutable reviewed builds and provenance |
| P1 VERIFIED | **Commercial identity/privacy decisions:** historical packs/templates coexist with Sistenovo branding and Nucleo_tecnologico constants. Silent migration could target wrong audience/identity. | #190/#225/#226/#233 |
| P2 VERIFIED | **Containment/readiness:** privileged LXCs; browser host IPC/no-sandbox; health exposes path/credential presence but not dependencies. | #216; sandbox, capabilities, resource and health contracts |
| P2 VERIFIED | **Observability:** process health exists, but no verified workflow/approval/delivery SLO and no execution history. | #194/#210; semantic, redacted telemetry |

## Access control and exposure

CRM bearer authentication and project roles are implemented and an anonymous
request returned 401. This is positive evidence, not complete authorization
acceptance. Viewer/editor/admin and service-token negative cases still require
  #235. Service tokens must never substitute for a human approval.

CT620 exposure is verified at container/LAN bind level. No public scanner, firewall
change or external request was used, so Internet reachability is **UNKNOWN**.
The reverse proxy dependency is CT109; worker routes were not shown to be
published there. Do not convert “unknown public exposure” into either “public”
or “safe”.

## Secrets and workload isolation

Only env variable names and credential names were collected. No `.env` values,
session cookies, token payloads or Terraform state were printed. Existing open
issue #36 concerns broader CRM credential rotation; it remains a related security
dependency and was not closed or declared complete by this audit.

Docker containers are not privileged, but the three LXCs are privileged and the
browser uses host IPC/no-sandbox. Worker session and HTML evidence increase the
impact of a container or host compromise. Backups must apply equivalent secrecy.

## Privacy, compliance and abuse prevention

The system stores professional profiles, message content and behavioral timing.
Purpose/minimization, retention, deletion/export, lawful outreach, suppression
and provider terms need explicit owner approval. Suppression must survive import,
retry, restore and cross-channel conversion. Random delays and rate limits are
not compliance mechanisms and must not be used to evade platform controls.

## Operational halt conditions

Keep all n8n workflows and external dispatch disabled until at minimum #195,
  #196, #201, #203, #220, #221, #230, #231 and #235 pass. Halt on any unexpected
provider call, approval bypass, duplicate action, unexplained ledger drift,
secret/session exposure, budget overrun or failed backup/rollback gate.

## What was not tested

No real login/search/invite/message, workflow activation, production mutation,
exploit attempt, public scan or restore was performed. Actual LinkedIn session
validity, provider behavior and receipt of external communications are UNKNOWN.
These limitations do not weaken source/data findings; they prevent operational
claims beyond the collected evidence.
