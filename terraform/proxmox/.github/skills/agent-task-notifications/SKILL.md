---
name: agent-task-notifications
description: Send or recover an explicitly requested task notification through EVA/Telegram and verify DELIVERED using agent-notify, without looking for internal API keys.
---
# Agent task notifications

Notifications are disabled unless the owner explicitly requests the event. Use synthetic/[TEST] content for tests; never choose a recipient.

**Permanent policy:** MCA is the default executor agent for Telegram notifications when requested by the owner. It prepares content with local Qwen4 inference, sends via EVA with `--agent mac-ai`, and verifies `DELIVERED`. Commercial agents (Kimi/Codex) provide structured evidence but must not send routine notifications if MCA can do so. Exceptions must be justified and recorded.

1. Persist authorized events, detail (`summary`/`full_result`), periodicity/stop, project, stable task and occurrence IDs in the plan before sending. Preserve this intent across compaction and handoff. Stop periodic work on completion/failure/block.
2. Load the existing private client configuration in the same shell, without printing it:

```bash
set -a
. "$HOME/.config/agent-notify/config.env"
set +a
```

The installed client uses only `AGENT_NOTIFY_URL` and `AGENT_NOTIFY_TOKEN`. Do not create/change this user file. If unset, report that precise configuration blocker once; never search source for keys.
3. Send and wait (MCA identity is `mac-ai`):

```bash
agent-notify --agent mac-ai --project PROJECT \
  --task-id STABLE_ID --occurrence-id STABLE_OCCURRENCE \
  --event TASK_COMPLETED --title '[TEST] Task completed' \
  --status PASS --summary 'Synthetic-safe result and test evidence' --wait
```

Use the actual authorized event/status; `[TEST]` is mandatory for external tests. For full results use `--full-result-file FILE` or `--report-file REPORT.md`, not a summary.
4. Query an existing notification with `agent-notify --agent mac-ai --status-id UUID`. `QUEUED`, `PROCESSING`, and `RETRYING` are not delivered; only `DELIVERED` satisfies acceptance. Preserve notification/message IDs as nonsecret evidence.
5. `DELIVERY_UNKNOWN` requires reconciliation. Do not resend blindly, create a new occurrence, or rotate idempotency to evade deduplication. Keep the original key for retries with changed content.
6. Never use/request Telegram bot token, chat ID, gateway token, agent-keys map, `X-EVA-Agent-Gateway`, recipient or destination. Exclude all credentials, cookies, private keys, signed URLs, personal data and secrets from payloads.
7. Do not activate workflows, deploy, provision keys, push, open PRs, or touch llama-server. Report the real result and delivery state; a message never replaces tests or task acceptance.
