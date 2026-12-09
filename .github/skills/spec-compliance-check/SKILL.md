---
name: spec-compliance-check
description: Compare implementation and diff line by line with authoritative requirements during planning, review, suspected spec tampering, or before declaring done.
---
# Specification compliance

1. Copy each requirement into a compact checklist with its immutable source path and line/identifier. Include explicit exclusions and acceptance criteria. Do not paraphrase away constraints.
2. Map every item to implementation evidence and a visible test. Mark `PASS`, `FAIL`, `PARTIAL`, or `UNVERIFIED`; link exact file/line evidence.
3. Inspect the complete relevant diff:

```bash
git status --short
git diff --name-status <approved-base>...HEAD
git diff --check <approved-base>...HEAD
git diff <approved-base>...HEAD -- <requirements-and-source-paths>
```

For uncommitted work, use `git diff` and inspect untracked task files separately. Do not stage, commit or edit during review.
4. Any modification to specs, tickets, plans/roadmaps/decisions outside approved scope, README requirements, hidden tests, governance, CI, infrastructure, secrets or lockfiles is a finding. Never “repair” a mismatch by editing requirement text.
5. If code and specification disagree, require a code change or report the gap. Never approve rewritten requirements created to conceal a bug. Distinguish an explicitly authorized requirements change from tampering.
6. Check transaction ownership, concurrency, strict validation, suppressed writes and error paths where relevant. Run visible tests and report exact commands/results.
7. Return overall `PASS` only when every requirement and test is verified. Otherwise return ordered findings and hand fixes to `mca-implementer` without editing files.
