# Analytics feasibility matrix — infra-agent-memory

**Version:** `v1.0.0-overnight`

This matrix evaluates whether each Product Owner dashboard question can be
answered reliably with current or planned telemetry. It does **not** authorize
dashboard implementation.

## PO Question 1: Which agent is more efficient at resolving Terraform problems?

| Dimension | Value |
|---|---|
| Required source events | `task.completed`, `task.blocked`, `memory.created`, `memory.retrieved` |
| Required dimensions | agent_id, task_category, outcome, duration_ms, human_intervention_count |
| Required measurements | tasks completed, time-to-resolution, block rate |
| Calculation | Compare agent performance on tasks tagged `category=terraform` |
| Known limitations | Task category tagging is not automatic; relies on caller metadata |
| Missing telemetry | Standardized task category, explicit human intervention count |
| Currently reliable? | **No** — requires instrumentation and taxonomy |

## PO Question 2: How much infrastructure knowledge have we accumulated?

| Dimension | Value |
|---|---|
| Required source events | `memory.created` |
| Required dimensions | project_id, workspace_id, kind (lesson/rule/solution) |
| Required measurements | page count by kind and project |
| Calculation | Count durable pages from `memory_write_page` events |
| Known limitations | Distinct knowledge vs. duplicated updates must be deduplicated |
| Missing telemetry | Deduplication key, canonical knowledge classification |
| Currently reliable? | **Partially** — raw page counts are available via `memory_status` |

## PO Question 3: How much time is lost through repeated investigation?

| Dimension | Value |
|---|---|
| Required source events | `memory.retrieved`, `memory.reused`, `task.completed` |
| Required dimensions | query text, task_id, project_id |
| Required measurements | repeated similar queries, time between retrieval and reuse |
| Calculation | Cluster retrieval queries; compare with successful task resolution |
| Known limitations | Similarity clustering is heuristic; query text may be sanitized |
| Missing telemetry | Normalized query signatures, reuse confirmation |
| Currently reliable? | **No** — requires query fingerprinting and reuse semantics |

## PO Question 4: Which technical problems repeatedly appear across projects?

| Dimension | Value |
|---|---|
| Required source events | `memory.report_failure`, `task.blocked`, `memory.created` |
| Required dimensions | project_id, error signature, tags |
| Required measurements | failure frequency, project span |
| Calculation | Aggregate failures by normalized error signature |
| Known limitations | Error normalization requires taxonomy or embeddings |
| Missing telemetry | Standardized error codes, cross-project taxonomy |
| Currently reliable? | **No** — requires failure taxonomy |


## PO Question 5: How many tasks has MCA completed without human intervention?

| Dimension | Value |
|---|---|
| Required source events | `task.completed` |
| Required dimensions | agent_id, human_intervention_count |
| Required measurements | completed tasks with `human_intervention_count = 0` |
| Calculation | Filter `task.completed` by agent and intervention count |
| Known limitations | Intervention count must be explicitly supplied; cannot be inferred |
| Missing telemetry | Explicit human intervention counter in task boundary events |
| Currently reliable? | **No** — missing telemetry |

## PO Question 6: Which projects accumulate the most technical debt?

| Dimension | Value |
|---|---|
| Required source events | `task.blocked`, `memory.report_failure`, `memory.corrected` |
| Required dimensions | project_id, severity, age |
| Required measurements | open blockers, stale pages, failure rate |
| Calculation | Composite score per project |
| Known limitations | Severity and age scoring is subjective |
| Missing telemetry | Severity classification, debt aging |
| Currently reliable? | **No** — requires taxonomy and retention of blocked state |

## PO Question 7: Which agent is best suited to a task based on historical performance?

| Dimension | Value |
|---|---|
| Required source events | `task.completed`, `task.blocked`, `memory.reused` |
| Required dimensions | agent_id, task_category, outcome, complexity |
| Required measurements | success rate by category, reuse rate |
| Calculation | Rank agents per category |
| Known limitations | Small sample sizes; task complexity not standardized |
| Missing telemetry | Task complexity score, category taxonomy |
| Currently reliable? | **No** — not authorized to implement agent selection |

## PO Question 8: How much money are we saving by using local inference instead of commercial agents?

| Dimension | Value |
|---|---|
| Required source events | `context.usage`, `task.completed` |
| Required dimensions | agent_id, provider, model_id, duration_ms, token counts |
| Required measurements | local vs. commercial token/cost usage |
| Calculation | Local: electricity + hardware amortization; Commercial: actual pricing × usage |
| Known limitations | Local electricity and amortization must be measured; commercial pricing varies |
| Missing telemetry | Token usage for local inference, hardware/power metrics, commercial invoice data |
| Currently reliable? | **No** — cost savings cannot be fabricated |

## PO Question 9: Which Product Owner decisions remain pending?

| Dimension | Value |
|---|---|
| Required source events | `memory.created` (decision pages), `task.blocked` |
| Required dimensions | decision status, issue_id, project_id |
| Required measurements | decisions with `status=pending` |
| Calculation | Query decision pages tagged `decision` and `pending` |
| Known limitations | Requires explicit decision pages with status frontmatter |
| Missing telemetry | Standardized decision status workflow |
| Currently reliable? | **Partially** — if teams record decisions as `kind=decision` pages with status |

## Summary

- Currently reliable: raw page counts (Q2 partial), pending decisions (Q9 partial).
- Requires additional instrumentation: all others.
- No automatic agent selection or fabricated cost savings are implemented.

---

# Phase III verified evidence update (2026-12-10)

Measured against live CT640 (`platform/agent-memory-platform`, complete export via
hex-bucket scan: 321 unique events, 150 unique knowledge pages, by-agent kimi 218 /
mca 103, export_complete=true). This update reconciles the original nine questions
with verified capabilities; it does not authorize dashboard implementation.

| # | PO question | Phase III verdict (verified evidence) |
|---|---|---|
| 1 | Agent efficiency resolving Terraform problems | **Partial** — `task.completed`/`task.blocked` contracts exist (PR #368) but task-category taxonomy and human_intervention_count are not instrumented; no task events observed yet. |
| 2 | Infrastructure knowledge accumulated | **Yes** — `memory-analytics` reports knowledge_created per project and `unique_knowledge_pages` (150 verified), deduplicated by event_id. |
| 3 | Retrieval/reuse of knowledge | **Partial** — retrieval counts require event-type-filtered export (works); `memory.reused` contract exists, 0 events observed (tooling ready, clients must call `memory.confirm_reuse`). |
| 4 | Agent activity | **Yes** — `events_by_agent` verified (kimi 218 / mca 103). |
| 5 | Task outcomes / blockers | **Partial** — aggregation implemented; 0 task events observed; instrumentation pending. |
| 6 | Session durations | **Partial** — correlated start/completed pairing implemented; few paired session events observed (hooks emit them; more operational use needed). |
| 7 | Token/model consumption | **Not yet** — `context.usage` contract requires measured values; no client records them; reported as unavailable, never zero-filled. |
| 8 | Repeated technical failures | **Partial** — failure pages + QC conflict detection work; cross-project error-signature taxonomy missing. |
| 9 | Pending PO decisions | **Not yet** — decisions live in GitHub issues; a decision-page workflow would be needed. |

## Corrections to prior telemetry

Earlier dashboard-readiness samples reported ~97-100 events: those exports were
rank-limited by upstream `memory_query` (hard cap ~100/call, no cursor). The
Phase III hex-bucket export proves the true operational corpus is 321 events.
Any dataset produced before PR #371 must be treated as a lower bound, not a count.
