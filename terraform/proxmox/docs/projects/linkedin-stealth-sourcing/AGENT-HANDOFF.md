# Agent handoff

> **Read first:** approved target = Sistenovo + retained pack codes + authorized-source
> discovery/drafts + attended Chromium/Playwright outreach (10/day shared cap; research and
> messages after acceptance) + RPO24/RTO4/30-day daily backups + isolated QA.
> Five ADRs and PRODUCT-REQUIREMENTS.md supersede every automatic-dispatch proposal.
> GitHub reconciliation includes #238/#239/#240; #216 is superseded-pending-PO-review.
> No decision closes an implementation issue or authorizes deployment.

**Audit baseline:** `c0a2f46d2a3779c3a243ccdfcbad56360af5b717`
**Branch/worktree:** `docs/linkedin-stealth-sourcing-audit` at
`/home/jainer/work/mailerblend-platform-infra-linkedin-stealth-audit`
**Root:** #173. Start with [README.md](README.md), [GITHUB-BACKLOG.md](GITHUB-BACKLOG.md)
and the issue you are assigned. Do not implement merely from this handoff.

## Evidence hierarchy

1. Current production/source observations dated 2026-12-03 are VERIFIED.
2. SQL seeds, NOTES, PR #54/#66 and issue history describe implementation or
   historical releases; they do not prove present business behavior.
3. Target diagrams/test plans are proposals, not executed evidence.
4. Preserve UNKNOWN/BLOCKED states; never upgrade them without new evidence.

The original checkout remains on `main` at `86b15e4b…`, behind origin, with an
unrelated modified `terraform/proxmox/.clineignore`. Do not reset/stash/edit it.

## High-value verified facts

- CT618/619/620 run at .118/.119/.120; CT619/620 disks are 10G, not YAML 16/20G.
- CRM running lead source SHA256 `5a9d7ac8…` equals Git; host `/opt` copy is stale.
- Fourteen LinkedIn tables; 67 NEW leads; 67 completed-invite attempts; zero
  invite timestamps, approvals, conversations or outcomes. Two leads have null pack.
- Fixed scores exactly 50/60/70 by pack; zero for two unclassified leads.
- Eleven n8n workflows; all inactive, seven archived, zero executions. Historical
  canonical 42-node `1lbacmAUQ2Hne7Fc` lacks `Current Query` referenced by logging.
- CT620 routes include `/search/people` and `/job/invite`, not `/job/search`.
  Health 200 only proves process response. Workers have no business-route auth.
- React 18.3/Vite 5.4 is current UI; no Budibase container is running. Legacy
  artifacts and open #31 remain relevant.
- Scheduled PVE backups enumerate CT630/631 only; no scheduled core-LSS jobs.

## Safe reproduction commands

Use repository root paths explicitly. Examples (read-only):

```bash
# Source and exact references
cd /home/jainer/work/mailerblend-platform-infra-linkedin-stealth-audit/terraform/proxmox
nl -ba services/infra-composable-crm/api/app/routers/v1/linkedin_leads.py | sed -n '46,235p'
nl -ba services/infra-composable-crm/api/app/routers/v1/linkedin_approvals.py | sed -n '175,268p'
rg -n 'app\.(get|post)|checkRateLimit' /tmp/lss-linkedin-worker.js  # if temp evidence still exists

# Strict production access; no interactive session
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$HOME/.ssh/known_hosts \
  -o BatchMode=yes pve "pct status 618; pct status 619; pct status 620"
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$HOME/.ssh/known_hosts \
  -o BatchMode=yes pve "pct exec 620 -- docker ps --format '{{.Names}}|{{.Image}}|{{.Status}}'"

# Side-effect-free probe with full strict options
ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$HOME/.ssh/known_hosts \
  -o BatchMode=yes pve "pct exec 620 -- curl -sS --max-time 5 http://127.0.0.1:3000/health"
```

Health may bind only to LAN in CT618/619; use the observed LAN address, not an
assumption that loopback works. Do not probe business POSTs.

The audit streamed a temporary Python standard-library PostgreSQL reader through
`pct exec 618/619 -- python3 -`. It used SCRAM, `BEGIN TRANSACTION READ ONLY`,
and selected only schema, workflow control metadata and aggregate counts. It did
not print passwords. Do not recreate that approach unless necessary; prefer an
approved read-only DB role/client. `docker exec`, interactive shells in production,
package installation, file creation and Terraform apply remain prohibited.

## GitHub continuation

- Functional Epics: #174–#181; original implementation issues #190–#235 plus
  reused #31/#65; new #238 browser retirement, #239 commercial config and #240 QA.
- Reconciliation: 10 unchanged, 37 updated, #216 superseded-pending-PO-review;
  51 open total and 50 active required. #221 is now P2, not an invitation-budget P0.
- Native root/Epic and Epic/issue relationships were created through
  `/issues/{number}/sub_issues`; verify before relying on them.
- Dependencies are explicit `Depends on #…` references in bodies and in
  [GITHUB-BACKLOG.md](GITHUB-BACKLOG.md). Do not introduce cycles.
- GitHub is the task authority. Update issue status/evidence; update these docs
  only to reconcile verified results, not to create a second backlog.

## Forbidden during follow-up audit

No real LinkedIn login/search/invite/message, n8n activation/execution, database
write/migration, restart/recreation, deployment, Terraform apply, secret/session
export or production cleanup. Legacy `LinkedIn_Stealth_Sourcing_test_all_state_*`
scripts were inspected and not run: they POST/PATCH/DELETE configured targets.

## Definition of next-agent success

Select one issue, confirm its dependencies and environment authorization, create
its own worktree/plan/PR, implement only its scope and attach current-run tests.
Production acceptance requires production evidence and owner approval. A local
file, health 200, merged code or mocked E2E alone is not production DONE.
