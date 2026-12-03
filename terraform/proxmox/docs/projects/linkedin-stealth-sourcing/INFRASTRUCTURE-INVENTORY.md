# Infrastructure inventory

> **PO reconciliation:** live inventory remains AS-IS. Target CT620 is authorized
> company enrichment only; linkedin-worker is disabled/retired through #230/#231/#238,
> not hardened for prohibited outreach. Backup objectives are daily, RPO 24h,
> RTO 4h and retention 30 days (ADR-004). CT637 is a conditional QA candidate
> requiring #240 isolation/capacity/credential qualification (ADR-005).

**Observed:** 2026-12-03T09:37Z through strict `ssh pve` and read-only `pct exec`.
**Git baseline:** `c0a2f46d2a3779c3a243ccdfcbad56360af5b717`.

## Three-CT reconciliation

| CT | Declared | Live VERIFIED | Drift / readiness |
|---|---|---|---|
| 618 `infra-composable-crm` | `192.168.1.118`, 2 CPU, 6144 MiB, 50G, swap 1229; tags include `Parte_LinkedIn_Stealth_Sourcing` | Running; resources match; privileged LXC | React UI and API healthy. No Budibase container, but legacy files/tags remain (#31). |
| 619 `infra-pulpo` | `192.168.1.119`, 2 CPU, 2048 MiB, **16G**; `parte_linkedin_stealth_sourcing` | Running; 2 CPU/2048 MiB/**10G**/512 swap; privileged LXC | Disk drift #191. n8n 2.8.3 uses mutable `latest`; PostgreSQL container-only. |
| 620 `infra-excraper` | `192.168.1.120`, 2 CPU, 2048 MiB, **20G**; same project tag | Running; 2 CPU/2048 MiB/**10G**/512 swap; privileged LXC | Disk drift #191. Worker ports publish on all interfaces; business auth absent. |

All three Proxmox `net0` interfaces use `vmbr0`, firewall flag 1 and their expected
/24 address. Firewall flag presence does not prove effective allowlists.

## Live workloads

| CT | Workload/image | Ports and health | Source/deployment evidence |
|---|---|---|---|
| 618 | `crm-api`, `infra-composable-crm/crm-api:sistenovo-consent-v2` | LAN 18088→8080, healthy; `/health` 200, `/openapi.json` 200 | Image revision `18a66c0d…`; running lead router SHA256 `5a9d7ac8…`, equal to Git. Host `/opt` copy differs and is stale. |
| 618 | `crm-ui-release-crm-ui-1`, `crm-ui:sistenovo-l4` | LAN 18089→8080, healthy | React 18.3/Vite 5.4 in source. |
| 618 | `supabase-db`, `postgres:16-alpine` | LAN 5432, healthy | 14 LinkedIn tables; read-only metadata verified. |
| 618 | `crm-auth-auth-1`, GoTrue v2.197.0; notifications; node exporter; cAdvisor | Auth 18090; exporters 9100/8085 | Auth and observability dependencies. |
| 619 | `infra-pulpo-n8n-1`, `n8nio/n8n:latest`, label version 2.8.3 | LAN 15678→5678; `/healthz` 200; `/rest/workflows` anonymous 401 | Image ID `53004142…`; no Git workflow exports. |
| 619 | PostgreSQL 16, node exporter, cAdvisor | DB no host port; 9100/8085 | 11 workflows, zero executions. |
| 620 | Playwright `v1.41.0-jammy` | `0.0.0.0:3000`; health 200 | `linkedin-worker.js` SHA256 `786657b0…`, absent from Git. Docker privileged=false but host IPC and browser `--no-sandbox`. |
| 620 | `python:3.11-slim` | `0.0.0.0:3001`; health 200 | Signals source and Compose SHA256 match Git. Dependencies install at startup. |
| 620 | `redis:7-alpine` | container-only 6379; healthy | No worker code references Redis. Anonymous Docker volume exists, but no job/idempotency protocol. |

Mounts: Node source `/opt/infra-excraper/linkedin`; screenshots
`/data/screenshots`; sessions `/data/linkedin_sessions`. Search can save full
HTML. These are sensitive stores, not generic logs (#215/#233).

## Indirect dependency inventory

- **VERIFIED:** CT109 `infra-nucleoedge` terminates/proxies
  `infra-svc01.mailerblend.com`; workflows use that CRM base.
- **VERIFIED:** CT610 Prometheus/Blackbox/cAdvisor/node-exporter configurations
  cover CRM and CT620 health. n8n application health/workflow SLO coverage was
  not found (#194).
- **VERIFIED:** GoTrue and CRM `contactos`/`oportunidades` are internal dependencies.
- **VERIFIED:** LinkedIn, Google Places, Google PageSpeed and Telegram credential
  references are external dependencies. No external business call was made.
- **UNKNOWN:** Cal.com account/event integration; only database fields exist.
- **DOCUMENTED BUT NOT REVERIFIED:** historical EVA Telegram reminders; its
  workflow is inactive and outside the three core CT application identities.

## Configuration, CI and secrets

Compose uses env files; only variable names were read. Names include CRM DSN/auth
and import-token settings, n8n DB/encryption settings, LinkedIn credentials,
CRM base/key and Google keys. Values were not printed. `latest`, startup package
installation and missing Node source are reproducibility gaps (#192). CI
`crm-security.yml` scans CRM secrets and forbids production API URLs in UI source;
no n8n/worker contract CI was found.

## Backup and recovery

`pvesh get /cluster/backup` returned enabled jobs only for CT630 and CT631. Thus
scheduled PVE coverage for CT618/619/620 is **VERIFIED absent**. CT618 has manual
recovery documentation and dumps; this does not prove current restorability.
Equivalent n8n/session/evidence recovery evidence was not found. Issue #193 owns
RPO/RTO, off-host encrypted backups and isolated restoration.

## Commands and scope limits

Representative commands: `pct config 618|619|620`, `pct status`,
`docker ps --format`, selected `docker inspect`, LAN `/health[z]` and OpenAPI
curls, SHA256 comparisons and read-only PostgreSQL metadata queries. No
`docker exec`, Terraform plan/apply, package installation, container restart or
production file creation was used. Public exposure and real provider reachability
remain **UNKNOWN**, not failures.
