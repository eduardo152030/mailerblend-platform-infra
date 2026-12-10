# Dashboard data readiness — infra-agent-memory

**Date:** 2026-12-10 · **Branch:** `feat/agent-memory-qc-acceptance` · **Scope:** data readiness only; no dashboard is built or authorized by this document.

All dimensions are computed from durable `_events/` pages on CT640 via the
versioned CLIs in `bin/`. No metric is invented: dimensions without an event
source are reported as unavailable, never estimated.

## Dimensions and reproducible commands

Base invocation (credentials resolved per agent token file):

```bash
cd terraform/proxmox/services/infra-agent-memory
AI_MEMORY_AGENT=mca python3 bin/memory-events --workspace platform --project <project> --limit 1000
AI_MEMORY_AGENT=mca python3 bin/memory-analytics --workspace platform --project <project> --limit 300
AI_MEMORY_AGENT=mca python3 bin/memory-qc --workspace platform --project <project>
```

| Dimension | Command | What it computes | Status |
|---|---|---|---|
| Knowledge accumulation by project | `memory-analytics --project <p>` | Count of `memory.created` events per project (`knowledge_created`) | **Reliable now** — raw counts; deduplication across updates is not applied |
| Retrieval counts | `memory-events --event-type memory.retrieved` | Count of retrieval events (verified: 49 in platform/agent-memory-platform) | **Partial** — event source exists but default `_events/` export is rank-limited upstream; retrievals are missed unless filtered by event type |
| Confirmed reuse (`memory.reused`) | `memory-analytics` → `confirmed_reuse` | Count of caller-confirmed reuse events | **Unavailable now** — contract defined in `docs/event-contracts.md`, but no client emits `memory.reused` yet (0 events observed) |
| Agent activity | `memory-analytics` → `events_by_agent` | Event counts split by `agent_id` | **Reliable now** |
| Task outcomes | `memory-analytics` → `task_outcomes` | Counts of `task.completed` / `task.blocked` | **Partial** — aggregation implemented; no client emits task events yet (0 observed) |
| Blockers | `memory-analytics` → `blockers` | Count of `task.blocked` events | **Partial** — same as task outcomes; instrumentation pending |
| Session durations | `memory-analytics` → `session_duration_seconds` | min/max/avg from correlated `session.started`/`session.completed` pairs by `session_id` | **Unavailable now** — no session events observed in the live project; reported via `unavailable_dimensions` |
| Agent/model identity | `memory-events` export fields | `agent_id`, `producer`, optional `model_id`/`provider` per event envelope | **Partial** — `agent_id` and `producer` populated; `model_id`/`provider` only when clients record them |
| Token consumption (`context.usage` only) | `memory-analytics` → `total_input_tokens` / `total_output_tokens` | Sum of token counters from `context.usage` payloads | **Unavailable now** — no `context.usage` events exist; reported as unavailable, never fabricated |
| Repeated technical failures | `memory-qc` + `memory-events --event-type memory.report_failure` | QC flags duplicates/conflicts; failure events would need cross-project error-signature taxonomy | **Partial** — QC duplicate/conflict detection works (verified live); failure taxonomy not implemented |
| Pending PO decisions | none (GitHub issues, not events) | Would require `kind=decision` pages with `status=pending` frontmatter | **Unavailable now** — tracked in GitHub issues; no standardized decision-page workflow |

## Sample dataset (ACTUAL telemetry)

Generated from the live CT640 export of workspace=`platform`, project=`agent-memory-platform`
(`memory-events --limit 1000`, aggregated with the `memory-analytics` logic; export not truncated).
This is **ACTUAL operational telemetry**, not synthetic data. Per-project detail is minimal
because only one project was queried; totals and by-agent split are complete.

```json
{
  "generated_by": "memory-analytics aggregate (computed from memory-events export)",
  "source": "ct640 _events export",
  "label": "ACTUAL operational telemetry - workspace=platform, project=agent-memory-platform",
  "projects": {
    "agent-memory-platform": {
      "event_count": 97,
      "events_by_type": {
        "memory.created": 94,
        "checkpoint.created": 2,
        "checkpoint.restored": 1
      },
      "knowledge_created": 94,
      "retrievals": 0,
      "confirmed_reuse": 0,
      "tasks_completed": 0,
      "blockers": 0,
      "sessions": 0
    }
  },
  "portfolio": {
    "total_events": 97,
    "events_by_type": {
      "memory.created": 94,
      "checkpoint.created": 2,
      "checkpoint.restored": 1
    },
    "events_by_agent": {
      "kimi": 63,
      "mca": 34
    },
    "task_outcomes": {},
    "total_input_tokens": 0,
    "total_output_tokens": 0,
    "sessions_with_duration": 0
  },
  "unavailable_dimensions": [
    "session_duration (no correlated start/completed pairs)",
    "token_consumption (no context.usage events)",
    "human_interventions (no instrumentation source)",
    "pending_po_decisions (tracked in GitHub issues, not events)"
  ]
}
```

Note: a separate filtered export (`--event-type memory.retrieved`) found 49 retrieval
events (kimi: 46, mca: 3) that the default unfiltered export does not surface — see
"Missing dimensions" below.

## Synthetic acceptance datasets

`tests/test_multi_project.py` runs live acceptance against CT640 using three
**synthetic** projects in workspace `synth-overnight`: `synth-mailerblend`,
`synth-sistenovo`, `synth-gestifix`. Their data is synthetic test data only —
no real business-project data is migrated or modified. They validate project
isolation, identical-path independence, event attribution, and authorization
boundaries; they must not be mixed into operational dashboards.

## Missing dimensions and instrumentation requirements

- **Human interventions:** no `human_intervention_count` source exists in any
  emitted event. Requires explicit counters in task boundary events
  (`task.completed` / `task.blocked`).
- **Pending PO decisions:** requires a standardized decision-page workflow
  (`kind=decision` pages with status frontmatter) or an agreed export from the
  issue tracker; today they live only in GitHub issues.
- **Full export completeness for large projects:** `memory-events` queries
  upstream `memory_query`, which is rank-limited — unfiltered exports silently
  miss older events (retrieval events observed only via `--event-type` filter).
  Full completeness requires paginated/cursor-based export or server-side
  aggregation before dashboards can trust totals for large projects.
- **Token consumption:** blocked until clients record `context.usage` events
  with sanitized token counters. Until then the dashboard must show this
  dimension as unavailable, not zero and not estimated.

## Original dashboard questions — status

Against the 9 PO analytics questions in `docs/analytics-feasibility-matrix.md`:

| # | Question | Status now |
|---|---|---|
| Q1 | Agent efficiency on Terraform problems | **Cannot answer** — no task events, no category taxonomy, no intervention count |
| Q2 | Infrastructure knowledge accumulated | **Partially answerable** — `memory.created` counts are reliable and reproducible; deduplication of updates still missing |
| Q3 | Time lost through repeated investigation | **Cannot answer** — retrieval events exist but export is rank-limited; no query fingerprinting or reuse confirmation |
| Q4 | Technical problems repeating across projects | **Cannot answer** — QC duplicate detection works per project, but no cross-project failure taxonomy |
| Q5 | Tasks completed without human intervention | **Cannot answer** — `human_intervention_count` not instrumented |
| Q6 | Projects with most technical debt | **Cannot answer** — no severity/age taxonomy, blocked state not retained as events |
| Q7 | Best agent per task type | **Cannot answer** — requires Q1/Q3 data plus category taxonomy; agent selection not authorized |
| Q8 | Money saved by local inference | **Cannot answer** — no `context.usage` token data; cost savings must never be fabricated |
| Q9 | Pending PO decisions | **Partially answerable** — only if teams adopt decision pages with status; currently tracked in GitHub issues |

Summary: 0 of 9 fully reliable, 2 partially answerable (Q2, Q9), 7 blocked on
instrumentation. The readiness gate for any dashboard is the instrumentation
list above, not visualization work.

---

## Amendment (Phase III, PR #371)

The sample dataset above (~97 events) was produced with a rank-limited export.
Verified complete export (hex-bucket scan) shows **321 unique events**
(kimi 218 / mca 103) and **150 unique knowledge pages** in
`platform/agent-memory-platform`. Treat all pre-PR #371 counts as lower bounds.
See `docs/analytics-feasibility-matrix.md` (Phase III verified evidence section).
