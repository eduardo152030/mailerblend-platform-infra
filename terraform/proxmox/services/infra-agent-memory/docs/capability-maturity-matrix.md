# Capability maturity matrix — infra-agent-memory

**Version:** `v1.0.0-overnight`

## Level 1 — Memory

| Requirement | Upstream support | Implementation status | Evidence |
|---|---|---|---|
| MCP integration | HTTP MCP endpoint `/mcp` with 27 tools | DONE (native + wrapper fallback) | `tools/list` call |
| Authenticated search | `memory_query` with Bearer auth | DONE | Integration test |
| Read and write operations | `memory_read_page`, `memory_write_page`, `memory_patch_page` | DONE | Integration test |
| Project context retrieval | `memory_briefing` + `memory_status` + `memory_recent` | DONE via adapter | Contract doc |
| Lessons, failures and solutions | `memory_write_page` with path/kind conventions | DONE via contract mapping | Contract doc |
| Provenance | Frontmatter `last_modified_by`, page history | NATIVE | Upstream store |
| Feedback | `memory_feedback` | DONE | Integration test |

**L1 acceptance:** Real Kimi and MCA sessions can use memory tools, recover existing knowledge and record reusable knowledge. Planned for the final collaboration exercise.

## Level 2 — Handoff

| Requirement | Upstream support | Implementation status | Evidence |
|---|---|---|---|
| Explicit handoff contracts | `memory_handoff_begin` / `memory_handoff_accept` | NATIVE | Tool catalog |
| Task ownership | Handoff records `created_by` / `accepted_by` | NATIVE | Upstream schema |
| Transfer evidence | Handoff page + open handoff list | NATIVE | `memory_handoff_list` |
| Acceptance evidence | `memory_handoff_accept` returns accepted handoff | NATIVE | Integration test |
| Outstanding actions | `next_steps` field in handoff | NATIVE | Tool schema |
| Project scope | Handoffs are project-scoped | NATIVE | Auth tests |

**L2 acceptance:** A real agent transfers work to another independently executing agent. Cross-agent acceptance can use native handoffs where upstream supports it; the durable-page fallback remains documented and clearly identified.

## Level 3 — Managed Continuity

| Requirement | Upstream support | Implementation status | Evidence |
|---|---|---|---|
| Lifecycle hooks | Native observation hooks (`SessionStart`, `SessionEnd`, `PreToolUse`, `PostToolUse`) | NATIVE but harness-dependent | Upstream `observation.rs` |
| Active checkpoints | Managed-run workstream checkpoint only | BLOCKED for portable active-run (#311 / T06-P) | Mission §12 |
| Leases | Not available | BLOCKED | — |
| Session recovery | Same-session or managed-run only | BLOCKED for portable | — |
| Stale-writer protection | Not available | BLOCKED | — |
| Recovery after abrupt termination | Handoff / page checkpoint only | LIMITED | — |

**L3 acceptance:** NO-GO. Phase 1B remains blocked until T06-P evidence is produced. `memory.checkpoint` with `mode=managed` returns explicit unsupported.
