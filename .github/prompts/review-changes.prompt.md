---
name: review-changes
description: Review current changes against requirements, critical probes, spec integrity, and visible tests without editing.
argument-hint: [approved base SHA and task or PLAN.md]
agent: mca-reviewer
---
Review the complete task diff line by line against `PLAN.md` and authoritative requirements. Check spec/README tampering, unrelated changes, transaction ownership, concurrency, strict validation, suppressed writes, and error paths. Run visible tests and report exact commands/results. Return PASS only with complete evidence; otherwise hand confirmed findings to `mca-implementer`. Do not edit.
