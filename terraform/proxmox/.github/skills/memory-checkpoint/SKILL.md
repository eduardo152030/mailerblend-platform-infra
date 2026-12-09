---
name: memory-checkpoint
description: Query available ai-memory at task start and maintain STATE.md before long steps, compaction, handoff, interruption, or completion.
---
# Memory and checkpoint

Ai-memory is currently pending and no tool name is assumed.

1. At every task start, query the available synthetic/test ai-memory with project, task, and requirement keywords. Use only exact tools exposed by the active MCP inventory. Never connect to production ai-memory or invent a memory result.
2. If unavailable, write `MEMORY: UNAVAILABLE — not queried` in `STATE.md`. This is the required fallback, not a successful memory query. When ai-memory is later configured, record query tool, timestamp, and concise returned decision IDs/paths without secrets.
3. Create/update root `STATE.md` before a long step, before compaction, at handoff, after material changes, and at completion:

```markdown
# STATE
Task: <stable task/id>
Branch/worktree: <verified values>
Status: IN_PROGRESS | BLOCKED | DONE
Memory: UNAVAILABLE — not queried | synthetic query evidence
Requirements: <immutable source identifiers>
Completed: <verified work>
Changed paths: <paths>
Tests: <exact command — PASS/FAIL/BLOCKED>
Current step: <atomic action>
Next action: <single next step>
Blockers/risks: <facts, not speculation>
```

4. Keep it short and factual. Never include tokens, environment dumps, private document contents, or credentials. Do not modify specs, tickets, roadmap decisions, or README requirements as a checkpoint mechanism.
5. On resume/handoff, read `STATE.md` before choosing work. Preserve pending notification and test obligations. A checkpoint does not prove tests, delivery, deployment, or acceptance.
