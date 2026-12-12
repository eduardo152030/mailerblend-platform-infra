# Agent Workstream Coordination & Merge Governance — Execution Plan (#392)

- **Epic:** [#392](https://github.com/eduardo152030/mailerblend-platform-infra/issues/392)
- **Phase A discovery:** [#393](https://github.com/eduardo152030/mailerblend-platform-infra/issues/393)
- **Independent review:** [#393 comment 7646987696](https://github.com/eduardo152030/mailerblend-platform-infra/issues/393#issuecomment-7646987696) — APPROVED WITH CONDITIONS
- **Implementer:** MCA (local Qwen4-35B-A3B UD-IQ4_XS, Thinking OFF)
- **Supervisor:** Kimi (Technical Supervisor)
- **Independent reviewer:** Codex
- **Starting base SHA (`origin/main`):** `861d919dc8e657c3452151d3befa54d69fd94a03`
- **Phase A branch:** `docs/issue-393-capability-matrix`
- **Phase A worktree:** `/home/jainer/work/mailerblend-platform-infra-governance-393`

## Scope and Product Owner decisions

- Prevent avoidable concurrent engineering conflicts, duplicate implementation, stale branches, unsafe integration, and silent removal of previously merged changes.
- Native GitHub branch protection on `main` is explicitly accepted as absent. Do not modify GitHub settings or make native merge queue a prerequisite. Residual direct Git/GitHub bypass risk must be documented; no repository-wide mandatory enforcement claim is allowed.
- Portable active-run continuity (L3) remains gated by #311 / T06-P. Ordinary page checkpoints and single-use handoffs must not be represented as portable active-run certification.
- Do not implement Agent Memory Center (#338) or Engineering Intelligence (#344) frontends.

## Supervision protocol (Rule 20)

1. One bounded MCA work package at a time; no overlapping local inference sessions.
2. Provide exact file paths and line ranges; forbid recursive repository dumps and full log reads.
3. MCA appends incremental findings directly to `evidence/AGENT-WORKSTREAM-CAPABILITY-MATRIX.md` and commits only when requested by the supervisor.
4. Monitor with `services/infra-agent-memory/bin/wait-mca.sh <task-id> --run-dir <run-dir>`. Exit 0 is not engineering acceptance; inspect the diff and evidence after each run.

## Work packages

- [ ] Phase A (#393): A1 identity/ownership · A2 managed runs/leases · A3 atomic claims/replay · A4 checkpoints/handoffs · A5 worktrees/hooks · A6 GitHub/merge governance · A7 historical regressions (#391/#388/#382/#366) · A8 capability matrix + ADR reconciliation
- [ ] Phase B: #396 canonical rule → #395 ownership → #394 scope overlap → #398 reservations/fencing → #404 worktree lifecycle → #403 recovery
- [ ] Phase C: #401 pre-PR sync → #397 coordinated PR integration → #402 post-merge reconciliation
- [ ] Phase D: #400 multi-runtime enforcement → #399 authenticated telemetry
- [ ] Phase E: #406 synthetic + real-agent acceptance → #405 documentation, rollout/rollback, Rule 16 publication, independent Codex review

## EVA completion reporting intent

<!-- AGENT_NOTIFICATIONS_INTENT_BEGIN -->
{
  "requested": true,
  "events": [
    "TASK_COMPLETED",
    "TASK_FAILED",
    "TASK_BLOCKED"
  ],
  "detail": "summary",
  "periodic": false,
  "acceptance_required": true,
  "current_agent": "kimi",
  "status": "IN_PROGRESS",
  "task_id": "epic-392-workstream-governance",
  "project": "platform-infra",
  "work_status": "IN_PROGRESS",
  "notification_status": "PENDING"
}
<!-- AGENT_NOTIFICATIONS_INTENT_END -->

## MCA run log

| Work package | Run ID | Exit | Outcome | Commercial wait re-invocations |
|---|---|---|---|---|
| A1 — Identity & ownership | `20261212T071357Z-2978c8a11b60` | 0 (22 ms detection) | A1 section appended to capability matrix; verified same-user key limitation and scope resolver | 4 foreground windows + 1 detached monitor |
| A2 — Managed runs, leases, heartbeat & expiry | `20261212T071726Z-496c674587fc` | 0 (1,884 ms detection) | A2 section appended; CT640 HTTP router live (404 probe), 27 MCP tools lack run APIs, Rule 20 launcher lacks lease bridge | 1 detached monitor + 17 foreground windows |
| A3 — Atomic claims, replay & recovery | `20261212T072958Z-5ee6378b0a78` | 0 (32 ms detection) | A3 section appended; single-tx claim/expiry, idempotent finish, HMAC spool scoped to memory events only | 1 detached monitor + 4 foreground windows |
| A4 — Checkpoints & handoffs | `20261212T073300Z-d5ec0af39132` | 0 (32 ms detection) | A4 section appended; page checkpoints lack CAS, explicit handoffs only, L3 gated by T06-P | 1 detached monitor + 10 foreground windows |
| A5 — Git worktrees & hooks | `20261212T073829Z-f621257fb48d` | 0 (34 ms detection) | A5 section appended; Rule 03 prose-only, PreToolUse hook advisory & worktree-unaware | 1 detached monitor + 5 foreground windows |
| A6 — GitHub & merge governance | `20261212T074047Z-7d6f58258407` | 0 (27 ms detection) | A6 section appended; PR SHA fields persist post-merge, no native main protection, 8 CI workflows lack semantic checks | 1 detached monitor + 5 foreground windows |
| A7 — Historical regressions | `20261212T074342Z-133266161f82` | 0 (30 ms detection) | A7 section appended; #391/#366 clean-merge stale risk, #388/#382 conflict-takeover risk, fixtures mapped for #401/#406 | 1 detached monitor + 17 foreground windows |
| A8 — Matrix reconciliation & ADR | `20261212T075432Z-aebc5dd8380d` | 0 (31 ms detection) | A8 label reconciliation + `AGENT-WORKSTREAM-COORDINATION-ADR.md` (D1–D7, T01–T20/S1–S6, rollout gates) | 1 detached monitor + 9 foreground windows |
