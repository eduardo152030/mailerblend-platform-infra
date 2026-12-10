# Upstream capability matrix — ai-memory v3.7.4

Generated from the deployed CT640 tool catalog and the pinned upstream source at
`https://github.com/akitaonrails/ai-memory` tag `v3.7.4`.

## Native tool catalog

CT640 exposes **27 MCP tools** on `/mcp` over HTTPS.

| # | Native tool | Category | Verified evidence |
|---|-------------|----------|-------------------|
| 1 | `memory_auto_improve` | consolidation | `tools/list` schema + upstream `crates/ai-memory-store/src/auto_improve.rs` |
| 2 | `memory_briefing` | context | `tools/list` + upstream `server.rs` |
| 3 | `memory_consolidate` | consolidation | `tools/list` + upstream `ai_memory_consolidate` crate |
| 4 | `memory_delete_page` | write | `tools/list` |
| 5 | `memory_explore` | context | `tools/list` |
| 6 | `memory_feedback` | feedback | `tools/list` |
| 7 | `memory_forget_sweep` | lifecycle | `tools/list` |
| 8 | `memory_handoff_accept` | handoff | `tools/list` |
| 9 | `memory_handoff_begin` | handoff | `tools/list` |
| 10 | `memory_handoff_cancel` | handoff | `tools/list` |
| 11 | `memory_handoff_list` | handoff | `tools/list` |
| 12 | `memory_install_self_routing` | install | `tools/list` |
| 13 | `memory_lint` | audit | `tools/list` |
| 14 | `memory_message_cancel` | inbox | `tools/list` |
| 15 | `memory_message_list` | inbox | `tools/list` |
| 16 | `memory_message_pop` | inbox | `tools/list` |
| 17 | `memory_message_send` | inbox | `tools/list` |
| 18 | `memory_patch_page` | write | `tools/list` |
| 19 | `memory_query` | search | `tools/list` + active tests |
| 20 | `memory_read_page` | read | `tools/list` + active tests |
| 21 | `memory_read_session_observations` | audit | `tools/list` |
| 22 | `memory_recent` | read | `tools/list` |
| 23 | `memory_resolve_write_target` | write | `tools/list` |
| 24 | `memory_restore_page` | admin | `tools/list` |
| 25 | `memory_status` | status | `tools/list` |
| 26 | `memory_write_page` | write | `tools/list` + active tests |
| 27 | `memory_write_pages_batch` | write | `tools/list` |

Resources and prompts catalogs are empty on the deployed instance.

## Proposed public tool mapping

| Proposed capability | Native capability | Exact upstream tool / API | Classification | Verified evidence | Compatibility gap | Proposed implementation | Security implications | Acceptance test |
|---|---|---|---|---|---|---|---|---|
| `memory.search` | Full-text wiki search | `memory_query` | `NATIVE_WITH_MAPPING` | `tools/list` schema, live query returns hits with `path`, `title`, `snippet` | Result shape differs; needs pagination normalization | Wrapper translates `query`, `limit`, `project`/`workspace` to `memory_query` arguments | Auth enforced server-side; never forward root token; scope required | Run authenticated `memory.search` and verify hits contain only authorized project pages |
| `memory.get_project_context` | Structured snapshot + counts + recent pages | `memory_briefing`, `memory_status`, `memory_recent` | `NATIVE_WITH_MAPPING` | `tools/list` for all three; `memory_briefing` returns lifetime/7-day/30-day windows | No single atomic call; client must aggregate | Adapter calls the three native tools and returns a unified context object | Same scopes as read tools; no extra privileges | Verify context contains project stats, recent pages and no cross-project data |
| `memory.get_rules` | Query/read rule pages under `_rules/` | `memory_query` with `path:_rules/`, `memory_read_page` | `NATIVE_WITH_MAPPING` | Upstream supports path-prefix queries and `_rules/` convention | Rule precedence across workspaces not automatic | Adapter queries `_rules/` prefix then reads each rule page; returns provenance | Rules are project-scoped; do not expose global rules unless explicitly shared | Retrieve a known `_rules/` page and verify provenance fields |
| `memory.save_lesson` | Write durable wiki page | `memory_write_page` with `kind=fact` or `kind=rule` | `NATIVE_WITH_MAPPING` | `memory_write_page` schema supports `kind`, `tags`, `path`, `title`, `body` | No explicit "lesson" kind; semantics carried by path/kind/tags | Map to `memory_write_page`; recommend path `lessons/<id>.md` and tag `lesson` | Write auth by project; content sanitized upstream | Write a lesson, read it back, verify frontmatter author |
| `memory.report_failure` | Record failure context | `memory_write_page` (gotcha/decision) + observation | `REQUIRES_INSTRUMENTATION` | `memory_write_page` exists; observations capture tool outcomes | No dedicated failure tool; no failure event emitted today | Write a `failures/<id>.md` page; emit `task.blocked` or `memory.created` event on success | Do not store secrets or full prompts; redact tokens | Record failure and verify event export contains sanitized failure entry |
| `memory.save_solution` | Write verified solution | `memory_write_page` with `kind=decision` or `fact` | `NATIVE_WITH_MAPPING` | `memory_write_page` schema | Same as lesson | Map to `memory_write_page`; path `solutions/<id>.md`; require evidence reference | Provenance required; do not auto-execute stored commands | Write solution, read back, verify evidence_reference in frontmatter |
| `memory.checkpoint` | Save active task state | `memory_handoff_begin` (cross-agent snapshot) or `memory_write_page` (page checkpoint) | `REQUIRES_ADAPTER` | Upstream handoffs are single-use cross-session; managed workstream checkpoint exists only for `ai-memory run` harnesses | Not a portable active-run checkpoint; T06-P unchanged | Adapter exposes `memory.checkpoint` with explicit semantics: if project-scoped page checkpoint, write `checkpoints/<id>.md`; if managed continuity requested, return `UNSUPPORTED` | Do not claim L3 semantics; no root credentials | Call `memory.checkpoint`, verify page created; call managed mode and verify explicit unsupported |
| `memory.resume` | Recover latest work state | `memory_handoff_accept`, `memory_recent`, `memory_read_page` | `REQUIRES_ADAPTER` | Handoffs and recent pages are native | Managed session recovery not available | Adapter returns latest handoff or recent checkpoint page; managed resume returns `UNSUPPORTED` | Same read scope; no cross-project leakage | Resume returns only authorized project state |
| `memory.feedback` | Record usefulness feedback | `memory_feedback` | `NATIVE_WITH_MAPPING` | `tools/list` exposes `helpful`/`not_helpful`/`outdated` | — | Direct pass-through with path and rating | Authenticated; rate-limited if needed | Submit feedback and verify salience update |
| `memory.end_session` | Complete session and record outcome | Observation `SessionEnd` + `memory_write_page` outcome page | `REQUIRES_INSTRUMENTATION` | Upstream hooks record observations; no explicit outcome tool | No direct session-outcome tool | Adapter writes a `sessions/<id>/outcome.md` page and emits `session.completed` event if instrumentation enabled | Outcome must not override official instructions | End session and verify outcome page + event |

## Events / audit capabilities

Upstream already persists:

| Upstream artifact | What it records | Maps to proposed event |
|---|---|---|
| `ObservationKind::SessionStart` / `SessionEnd` | Hook-based session lifecycle | `session.started`, `session.completed` |
| `ObservationKind::PreToolUse` / `PostToolUse` | Tool invocation and result | `memory.retrieved`, `memory.created` (when write tool) |
| `ObservationKind::UserPrompt` / `Stop` / `Notification` | Native transcript events | `context.usage` (metadata only) |
| `WorkstreamEventKind::Checkpoint` | Managed-run checkpoint boundary | `checkpoint.created` (managed scope only) |
| `WorkstreamEventKind::Message` | Cross-project inbox message | `handoff.created` when used for handoff |
| `WorkstreamEventKind::ToolCall` / `ToolResult` | Historical evidence | `task.completed`, `task.blocked` (with outcome instrumentation) |
| `AutoImproveProposalEvent` | Auto-improve staged/approved/rejected | `memory.updated`, `memory.corrected` |

**Gap:** no server-side event envelope with `correlation_id`, `project_id`, `agent_id` etc. Additional instrumentation is required for the dashboard-ready event model.

## Multi-project / workspace

Upstream natively supports `workspace` + `project` parameters on every project-scoped tool. The deployed instance creates users per agent; project authorization is enforced by the upstream store (verified via negative tests in this workstream). The platform is therefore multi-project capable at the storage layer; the remaining work is client-side scope resolution and governance.




## Memory quality governance capabilities

| Proposed capability | Native capability | Exact upstream tool / API | Classification | Verified evidence | Compatibility gap | Proposed implementation | Security implications | Acceptance test |
|---|---|---|---|---|---|---|---|---|
| Memory Inspector | Read page / observations | `memory_read_page`, `memory_read_session_observations` | `NATIVE` | `tools/list` | Session observations are raw and sanitized | Direct tool use; prefer `memory_read_page` for durable content | No credential exposure in retrieved content | Read a page and verify body + provenance |
| Provenance | Page frontmatter + history | `memory_read_page`, `memory_query` | `NATIVE_WITH_MAPPING` | Frontmatter includes `last_modified_by` and timestamps | No single provenance API | `memory.get_rules` and all writes include source metadata | Provenance must not be forged by client | Verify `last_modified_by` matches authenticated agent |
| Memory Correction | Patch / rewrite + feedback | `memory_patch_page`, `memory_write_page`, `memory_feedback` | `NATIVE_WITH_MAPPING` | `memory_feedback` supports `wrong`/`stale`; patch requires `expected_page_id` | No automatic correction workflow | Expose correction through `memory.feedback` and `memory.save_solution` with evidence | Corrections require write access; `wrong` flags reviewed by `memory_lint` | Flag a page as wrong and verify lint report |
| Conflict Detection | Lint + search | `memory_lint`, `memory_query` | `REQUIRES_INSTRUMENTATION` | `memory_lint` detects stale/duplicate titles and broken refs | No native contradiction detector | Adapter queries similar titles/tags and surfaces conflicts | Do not auto-delete conflicting pages | Run `memory_lint` and inspect findings |
| Stale Memory | Lint + sweep + feedback | `memory_lint`, `memory_forget_sweep`, `memory_feedback` | `NATIVE_WITH_MAPPING` | `signal: stale` lowers retention; sweep applies TTL | Stale detection not automatic | Combine feedback, lint and sweep policies | Sweep respects TTL and project isolation | Mark page stale and verify retention impact |
| Usage Tracking | Feedback + reuse events | `memory_feedback`, explicit reuse confirmation | `REQUIRES_INSTRUMENTATION` | `helpful`/`not_helpful` signals | No automatic reuse detection | `memory.feedback` for explicit signal; `memory.reused` event when caller confirms | Do not fabricate reuse | Submit feedback and verify event export |
| Deduplication | Resolve target + search | `memory_resolve_write_target`, `memory_query` | `NATIVE_WITH_MAPPING` | `memory_resolve_write_target` preflights existing page | Does not auto-merge duplicates | Adapter searches before writing and uses preconditions | Prevents accidental overwrites | Search before write returns existing similar page |
| Access Control | Project/workspace scoping + per-agent tokens | All project-scoped tools + native auth | `NATIVE` | Auth tests | Same as multi-project section | Enforce `workspace`/`project` and per-agent tokens | No root token for ordinary reads/writes | Negative project auth test |
| Memory Lifecycle | TTL + sweep | `memory_forget_sweep`, frontmatter `expires_at` | `NATIVE_WITH_MAPPING` | `tools/list` schema | Lifecycle events not emitted today | Instrument `lifecycle.*` events around sweep | Sweep must preserve project isolation | Configure TTL and verify sweep behavior |
| Human Approval | Auto-improve approval + PR workflow | `memory_auto_improve`, GitHub PRs | `REQUIRES_ADAPTER` | `memory_auto_improve` supports `require_approval` and `require_approval_prefixes` | Not a general approval gate | Critical `_rules/` changes go through PR; optional auto-improve pending prefix | Do not auto-approve high-impact rules without review | Enable `require_approval_prefixes=["_rules/"]` and verify pending state |

See also `memory-quality-control.md` for the full quality process.
