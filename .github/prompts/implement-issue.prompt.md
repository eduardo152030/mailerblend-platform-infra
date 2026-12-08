---
name: implement-issue
description: Plan an issue or approved requirement, then offer the guarded implementation handoff.
argument-hint: [issue URL, requirement path, or task description]
agent: mca-planner
---
Investigate the requested task without implementing it. Query synthetic ai-memory if available, otherwise record the unavailable-memory fallback. Write a compact `PLAN.md` mapping every immutable requirement to code steps, critical probes, visible test commands, and acceptance evidence. Checkpoint `STATE.md`. Never change requirement text or code. Finish with the `mca-implementer` handoff.
