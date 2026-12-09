# Native VS Code agent customizations for MCA

## Scope

- Base: synced `main` at `8abbfd9e` (PR #325, merged).
- Branch: `chore/vscode-agent-customizations`; initial local-only phase superseded by the Product Owner PR-lifecycle authorization below.
- Review repository governance, workflows, tests, MCP inventories and protected paths.
- Create five minimal Local-harness agents: planner, implementer, reviewer, Content Agent and Agent Notifier.
- Add on-demand skills, five pinned prompts, deterministic Local hooks and workspace-only settings.
- Keep ai-memory explicitly pending: synthetic placeholder configuration only, no production memory and no false readiness claim.
- Validate schemas, hooks and visible tests. Run at most one MCA smoke test and only if the Mac is confirmed idle.
- Do not modify existing governance, requirements, infrastructure, secrets, user-level configuration or the llama-server.

## Notification acceptance

Send only the requested terminal result (`TASK_COMPLETED`, `TASK_FAILED` or `TASK_BLOCKED`), with summary detail and no periodic updates. Confirm `DELIVERED`, not merely `QUEUED`. External test titles use `[TEST]`; no secrets or private content.

## Progress

- [x] Confirm merged PR #325 and create the local branch.
- [x] Read rules 16/17 and their operational runbooks.
- [x] Complete repository review and exact command discovery.
- [x] Implement the package and validation fixtures.
- [x] Run static and hook validation.
- [x] Assess and run the single MCA API role-chain smoke test after confirming the only Mac slot was idle.
- [x] Commit locally and report evidence and limitations.
- [x] Deliver the terminal Telegram notification and record its receipt.

## PR lifecycle continuation

Product Owner approved push, PR creation, independent review, fixes and merge without further approval unless a critical issue or material scope change arises. Accepted follow-ups: native VS Code live validation and synthetic ai-memory integration.

- [x] Push branch and create PR #326.
- [x] Complete initial independent MCA review and publish its report.
- [ ] Resolve findings and re-review any changed SHA.
- [ ] Verify checks and merge authorization; squash merge.
- [ ] Verify merged commit in `origin/main` and synchronize primary `main`.
- [ ] Send one `PR_MERGED` EVA/Telegram notification and confirm DELIVERED.

<!-- AGENT_NOTIFICATIONS_INTENT_BEGIN -->
{
  "requested": true,
  "events": [
    "PR_MERGED"
  ],
  "detail": "summary",
  "current_agent": "cline",
  "status": "IN_PROGRESS",
  "work_status": "IN_PROGRESS",
  "task_id": "vscode-agent-customizations-325",
  "project": "mailerblend-platform-infra",
  "periodic": false,
  "acceptance_required": true,
  "notification_status": "PENDING",
  "deliveries": [
    {
      "event": "TASK_COMPLETED",
      "occurrence_key": "b21455c9f4f9df39f9a34565ec3392f1779e6572233dcf005833caf1d1a9ce81",
      "notification_id": "56a8f638-88b2-4f5e-944c-c743914ef65b",
      "status": "DELIVERED",
      "at": "2026-12-09T00:00:15.989382+00:00",
      "reconciled": false,
      "telegram_message_ids": [
        "4449"
      ]
    }
  ],
  "occurrence_id": "github-pr-lifecycle"
}
<!-- AGENT_NOTIFICATIONS_INTENT_END -->
