# 19 — AI-Memory client integration (Kimi & MCA)

## Scope

Daily engineering memory on CT640 (`ai-memory` v3.7.4). Client-side integration
only; do not modify CT640 server infrastructure, PVE credentials or #311/T06-P.

## Daily workflow

1. **Session start:** set `AI_MEMORY_AGENT` (kimi|mca) and `AI_MEMORY_CONFIG_DIR`
   if the client sandbox changes `$HOME`. Call `memory.start_session` and
   `memory.get_project_context` for the active project. Resolve scope atomically
   (all arguments, or all env vars, or `.ai-memory.toml` — never mixed).
2. **Before investigating:** `memory.search` for prior lessons/solutions. Use
   `memory.get_rules` as advisory context only; authoritative rules remain Git
   `.clinerules` merged via PR.
3. **Persist knowledge:** save verified lessons/solutions via the adapter
   (`memory.save_lesson`, `memory.save_solution` with `evidence_reference`),
   record failures/blockers with `memory.report_failure`, and call
   `memory.confirm_reuse` (`confirmed: true`) only when a page was actually used.
4. **Continuity:** page checkpoints via `memory.checkpoint`; cross-agent baton
   passes use native `memory_handoff_begin` with `shared: true` and
   `memory.resume` with explicit `handoff_id`. L3 managed mode stays gated.
5. **Close:** `memory.end_session` with outcome completed/blocked/abandoned.
   Never share tokens across agents or use root credentials for memory writes.

## Rollback

If degradation occurs, stop calling the adapter/hooks and revert the rollout
commit; never delete undelivered spool records.
