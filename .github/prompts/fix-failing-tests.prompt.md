---
name: fix-failing-tests
description: Diagnose and fix failing visible tests without weakening assertions or changing requirements.
argument-hint: [exact failing command and approved task scope]
agent: mca-implementer
---
Read `PLAN.md`, `STATE.md`, and the first relevant failure. Query synthetic ai-memory if available or record the fallback. Checkpoint before investigation. Make the smallest in-scope code fix; never change specs, README requirements, hidden tests, or assertions to hide a bug. Rerun the affected test and planned visible suite, then report exact results and hand off to `mca-reviewer`.
