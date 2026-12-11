# Event contracts — infra-agent-memory

**Version:** `v1.0.0-overnight`
**Scope:** multi-project engineering analytics; no dashboard built yet.

## Native events discovered upstream

`ai-memory` v3.7.4 already stores the following durable records that can be
mapped to the proposed public events:

| Proposed event | Native source | Status |
|---|---|---|
| `session.started` | `ObservationKind::SessionStart` | native mapping |
| `session.completed` | `ObservationKind::SessionEnd` | native mapping |
| `checkpoint.created` | `WorkstreamEventKind::Checkpoint` (managed runs only) | native mapping, limited scope |
| `handoff.created` | `memory_handoff_begin` / `WorkstreamEventKind::Message` | native mapping |
| `handoff.accepted` | `memory_handoff_accept` | native mapping |
| `memory.created` | `memory_write_page` success | instrumentation required |
| `memory.updated` | `memory_patch_page` / `memory_write_page` existing path | instrumentation required |
| `memory.corrected` | `memory_feedback` with `outdated` | instrumentation required |
| `memory.retrieved` | `memory_query` / `memory_read_page` | instrumentation required |
| `memory.reused` | caller confirmation or derived evidence | instrumentation required |
| `checkpoint.restored` | `memory_handoff_accept` / page checkpoint read | instrumentation required |
| `task.completed` | successful tool outcome with task closure | instrumentation required |
| `agent.wait.completed` | `bin/wait-memory-report` — one compact, lifecycle-idempotent summary per local agent run (scope-bound project, executor/supervisor/reporting identities, policy hash, wait duration, detection latency, supervisor calls when measured) | implemented in interim wait policy (`APPROVED` — controlled daily usage); token counters only via `memory.record_context_usage` when measured |
| `task.blocked` | `memory.report_failure` or explicit blocked outcome | instrumentation required |
| `context.usage` | observation metadata + token counters if available | instrumentation required |

## Versioned event envelope

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["event_id", "event_type", "schema_version", "timestamp"],
  "properties": {
    "event_id": {"type": "string", "format": "uuid"},
    "event_type": {"type": "string"},
    "schema_version": {"type": "string", "const": "v1.0.0-overnight"},
    "timestamp": {"type": "string", "format": "date-time"},
    "agent_id": {"type": "string"},
    "project_id": {"type": "string"},
    "workspace_id": {"type": "string"},
    "session_id": {"type": "string"},
    "workstream_id": {"type": "string"},
    "task_id": {"type": "string"},
    "repository": {"type": "string"},
    "issue_id": {"type": "string"},
    "correlation_id": {"type": "string"},
    "causation_id": {"type": "string"},
    "outcome": {"type": "string", "enum": ["success", "failure", "blocked", "unknown"]},
    "producer": {"type": "string"},
    "model_id": {"type": "string"},
    "provider": {"type": "string"},
    "duration_ms": {"type": "integer", "minimum": 0},
    "attempt_number": {"type": "integer", "minimum": 1},
    "evidence_reference": {"type": "string"},
    "human_intervention_count": {"type": "integer", "minimum": 0},
    "payload": {"type": "object"}
  }
}
```

**Field policy:**
- `event_id`, `event_type`, `schema_version`, `timestamp` are mandatory.
- `agent_id` should be derived from server-side authentication when possible; client-supplied values are untrusted.
- `project_id` is mandatory for any project-scoped event; missing/ambiguous context fails safe.
- `correlation_id` connects related activity (e.g., search → read → feedback).
- `causation_id` optional; records the parent event that caused this one.
- `human_intervention_count` must not be inferred from missing telemetry; leave unavailable if unknown.
- `duration_ms` only when measured; do not fabricate.

## Event semantics

- `memory.created`: emitted after a successful durable write. Payload contains page path and kind, not full body.
- `memory.retrieved`: emitted after a successful read/search. Does **not** imply usefulness.
- `memory.reused`: requires explicit confirmation or reliable evidence (e.g., a later write citing the retrieved page).
- `session.started` / `session.completed`: derived from upstream observations.
- `task.completed` / `task.blocked`: not inferred from a single successful tool call; requires explicit task boundary.
- `context.usage`: sanitized metadata only; no full prompts.

## Ordering, deduplication and idempotency

- Events are append-only.
- Deduplication key: `(event_id)`; consumers should ignore duplicates.
- Idempotent writes must not emit a new `memory.created` for the same logical operation; use `memory_resolve_write_target` preconditions.
- Correlation IDs propagate across related events.
- Delivery failures are observable through metrics and logs.

## Privacy and security

- Never store API keys, passwords, bearer tokens, private keys, raw credentials, or full prompts.
- Prefer structured metadata, counters, sanitized summaries and evidence references.
- Redaction follows upstream `Sanitizer` rules.
- Retention is bounded by `memory_forget_sweep` TTL policies and project-level governance.

## Event export

Events are exportable from:
- upstream SQLite observation tables (read-only, admin or authorized exporter),
- future event ledger (out of scope for tonight).

Project isolation must be preserved in every export path.
