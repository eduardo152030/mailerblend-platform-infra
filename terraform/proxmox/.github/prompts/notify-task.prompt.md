---
name: notify-task
description: Send and verify an explicitly authorized EVA/Telegram task notification through agent-notify.
argument-hint: [project, task ID, authorized event, status, and summary]
agent: agent-notifier
---
Record the notification intent, load the existing private `agent-notify` configuration without displaying it, send only the authorized event with stable task/occurrence identity, and wait for `DELIVERED`. Do not inspect backend authentication or search for keys. Do not treat `QUEUED` as delivered; reconcile unknown outcomes without blind retry. Use `[TEST]` for external tests and report real task and delivery results.
