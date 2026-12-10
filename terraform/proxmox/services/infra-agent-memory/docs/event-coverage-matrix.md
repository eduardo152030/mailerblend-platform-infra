# Event coverage matrix — infra-agent-memory

**Version:** `v1.0.0-overnight`
**Scope:** implementation status for the 14 proposed events from `docs/event-contracts.md`.

## Legend

- `implemented` — emitted by a public adapter tool or hook in this PR.
- `upstream-only` — event exists natively in `ai-memory` but has no public adapter wrapper yet.
- `partial` — emitted in some paths but lacks a dedicated contract.
- `deferred` — not implemented; follow-up PR required.

## Matrix

| # | Proposed event | Native source | Public adapter path | Status | Outcome values | Test evidence |
|---|----------------|---------------|---------------------|--------|----------------|---------------|
| 1 | `session.started` | `ObservationKind::SessionStart` | `memory.start_session`, `hooks/pre-session.sh` | implemented | `success` | `test_start_session_emits_event` |
| 2 | `session.completed` | `ObservationKind::SessionEnd` | `memory.end_session` | implemented | `completed`, `blocked`, `abandoned` | `test_end_session_events` |
| 3 | `checkpoint.created` | `WorkstreamEventKind::Checkpoint` | `memory.checkpoint` (page mode) | implemented | `success` | `test_checkpoint_event` |
| 4 | `handoff.created` | `memory_handoff_begin` / `WorkstreamEventKind::Message` | upstream tool only | upstream-only | — | `test_handoff_list` (lists native handoffs) |
| 5 | `handoff.accepted` | `memory_handoff_accept` | `memory.resume` with explicit `handoff_id` | implemented | `success`, `failure` | `test_resume_accepts_exact_handoff` |
| 6 | `memory.created` | `memory_write_page` success | `memory.save_lesson`, `memory.report_failure`, `memory.save_solution` | implemented | `success` | `test_save_lesson_event`, `test_report_failure_event` |
| 7 | `memory.updated` | `memory_patch_page` / `memory_write_page` existing path | no dedicated public tool | deferred | — | documented gap |
| 8 | `memory.corrected` | actual page correction / patch | no dedicated public tool | deferred | — | documented gap |
| 9 | `memory.retrieved` | `memory_query` / `memory_read_page` | `memory.search`, `memory.get_project_context`, `memory.get_rules` | implemented | `success` | `test_search_event`, `test_get_rules_event` |
| 10 | `memory.reused` | caller confirmation or derived evidence | no dedicated public tool | deferred | — | documented gap |
| 11 | `checkpoint.restored` | `memory_read_page` of `checkpoints/{task_id}.md` | `memory.resume` (page mode, no handoff) | implemented | `success`, `failure` | `test_resume_checkpoint_exact_task` |
| 12 | `task.completed` | successful task closure | no dedicated public tool | deferred | — | documented gap |
| 13 | `task.blocked` | `memory.report_failure` or explicit blocked outcome | `memory.report_failure` (with `blocked_task_id`), `memory.end_session` (outcome=blocked) | implemented | `blocked` | `test_report_failure_blocked_event`, `test_end_session_blocked` |
| 14 | `context.usage` | observation metadata + token counters | no public tool | deferred | — | documented gap |
| 8a | `memory.feedback` | `memory_feedback` with any signal | `memory.feedback` | implemented | `success` | `test_feedback_feedback_event` |

## Gaps and follow-ups

1. **memory.updated** — requires a public `memory.update_page` contract and a safe patch path (not a blind overwrite).
2. **memory.corrected** — requires an actual correction/patch action, not only a feedback signal.
3. **memory.reused** — requires explicit caller confirmation (`memory.confirm_reuse`) to avoid inferring reuse from unrelated reads.
4. **task.completed** — requires task-scoped contracts (`memory.complete_task`) distinct from session closure.
5. **context.usage** — requires sanitized token/observation metadata export; not built because no dashboard is in scope.
6. **handoff.created** — public adapter does not create handoffs; it only accepts existing ones by exact ID.

## Deduplication and idempotency

- `event_id` is a UUIDv4 generated per logical operation.
- Callers may pass an explicit `event_id` for retries.
- Consumers deduplicate on `(event_id)`.

## Privacy notes

- Event payloads contain metadata (path, signal, task id) — never full page bodies, credentials, or raw prompts.
- `memory.get_rules` marks rule provenance as `verified: false` because CT640 page IDs are not authoritative Git revisions.
