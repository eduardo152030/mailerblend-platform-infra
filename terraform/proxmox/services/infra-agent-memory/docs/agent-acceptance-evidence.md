# MCA Actual-Agent Acceptance Evidence — Workstream E, Phase III

**Date:** 2026-12-10 (Europe/Madrid)
**Agent identity:** mac-coding-agent (MCA), local Qwen4 on Mac. This is the genuine MCA process, not Kimi. The session was executed by the MCA agent binary using its own `~/.config/infra-agent-memory/agent-mca.key` token.

## Environment

- Worktree: `/home/jainer/work/mailerblend-platform-infra-overnight-mcp-mca-p3`
- Branch: `feat/agent-memory-acceptance-mca` (based on Phase III hardening 06a6a50f)
- Adapter: `terraform/proxmox/services/infra-agent-memory/bin/memory-adapter`
- Token: `/home/jainer/.config/infra-agent-memory/agent-mca.key` (prefix `aim_`)
- Server: CT640 ai-memory (default approved URL)

## Session 1 — Knowledge Creation

**Correlation ID:** `mca-accept-a70b35`

### Commands and timestamps

All calls sent as JSON-RPC over stdin to `AI_MEMORY_AGENT=mca AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory python3 bin/memory-adapter`.

| # | Tool | Timestamp (UTC) | Result |
|---|------|-----------------|--------|
| 1 | `initialize` | ~09:57:43 | protocolVersion 2024-11-05, serverInfo infra-agent-memory-public-adapter v1.0.0 |
| 2 | `memory.start_session` | ~09:57:43 | page_id `01a25f63-2777-7a41-855c-6fb78b74176b`, path `sessions/mca-accept-a70b35/start.md` |
| 3 | `memory.save_lesson` | ~09:58:16 | page_id `01a25f63-a867-75d3-8ae1-c81d829e8c0e`, path `lessons/acceptance/mca-session-note-a70b35.md` |
| 4 | `memory.end_session` | ~09:58:16 | page_id `01a25f63-a8c7-7883-b581-72ddfc429e72`, path `sessions/mca-accept-a70b35/outcome.md`, outcome completed |

### Lesson saved

- **Path:** `lessons/acceptance/mca-session-note-a70b35.md`
- **Title:** MCA acceptance note a70b35
- **Body:** The infra-agent-memory adapter resolves Path.home() to the MCA agent sandbox home, not the real user home; AI_MEMORY_CONFIG_DIR must be set explicitly when running inside the mac-coding-agent environment.

### Events emitted (correlation_id mca-accept-a70b35)

| Event ID | Type | Timestamp (UTC) |
|----------|------|-----------------|
| `759d3bca-a9ad-404c-aa9e-0f72bec1f677` | session.started | 2026-12-10T09:57:43.426521+00:00 |
| `3a8c9fe4-5c88-479a-9891-47239f8173fc` | session.started | 2026-12-10T09:58:16.355028+00:00 |
| `6a6c668f-e213-465a-9979-297f1d00c2b3` | memory.created | 2026-12-10T09:58:16.436870+00:00 |
| `659492eb-2ccb-497a-868a-e1ec9fb75e94` | session.completed | 2026-12-10T09:58:16.531229+00:00 |

All events integrity_verified: true, telemetry_trust: token_backed, agent_id: mca.

Note: two session.started events appear because the first attempt (without workspace/project on save_lesson/end_session) partially succeeded before the validation error; the second run re-issued start_session under the same correlation_id.

## Session 2 — Cross-Session Knowledge Reuse

**Correlation ID:** `mca-accept2-a70b35`

### Commands and timestamps

| # | Tool | Timestamp (UTC) | Result |
|---|------|-----------------|--------|
| 1 | `initialize` | ~09:58:37 | protocolVersion 2024-11-05 |
| 2 | `memory.start_session` | ~09:58:37 | page_id `01a25f63-fa7f-73c3-ac6b-0a7206155095`, path `sessions/mca-accept2-a70b35/start.md` |
| 3 | `memory.search` | ~09:58:37 | 10 hits returned; lesson page `01a25f63-a867-75d3-8ae1-c81d829e8c0e` found at rank -0.018 |
| 4 | `memory.confirm_reuse` | ~09:58:37 | reused: true, path `lessons/acceptance/mca-session-note-a70b35.md`, confirmation_explicit: true |
| 5 | `memory.end_session` | ~09:58:37 | page_id `01a25f63-fb88-75c3-88d4-80f8b2281253`, outcome completed |

### Events emitted (correlation_id mca-accept2-a70b35)

| Event ID | Type | Timestamp (UTC) |
|----------|------|-----------------|
| `204cc54e-a70c-4cb0-ba42-78677499211e` | session.started | 2026-12-10T09:58:37.452549+00:00 |
| `de486e12-4ca8-48e9-a6f1-7a82409e74b3` | memory.retrieved | 2026-12-10T09:58:37.533583+00:00 |
| `879817022ef5d067d2a5d6cf34e0c8b358f2577c1638625c994018c6c1be9d7c` | **memory.reused** | 2026-12-10T09:58:37.643529+00:00 |
| `d9f780ab-c936-45fb-9bb3-276fc39461f7` | session.completed | 2026-12-10T09:58:37.716474+00:00 |

### memory.reused proof

Event ID `879817022ef5d067d2a5d6cf34e0c8b358f2577c1638625c994018c6c1be9d7c` records the cross-session reuse confirmation:

- event_type: `memory.reused`
- correlation_id: `mca-accept2-a70b35` (distinct from the creation session)
- payload.path: `lessons/acceptance/mca-session-note-a70b35.md`
- payload.confirmation_explicit: true
- integrity_verified: true

This demonstrates that a second independent MCA session discovered and explicitly confirmed reuse of knowledge created by a prior session.

## Event Export Verification

Command used:

```
AI_MEMORY_AGENT=mca AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory \
  python3 bin/memory-events --workspace platform --project agent-memory-platform \
  --correlation-id <id> --limit 50
```

### mca-accept-a70b35 (4 events, complete, not truncated)

Event types: `session.started`, `session.started`, `memory.created`, `session.completed`

### mca-accept2-a70b35 (4 events, complete, not truncated)

Event types: `session.started`, `memory.retrieved`, `memory.reused`, `session.completed`

## Failures Encountered

1. **Token path resolution:** The adapter's `Path.home()` resolved to `/home/jainer/.local/share/mac-coding-agent/agent-home` (the MCA sandbox home) instead of `/home/jainer`. Fixed by setting `AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory` explicitly. This is a genuine lesson learned and was saved as the acceptance note itself.
2. **Missing workspace/project on save_lesson/end_session:** First attempt omitted these required fields, causing validation errors. Fixed by including `workspace: "platform"` and `project: "agent-memory-platform"` in all tool calls after start_session established them.

Both failures were handled within the same execution run without data loss or corruption.

## Limitations

- **Token usage not measurable:** The adapter does not expose input/output token counts per call; no `memory.record_context_usage` was invoked because the local Qwen4 runtime does not report token metrics through this interface.
- **Attribution is token-backed, not server-verified:** All events carry `attribution.verified: false` with the note that token possession proves custody, not verified identity. Server-side actor attribution requires #359-ledger.
- **Single-host execution:** Both sessions ran in the same process tree on the same machine. True independent-session isolation (different host, different process) was not tested; the correlation_id separation and distinct session_ids provide logical but not physical isolation.
- **No concurrent access test:** Sequential execution only; no parallel writes or race conditions were exercised.