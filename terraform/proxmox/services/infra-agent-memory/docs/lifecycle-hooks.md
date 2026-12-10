# Lifecycle hook design — infra-agent-memory

**Version:** `v1.0.0-overnight`

## Supported upstream hooks

`ai-memory` v3.7.4 captures observations via native hooks for:

- `session-start`
- `user-prompt`
- `pre-tool-use`
- `post-tool-use`
- `pre-compact`
- `post-compaction`
- `notification`
- `stop`
- `session-end`
- `other`

These are stored as sanitized observations, not as the public event envelope.

## Proposed hook mapping

| Proposed hook | Upstream observation | Event emitted |
|---|---|---|
| Session start | `session-start` | `session.started` |
| Task start | `pre-tool-use` with task boundary metadata | `task.started` (new) |
| Context retrieval | `post-tool-use` after `memory_query`/`memory_read_page` | `memory.retrieved` |
| Memory feedback | `memory_feedback` tool call | `memory.corrected` when stale/wrong |
| Verified lesson recording | `memory_write_page` success | `memory.created` |
| Task completion | explicit task boundary + `post-tool-use` success | `task.completed` |
| Task blockage | explicit failure / `memory.report_failure` | `task.blocked` |
| Session completion | `session-end` + outcome page | `session.completed` |

## Hook behavior when CT640 is unavailable

- Non-critical hooks (usage metrics) may be shed with a counter increment.
- Critical events (task.blocked, session.completed with blocker) must be retried with bounded backoff and logged.
- Do not silently discard critical event delivery failures.
- Hook handlers must time out independently (max 5 s) to avoid blocking the agent.

## Boundedness and observability

- Hooks must be idempotent.
- No recursive hook loops: a hook must not trigger itself.
- Hook latency is measured and emitted as `context.usage`.
- Failed hooks increment a counter and optionally emit `task.blocked`.

## Preserving existing hooks

- Existing VS Code agent hooks and `AGENTS.md` governance are preserved.
- Issue #331 compatibility is maintained: new hooks do not conflict with existing hook namespaces.

## No permanent orchestration service

Hook execution remains client-side. There is no background daemon.
