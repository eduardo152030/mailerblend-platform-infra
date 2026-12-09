# CT614 Decommissioning Implementation Plan

**Issue:** #320
**Branch:** ops/ct614-decommission
**Starting SHA:** 9bfd781eda19e9742d24c33899c84286d4dda0f0
**Date:** 2026-12-04
**Author:** Mac Coding Agent (MCA); completion by Kimi/Cline
**Worktree:** `/home/jainer/work/mailerblend-platform-infra-ct614-decommission`
**PR:** #321
**Current status:** LOCAL IMPLEMENTATION COMPLETE; independent review and production gates pending
**Production runbook:** `docs/runbooks/CT614-DECOMMISSION.md`

## Notification contract

```yaml
telegram_notifications:
  requested: true
  events: [TASK_COMPLETED, TASK_FAILED, TASK_BLOCKED]
  detail: full_result
  periodic: false
  acceptance_required: true
  stop_condition: one DELIVERED terminal review/implementation result
```

The previous independent review covered only `57a47ae1`. This session modifies the
branch and cannot independently approve its own resulting SHA.

## Objective

Permanently remove the obsolete monitoring rules and targets associated with CT614 (infra-nucleoedge-sgtm_preview-1), an obsolete sGTM service generating critical production alerts. Decommission CT614 following official infrastructure documentation, remove obsolete infrastructure configuration and dependencies, ensure that the retired service no longer generates alerts, and preserve all unrelated services and monitoring rules.

## Scope

### In Scope
- Remove Terraform service definition for CT614 (`inventory/services/infra-nucleoedge.yml`)
- Remove Docker Compose configuration for sGTM services (`services/infra-nucleoedge/compose/docker-compose.yml`)
- Remove monitoring targets from Prometheus configuration:
  - `services/infra-prom/config/targets/node-exporter.json` (CT614 entry)
  - `services/infra-prom/config/targets/cadvisor.json` (CT614 entry)
  - `services/infra-prom/config/targets/blackbox.json` (nucleo-collect-blackbox and nucleo-collect-local-client entries)
- Remove alert rules referencing CT614 containers (`services/infra-prom/config/rules/container-availability.yml`)
- Archive or mark service directory as decommissioned (`services/infra-nucleoedge/`)
- Update documentation to reflect decommissioning status
- Generate diff artifact for review

### Out of Scope
- Production decommissioning (requires separate authorization)
- DNS record changes (edge.nucleotecnologico.es)
- Firewall rule modifications
- Backup schedule changes
- Grafana dashboard updates (unless directly referencing CT614)

## Implementation Steps

### Step 1: Remove Terraform Service Definition
**File:** `inventory/services/infra-nucleoedge.yml`
**Action:** Delete the file
**Verification:** Ensure no other files reference this service definition

### Step 2: Remove Docker Compose Configuration
**File:** `services/infra-nucleoedge/compose/docker-compose.yml`
**Action:** Delete the file
**Verification:** Ensure no other files reference this compose configuration

### Step 3: Remove Monitoring Targets
**Files:**
- `services/infra-prom/config/targets/node-exporter.json`
- `services/infra-prom/config/targets/cadvisor.json`
- `services/infra-prom/config/targets/blackbox.json`

**Action:** Remove CT614 entries from each file
**Verification:** Ensure JSON remains valid and no other services are affected

### Step 4: Remove Alert Rules
**File:** `services/infra-prom/config/rules/container-availability.yml`
**Action:** Remove the two `app:container:expected` records for CT614 (infra-nucleoedge-sgtm-1 and infra-nucleoedge-sgtm_preview-1)
**Verification:** Ensure YAML remains valid and no other services are affected

### Step 5: Archive Service Directory
**Directory:** `services/infra-nucleoedge/`
**Action:** Move to archive location or mark as decommissioned in documentation
**Verification:** Ensure historical documentation is preserved

### Step 6: Update Documentation
**Files:**
- `docs/inventory/LXC-INVENTORY.md` (update CT614 status)
- `docs/inventory/614-LXC-INVENTORY.md` (mark as decommissioned)
- `docs/roadmap/CURRENT-STATUS.md` (add decommissioning note)

**Action:** Update documentation to reflect decommissioning status
**Verification:** Ensure documentation is accurate and complete

### Step 7: Generate Diff Artifact
**Location:** `reasoning-content/Diff/`
**Action:** Generate diff file with timestamp naming per `.clinerules/10-review-diff-artifact.md`
**Verification:** Ensure diff artifact is complete and readable

### Step 8: Create PR and Request Review
**Action:** Create PR with issue link, request independent review from Kimi_Moonshot AI
**Verification:** Ensure PR is properly linked to issue #320

## Acceptance Criteria

- [x] All CT614 references removed from Terraform active inventory
- [x] Monitoring targets for CT614 removed from Prometheus configuration
- [x] Alert rules referencing CT614 containers removed while preserving CT615
- [x] Service documentation archived or marked as decommissioned
- [x] Documentation updated to reflect decommissioning status
- [x] Diff artifact generated and reviewed for the initial implementation
- [ ] PR created with independent review by Kimi_Moonshot AI
- [ ] Production decommissioning completed (after approval)
- [ ] Telegram notifications sent for implementation and production changes

## Testing Strategy

### Pre-Implementation Tests
1. Verify current state of CT614 in Terraform state
2. Confirm monitoring targets are active
3. Document current alert rules

### Post-Implementation Tests
1. Run `terraform plan` to verify removal (do NOT run `terraform apply`)
2. Validate JSON/YAML syntax of modified files
3. Verify no other services are affected
4. Generate diff artifact for review

### Independent validation results
- Inventory generator/freshness: PASS; inventory tests 27/27 PASS.
- Blackbox: 17 requests, no duplicates; catalog tests 7/7 PASS.
- CT615 recovery: 10/10 PASS; CT614 recovery is explicitly refused.
- CT614-specific safety tests: 5/5 PASS; Bash syntax: PASS.
- Terraform validate: PASS. Directed plan with strict PVE CA and current state:
  `0 to add, 0 to change, 1 to destroy`, only `svc["infra-nucleoedge"]`; not applied.
- Promtool v3.12.0 and full monitoring suite results are recorded in the final PR evidence.
  Pre-existing base failures are distinguished from CT614 regressions.
- No production deployment, backup creation, restore rehearsal, merge or destroy has been performed.

## Rollback Strategy

Follow `docs/runbooks/CT614-DECOMMISSION.md`. A Git revert restores declarations only;
it does not recover a destroyed LXC or service data. Before any destruction, a new full
vzdump, matching PVE/operator SHA-256 copies and the stopped/network-isolated CT90614
restore rehearsal are mandatory. Minimum retention is 30 days with a 4-hour RTO objective.
The runbook defines the responsible operator, rollback triggers, CT109/Prometheus recovery
and post-destruction LXC restoration. D044 and all historical evidence remain preserved.

## Dependencies

- GitHub issue #320 (created)
- Worktree `ops/ct614-decommission` (created)
- Independent review by Kimi_Moonshot AI (required before production changes)

## Notes

- This plan covers implementation only; production decommissioning requires separate authorization
- All changes must be declarative and versioned per `.clinerules/08-iac-only.md`
- Follow strict Git workflow per `.clinerules/03-git-workflow.md`
- Generate diff artifact per `.clinerules/10-review-diff-artifact.md`
