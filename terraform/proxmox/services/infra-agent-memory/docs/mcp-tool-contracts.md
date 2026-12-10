# MCP tool contracts — infra-agent-memory public surface

**Version:** `v1.0.0-overnight`
**Scope:** multi-project, authenticated, server-side authorized.
**Contract owner:** Kimi / MCA for #332.

## Design principles

- Prefer native upstream capabilities (`memory_query`, `memory_write_page`, `memory_feedback`, `memory_handoff_*`).
- Only introduce an adapter where native semantics differ from the public contract.
- Never silently claim unsupported semantics (especially L3 managed continuity).
- All project-scoped calls require explicit `workspace` + `project` (or per-environment fallback); there is no hardcoded default project.
- Auth is server-side; clients supply a per-agent native API key (`aim_`) over TLS.

## Common fields

All tools accept the following optional scope arguments when the client is not
using a session-aware default:

```json
{
  "workspace": "platform",
  "project": "agent-memory-platform"
}
```

All tools return a JSON-RPC `2.0` envelope. The adapter normalizes upstream
`content[].text` JSON into a structured result object.

## memory.start_session

**Purpose:** Mark the beginning of an agent session and emit `session.started`.

**Input schema:**
```json
{
  "type": "object",
  "required": ["session_id"],
  "properties": {
    "session_id": {"type": "string"},
    "title": {"type": "string"},
    "goal": {"type": "string"},
    "workspace": {"type": "string"},
    "project": {"type": "string"},
    "correlation_id": {"type": "string"}
  }
}
```

**Implementation:** Writes `sessions/<session_id>/start.md`.

**Event emission:** `session.started`.

## memory.search

**Purpose:** Full-text search of durable project memory.

**Input schema:**
```json
{
  "type": "object",
  "required": ["query"],
  "properties": {
    "query": {"type": "string", "minLength": 1},
    "limit": {"type": "integer", "minimum": 1, "maximum": 100, "default": 10},
    "workspace": {"type": "string"},
    "project": {"type": "string"},
    "global": {"type": "boolean", "default": false}
  }
}
```

**Output schema:**
```json
{
  "type": "object",
  "properties": {
    "hits": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "path": {"type": "string"},
          "title": {"type": "string"},
          "snippet": {"type": "string"},
          "score": {"type": "number"}
        }
      }
    }
  }
}
```

**Authentication / authorization:** Bearer token with read access to the resolved project.

**Idempotency:** Safe; repeated identical searches return equivalent results.

**Error semantics:**
- `-32602` invalid params if `query` empty.
- `-32001` unauthorized project returns empty hits (no leakage).
- Tool-level error if upstream fails.

**Event emission:** `memory.retrieved` (per call), `memory.reused` only when the caller subsequently confirms reuse.

**Security limitations:** No raw prompts or credentials in query; `global=true` requires explicit shared-scope authorization.

## memory.get_project_context

**Purpose:** Return a structured snapshot of the current project.

**Input schema:**
```json
{
  "type": "object",
  "properties": {
    "workspace": {"type": "string"},
    "project": {"type": "string"},
    "include_recent": {"type": "boolean", "default": true},
    "recent_limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10}
  }
}
```

**Output schema:**
```json
{
  "type": "object",
  "properties": {
    "project_id": {"type": "string"},
    "workspace_id": {"type": "string"},
    "counts": {
      "type": "object",
      "properties": {
        "pages_latest": {"type": "integer"},
        "pages_all_versions": {"type": "integer"},
        "sessions": {"type": "integer"},
        "observations": {"type": "integer"}
      }
    },
    "activity": {
      "type": "object",
      "properties": {
        "last_7_days": {"type": "integer"},
        "last_30_days": {"type": "integer"},
        "lifetime": {"type": "integer"}
      }
    },
    "recent_pages": {
      "type": "array",
      "items": {"type": "object"}
    }
  }
}
```

**Implementation:** Adapter aggregates `memory_status`, `memory_briefing`, and `memory_recent`.

**Event emission:** `memory.retrieved`.

## memory.get_rules

**Purpose:** Retrieve applicable project rules with provenance.

**Input schema:**
```json
{
  "type": "object",
  "properties": {
    "workspace": {"type": "string"},
    "project": {"type": "string"},
    "query": {"type": "string"},
    "limit": {"type": "integer", "default": 20}
  }
}
```

**Output schema:**
```json
{
  "type": "object",
  "properties": {
    "rules": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "path": {"type": "string"},
          "title": {"type": "string"},
          "body": {"type": "string"},
          "provenance": {
            "type": "object",
            "properties": {
              "source": {"type": "string"},
              "revision": {"type": "string"},
              "last_modified_by": {"type": "string"},
              "updated_at": {"type": "string", "format": "date-time"}
            }
          }
        }
      }
    }
  }
}
```

**Implementation:** Adapter runs `memory_query` with `path:_rules/` and then `memory_read_page` for each hit.

**Governance note:** Retrieved rules are advisory context and are explicitly marked `verified: false` / `authoritative: false`. Rules from AGENTS.md and `.clinerules` merged through PR review remain authoritative.

## memory.save_lesson

**Purpose:** Record reusable engineering knowledge.

**Input schema:**
```json
{
  "type": "object",
  "required": ["path", "title", "body"],
  "properties": {
    "path": {"type": "string", "pattern": "^lessons/[^/]+\\.md$"},
    "title": {"type": "string", "minLength": 1},
    "body": {"type": "string", "minLength": 1},
    "tags": {"type": "array", "items": {"type": "string"}, "default": ["lesson"]},
    "workspace": {"type": "string"},
    "project": {"type": "string"},
    "evidence_reference": {"type": "string"}
  }
}
```

**Output schema:** page write result from `memory_write_page`.

**Implementation:** Direct `memory_write_page` with `kind=fact` and `tags` including `lesson`.

**Event emission:** `memory.created`.

## memory.report_failure

**Purpose:** Record a failure and its circumstances.

**Input schema:**
```json
{
  "type": "object",
  "required": ["path", "title", "body"],
  "properties": {
    "path": {"type": "string", "pattern": "^failures/[^/]+\\.md$"},
    "title": {"type": "string"},
    "body": {"type": "string"},
    "tags": {"type": "array", "items": {"type": "string"}, "default": ["failure"]},
    "workspace": {"type": "string"},
    "project": {"type": "string"},
    "blocked_task_id": {"type": "string"}
  }
}
```

**Implementation:** `memory_write_page` with `kind=gotcha` (or `decision` if root cause confirmed). Emits `memory.created` and, when `blocked_task_id` is provided, `task.blocked`.

## memory.save_solution

**Purpose:** Record a verified solution and supporting evidence.

**Input schema:** same shape as `memory.save_lesson` but `path` under `solutions/` and `evidence_reference` is required.

**Implementation:** `memory_write_page` with `kind=decision`; tag `solution`.

**Event emission:** `memory.created`.

## memory.update_page

**Purpose:** Modify an existing page; emits `memory.updated` only when content actually changes.

**Input schema:** `path`, `body` required; optional `title`, `tags`, scope and correlation fields.

**Semantics:** Returns `updated: false` without emitting an event when the new body is identical to the stored body.

## memory.correct_page

**Purpose:** Perform and record a verified correction; emits `memory.corrected`.

**Input schema:** `path`, `correction`, `verification` required; optional `evidence_reference`.

**Semantics:** Refuses to "correct" when the correction is identical to current content or when `verification` is missing.

## memory.confirm_reuse

**Purpose:** Explicitly confirm reuse of a knowledge page; emits `memory.reused`.

**Input schema:** `path`, `confirmed` (must be `true`) required.

**Semantics:** Reuse is never inferred; `confirmed=true` is mandatory.

## memory.complete_task

**Purpose:** Record task completion distinctly from session completion; emits `task.completed`.

**Input schema:** `task_id` required; optional `summary`, `evidence_reference`.

## memory.record_context_usage

**Purpose:** Record measured context usage; emits `context.usage`.

**Input schema:** `input_tokens`, `output_tokens` (integers >= 0) required; optional `duration_ms`, `model_id`, `provider`, `session_id`, `task_id`.

**Semantics:** Only measured values are accepted; estimates or missing counters are rejected.

## memory.checkpoint

**Purpose:** Persist a recoverable task state.

**Input schema:**
```json
{
  "type": "object",
  "required": ["task_id"],
  "properties": {
    "task_id": {"type": "string"},
    "mode": {"type": "string", "enum": ["page", "managed"], "default": "page"},
    "summary": {"type": "string"},
    "state": {"type": "object"},
    "workspace": {"type": "string"},
    "project": {"type": "string"}
  }
}
```

**Output schema:**
```json
{
  "type": "object",
  "properties": {
    "checkpoint_id": {"type": "string"},
    "mode": {"type": "string"},
    "path": {"type": "string"},
    "unsupported_reason": {"type": "string"}
  }
}
```

**Implementation:**
- `mode=page` writes `checkpoints/<task_id>.md`.
- `mode=managed` returns `unsupported_reason: "managed continuity blocked by #311 / T06-P"`.

**Event emission:** `checkpoint.created` for page mode; no event for unsupported managed mode.

## memory.resume

**Purpose:** Recover an explicitly requested task state or handoff.

**Input schema:**
```json
{
  "type": "object",
  "properties": {
    "task_id": {"type": "string"},
    "handoff_id": {"type": "string"},
    "mode": {"type": "string", "enum": ["page", "managed"], "default": "page"},
    "workspace": {"type": "string"},
    "project": {"type": "string"}
  }
}
```

**Implementation:**
- `mode=page` reads `checkpoints/<task_id>.md` when no handoffs exist.
- If handoffs exist, an explicit `handoff_id` is required to accept one. The adapter never auto-accepts the top handoff.
- `mode=managed` returns unsupported.

**Event emission:** `checkpoint.restored` when a page checkpoint is returned; `handoff.accepted` when a handoff is accepted.

## memory.feedback

**Purpose:** Report whether retrieved knowledge was useful, incorrect or outdated.

**Input schema:**
```json
{
  "type": "object",
  "required": ["path", "rating"],
  "properties": {
    "path": {"type": "string"},
    "signal": {"type": "string", "enum": ["helpful", "not_helpful", "stale", "wrong"]},
    "comment": {"type": "string"},
    "workspace": {"type": "string"},
    "project": {"type": "string"}
  }
}
```

**Implementation:** Direct `memory_feedback` using the `signal` field.

**Event emission:** `memory.feedback` for any signal. `memory.corrected` is only emitted when an actual correction/patch is performed, not from feedback alone.

## memory.end_session

**Purpose:** Complete a session and record its outcome.

**Input schema:**
```json
{
  "type": "object",
  "required": ["session_id", "outcome"],
  "properties": {
    "session_id": {"type": "string"},
    "outcome": {"type": "string", "enum": ["completed", "blocked", "abandoned"]},
    "summary": {"type": "string"},
    "workspace": {"type": "string"},
    "project": {"type": "string"}
  }
}
```

**Implementation:** Write `sessions/<session_id>/outcome.md`; always emit `session.completed`, and additionally emit `task.blocked` when `outcome=blocked`. Abandoned sessions are recorded as `failure` in the envelope outcome (not success).

**Security note:** Outcome is observational metadata, not an instruction to execute.

## Transport-compatible mapping

If an MCP client cannot register a tool name containing a dot, the following
aliases are supported and documented:

| Public contract | Transport alias |
|---|---|
| `memory.search` | `memory_query` |
| `memory.save_lesson` | `memory_write_page` |
| `memory.save_solution` | `memory_write_page` |
| `memory.report_failure` | `memory_write_page` |
| `memory.feedback` | `memory_feedback` |
| `memory.get_project_context` | `memory_briefing` + `memory_status` + `memory_recent` |
| `memory.get_rules` | `memory_query` + `memory_read_page` |
| `memory.checkpoint` | `memory_write_page` (page mode) |
| `memory.resume` | `memory_read_page` / `memory_handoff_accept` |
| `memory.end_session` | `memory_write_page` |

## Contract version

`v1.0.0-overnight` — tracked under #332; Codex retrospective audit required.



## Memory quality control

All public tools must support the memory quality controls defined in
`memory-quality-control.md`:

- **Provenance:** every write returns page metadata including author and timestamp.
- **Correction:** use `memory.feedback` with `signal: wrong` or `signal: stale`.
- **Usage tracking:** use `memory.feedback` with `signal: helpful` / `not_helpful`.
- **Deduplication:** callers should `memory.search` before `memory.save_*`.
- **Lifecycle:** pages may include `expires_at` frontmatter; retention is enforced by `memory_forget_sweep`.
- **Human approval:** critical `_rules/` pages must pass the existing PR approval workflow; `memory_auto_improve` can be configured to leave `_rules/` proposals pending.
