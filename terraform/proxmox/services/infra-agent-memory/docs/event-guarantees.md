# Event guarantees — infra-agent-memory (#359)

**Version:** `v1.0.1-overnight`
**Scope:** authenticated attribution, deterministic context resolution, idempotency,
integrity, delivery failure handling and schema validation for adapter-emitted events.

## Capability summary

| Capability | Implementation | Limitation |
|---|---|---|
| Authenticated attribution | `attribution: {agent_id, source: token_file, verified: false}`; `telemetry_trust: token_backed` when a native token is loaded, else `unverified`. Token possession proves custody, NOT verified identity | True server-verified actor attribution requires a server-enforced ledger (see ADR EVENT-LEDGER) |
| Deterministic scope resolution | arguments > `AI_MEMORY_*` env > `.ai-memory.toml` (via `bin/memory-resolve`) | `.ai-memory.toml` is client-side context, not a security boundary |
| Stable canonical project identifiers | `canonical_project_id = "proj-" + sha256("ws/proj")[:16]` (lowercased, trimmed) | Identifier is deterministic, not registered centrally |
| Event idempotency | Atomic via native `create_only: true` on `memory_write_page` (server rejects duplicates); `event_exists` is a fast-path hint only; updates/corrections use `expected_page_id` optimistic concurrency | Residual: idempotency is per project scope; cross-scope dedup is a consumer concern |
| Correlation propagation | `correlation_id` and optional `causation_id` accepted by all tools and copied into envelopes | Consumers must propagate IDs explicitly |
| Integrity / tamper detection | HMAC-SHA256 over canonical envelope JSON, keyed by SHA-256 of the agent token; `verify_envelope()` helper | Does not protect against server-side tampering by authorized writers; proves adapter-produced events were not altered in transport/storage-read path |
| Delivery failure handling | Bounded retry (3 attempts, 1s/2s/4s backoff), then durable local spool under `~/.cache/infra-agent-memory/event-spool/` | Spool is local to the client host; drained via `memory-events --drain-spool` |
| Trusted vs unverified telemetry | `telemetry_trust: authenticated | unverified` envelope field | — |
| Sanitized metadata | No raw search queries, prompts or credentials in payloads | — |
| Schema validation | `validate_event_envelope()` enforces required fields, schema version, outcome enum and ISO-8601 timestamp | Lightweight validator, not full JSON Schema |

## New envelope fields (v1.0.1)

```json
{
  "canonical_project_id": "proj-7be0256a1c2d3e4f",
  "causation_id": "optional-parent-event-or-cause",
  "attribution": {"agent_id": "kimi", "source": "token_file", "trust": "authenticated"},
  "telemetry_trust": "authenticated",
  "integrity": {"alg": "HMAC-SHA256", "value": "..."}
}
```

## Spool lifecycle

1. `emit_event` retries a failed write 3 times with bounded backoff.
2. After the final failure the event is written to the local spool.
3. `memory-events --drain-spool` resends spooled events and removes delivered records.

## Residual guarantees that cannot be enforced client-side (B10)

1. **Server-verified actor attribution**: any project-authorized writer can author arbitrary `_events/*` pages, including forged `agent_id`. HMAC proves adapter-produced events were unaltered; it does not prevent server-side forgery by authorized writers.
2. **Append-only storage**: pages can be edited or deleted by authorized writers upstream (`memory_delete_page`, overwrite). No client mechanism can prevent this.
3. **Complete export at arbitrary scale**: the hex-bucket scan is complete up to ~1600 events per project (100 cap x 16 buckets, 256 at depth 2); beyond that, buckets at the cap are flagged incomplete, not silently truncated.
4. **Token custody**: a stolen token emits `token_backed` telemetry indistinguishable from the legitimate agent until revoked server-side.
5. **Clock trust**: timestamps are client-generated; server-side observation timestamps are not exposed via the query API.

A server-enforced event ledger would resolve 1, 2 and 5; see `docs/adr/EVENT-LEDGER.md`.

