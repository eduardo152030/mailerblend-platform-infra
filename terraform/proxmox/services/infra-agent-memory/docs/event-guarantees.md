# Event guarantees — infra-agent-memory (#359)

**Version:** `v1.0.1-overnight`
**Scope:** authenticated attribution, deterministic context resolution, idempotency,
integrity, delivery failure handling and schema validation for adapter-emitted events.

## Capability summary

| Capability | Implementation | Limitation |
|---|---|---|
| Authenticated attribution | `attribution: {agent_id, source: token_file, trust: authenticated}` when a native token is loaded; otherwise `trust: unverified` | Server-side writers with project access can still author arbitrary pages; attribution is only as strong as token custody |
| Deterministic scope resolution | arguments > `AI_MEMORY_*` env > `.ai-memory.toml` (via `bin/memory-resolve`) | `.ai-memory.toml` is client-side context, not a security boundary |
| Stable canonical project identifiers | `canonical_project_id = "proj-" + sha256("ws/proj")[:16]` (lowercased, trimmed) | Identifier is deterministic, not registered centrally |
| Event idempotency | `event_exists` precondition on `_events/<event_id>.md`; duplicate emits skipped | Check-then-write is not atomic under concurrent writers |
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

## Documented limitation

True append-only, tamper-proof event integrity cannot be achieved with the current
architecture: any agent authorized to a project can write arbitrary `_events/*` pages.
The HMAC provides transport/storage-read tamper evidence for adapter-produced events
only. A server-enforced event ledger (tracked separately) would be required for
strong integrity; it is out of scope for this PR.
