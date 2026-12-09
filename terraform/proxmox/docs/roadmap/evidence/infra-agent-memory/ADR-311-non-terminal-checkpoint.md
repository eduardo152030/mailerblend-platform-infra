# ADR: non-terminal checkpoint operation for managed workstreams (#311)

## Status

Proposal — awaiting upstream review.

## Context

`akitaonrails/ai-memory` v3.7.4 exposes the following managed-run HTTP routes
(source: `crates/ai-memory-hooks/src/workstream.rs`, tag `v3.7.4`):

- `POST /workstream/runs` — prepare a new managed run.
- `GET /workstream/runs/{run_id}` — status.
- `POST /workstream/runs/{run_id}/heartbeat` — renew lease.
- `POST /workstream/runs/{run_id}/cancel` — cancel.
- `POST /workstream/runs/{run_id}/context` / `.../accept` — context handoff.
- `POST /workstream/runs/{run_id}/link` — link run to existing session.
- `POST /workstream/runs/{run_id}/finish` — finalize run (terminal).
- `POST /workstream/runs/{run_id}/recover/finish` — owner-authorized recovery
  finalization (terminal).

A managed run can stream incremental events (`complete=false`) through the
finish path, but the ledger `checkpoint` event is only emitted when a run is
finalized. There is no route that persists a durable checkpoint **while keeping
the run active and the lease held**. This blocks long-lived cross-agent sessions
that need to fence partial progress without ending the run.

## Goal

Propose an upstream-compatible `POST /workstream/runs/{run_id}/checkpoint`
operation that:

1. Preserves the active run and its active lease.
2. Appends a new `checkpoint` event to the run ledger.
3. Flushes all buffered observations/events to durable storage atomically.
4. Maintains generation/sequence fencing so a later `finish` cannot overwrite a
   newer checkpoint.
5. Is idempotent for duplicate checkpoint IDs.
6. ACKs the caller only after the checkpoint is fsync-durably persisted, then
   tolerates a graceful (SIGTERM) or forced (SIGKILL) process exit without loss.

## Proposed API

### Request

```http
POST /workstream/runs/{run_id}/checkpoint
Authorization: Bearer <root-or-run-owner-token>
Content-Type: application/json

{
  "checkpoint_id": "uuid-v4-or-lexicographic-token",  // client-supplied, idempotency key
  "events": [                                         // optional incremental events
    {"kind": "...", "...": "..."}
  ],
  "force_flush": false                                // default false
}
```

### Response

```http
200 OK
{
  "run_id": "...",
  "checkpoint_id": "...",
  "sequence": 42,
  "checkpointed_at": "2026-12-09T15:00:00Z"
}
```

### Errors

- `401` / `403` — auth failure (same as other run mutations).
- `404` — run not found or not owned by caller.
- `409` — `checkpoint_id` already used with a different payload (idempotency
  conflict).
- `410` — run already finished or cancelled.
- `422` — invalid payload.
- `503` — checkpoint writer temporarily saturated; caller retries with backoff.

## Semantics

1. **Lease preservation.** The checkpoint must not release the run lease; a
   subsequent `heartbeat` should succeed without re-acquisition.
2. **Atomic persistence.** The server writes the checkpoint event and any
   supplied events in the same store transaction used by `finish`. On success,
   the checkpoint is visible to `run_status` and future `finish` calls.
3. **Generation fencing.** Each checkpoint increments a monotonic run sequence.
   A `finish` request carrying an older sequence must be rejected with `409`
   (or transparently promoted if the implementation chooses).
4. **Idempotency.** Repeating the same `checkpoint_id` with the same payload
   returns the stored result. A different payload for the same id returns `409`.
5. **Durability ACK.** The server returns `200` only after the WAL/fsync of the
   checkpoint transaction. A crash after ACK but before response bytes reach the
   client is safe because the caller can re-query status or retry with the same
   `checkpoint_id`.
6. **SIGKILL safety.** Like `finish`, the operation uses atomic temp-file
   rename/transaction commit so an incomplete checkpoint leaves no partial state.

## Compatibility

- New route is purely additive; existing `finish` and `recover/finish` behavior
  is unchanged.
- Clients that do not call checkpoint continue to work exactly as before.
- The ledger event schema already supports a `checkpoint` event type (used at
  finish); this proposal only allows emitting it without terminal status.

## Reproduction

See `checkpoint-gap-repro.sh` in this directory. It starts an isolated
ai-memory v3.7.4 container, creates a managed run, and shows that
`POST /workstream/runs/{run_id}/checkpoint` returns `404` (route not found),
confirming the gap.

## References

- Upstream issue: https://github.com/eduardo152030/mailerblend-platform-infra/issues/311
- ai-memory v3.7.4 workstream router source:
  `crates/ai-memory-hooks/src/workstream.rs` (lines 81–97)
