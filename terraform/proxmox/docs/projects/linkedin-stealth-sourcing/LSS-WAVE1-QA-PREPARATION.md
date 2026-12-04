# Wave 1 early QA preparation — #192/#240

No CT637 or persistent infrastructure was modified. Current Wave 1 evidence uses only
local disposable PostgreSQL and network namespaces.

## Existing evidence and dependency

- #240 is natively blocked by #192; keep that graph. Do not make #240 depend on Wave 1
  acceptance because QA must validate those same changes.
- Prior read-only CT637 observation: unprivileged, 3 CPU/3072 MiB/15G, 8.9G free,
  existing synthetic Sistenovo CRM/PostgreSQL/GoTrue/Mailpit/private ingress workloads.
- This does not prove headroom for additional n8n/PostgreSQL/signals workloads or
  CAP_NET_ADMIN/Docker-NAT behavior. Capacity and project isolation must be measured.

## Minimum actionable sequence

| Step | Owner | Required evidence |
|---|---|---|
| 1 | #192 | Immutable CRM/UI/signals/n8n artifacts, lockfiles, source provenance and no supported browser artifact |
| 2 | #240 | CT637 per-project DB/network/volume/identity inventory and measured CPU/RAM/disk headroom, or documented disposable alternative |
| 3 | #240 | Separate synthetic credentials, no production data, default-deny production/provider egress and mock Places/PageSpeed/Cal.com/LinkedIn boundaries |
| 4 | #240 | Additive QA-only Compose overlay with no public ports, no n8n schedules and browser profile absent; preserve existing QA workloads |
| 5 | Wave 1 QA | Empty PostgreSQL schema + migration 28; run 13 focused CRM tests and API integration with approval/report/correction/concurrency cases |
| 6 | Wave 1 QA | CT619-like client with enrichment token succeeds; unauthorized clients fail before providers; default Compose cannot invoke browser routes |
| 7 | #230 validation | Docker-capable disposable environment proves DNAT/DOCKER-USER/Proxmox/LXC/IPv4/IPv6 behavior and rollback; namespace simulation alone insufficient |
| 8 | #240 | Repeat deployment/tests, verify no cross-project writes, capture logs without payloads, cleanup only LSS resources and rehearse restoration |

## Migration and rollback QA

Run forward/repeat/interrupted/unexpected-schema cases, then pre-write rollback/reapply.
After any synthetic approval/report, verify full rollback refuses and forward recovery
preserves activity. Never test destructive rollback on production or shared QA data.

## Entry/exit and rollback

Entry requires reviewed combined PR #244+#245 candidate and immutable artifacts. Exit
requires current-run integrated results, zero production calls, reproducible rebuild,
cleanup/rollback evidence and independent review. If CT637 lacks capacity or isolation,
stop and document alternative requirements rather than provisioning automatically.
