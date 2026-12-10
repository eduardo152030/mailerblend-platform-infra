# ADR-001: Server-enforced event ledger for infra-agent-memory

**Status:** Proposed (research + isolated PoC only; no production infrastructure authorized)
**Date:** 2026-12-10
**Context:** Phase III Workstream F

## Problem

Client-side event envelopes cannot enforce: server-verified actor attribution,
append-only storage, or trusted timestamps. Any project-authorized writer can
forge `_events/*` pages (see `docs/event-guarantees.md` residual guarantees).

## Options compared

| Option | Actor attribution | Append-only | Atomic idempotency | Complete export | Cost / risk |
|---|---|---|---|---|---|
| A. Native ai-memory as-is (pages + HMAC) | token-backed, unverified | No (delete/overwrite possible) | `create_only` per page | hex-bucket scan, complete to ~1600/project | Zero new infra; residual guarantees documented |
| B. Upstream extension/contribution (event log in ai-memory) | server-verified if upstream signs | Yes if accepted | transactional | query API | Depends on upstream maintainer; timeline unknown; contribution effort |
| C. Server-enforced append-only event storage (new module alongside ai-memory) | server-authenticated actor from mTLS/API key | Yes (append-only table, hash-chained) | unique event_id constraint | cursor API | New component to operate; violates "no new service" until approved; backup/retention duties |
| D. Periodic signed event snapshots (hash-chain anchors in Git) | Git-signed anchor | Tamper-evident, not append-only | n/a | n/a | Cheap; only detection, not prevention |

## Recommendation

Keep Option A now (client HMAC + `create_only` + documented residual guarantees).
Track Option B as the preferred long-term path (upstream contribution), with
Option D as an optional cheap detection layer. Revisit Option C only with explicit
PO approval for new infrastructure.

## Isolated proof-of-concept (no production impact)

`bin/ledger-poc` demonstrates a local append-only hash-chained event log
(research artifact only; not wired to CT640):

```bash
python3 bin/ledger-poc demo
```

It shows the data model an upstream/server ledger would need: sequence, prev_hash,
server_actor, server_timestamp, event canonical JSON.
