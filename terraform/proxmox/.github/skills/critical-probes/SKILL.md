---
name: critical-probes
description: Probe transaction ownership, concurrency, strict validation, suppressed writes, and error paths for persistence, API, workflow, database, or asynchronous changes.
---
# Critical behavior probes

Apply every relevant probe to the changed code and tests. Record evidence or `N/A` with a concrete reason.

- **Transaction ownership:** identify who opens, commits, rolls back, and closes the transaction/session. Verify nested helpers do not commit unexpectedly, rollback covers exceptions, locks have the intended scope, and no write escapes the transaction.
- **Concurrency:** test competing writers/workers, unique constraints, compare-and-swap/revision guards, leases and idempotency keys. Verify one logical winner and no lost update, duplicate side effect, stale overwrite, or cross-project interference.
- **Strict validation:** reject unknown fields, wrong types, oversized bodies, malformed encodings, invalid identities and destination overrides. Check boundary values and stable error statuses; never silently coerce invalid security fields.
- **Suppressed writes:** for `RAISE(IGNORE)`, `INSERT OR IGNORE`, `ON CONFLICT DO NOTHING`, upserts and duplicate short-circuits, prove suppressed writes are detected. Do not report success when zero rows were written unless idempotent replay is explicitly verified.
- **Error paths:** exercise timeout before/after side effects, malformed responses, 4xx/409/429/5xx, cancellation, retry and recovery. An ambiguous outcome must be reconciled, not blindly retried.
- **Evidence:** use synthetic data and visible tests. Include failure assertions and inspect persisted state, not just return values. Never change specs, hidden tests or assertions to hide a defect.
- **Closeout:** checkpoint findings in `STATE.md`, run exact visible commands, and report unresolved critical probes as `BLOCKED` rather than implying full acceptance.
