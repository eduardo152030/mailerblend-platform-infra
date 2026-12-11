# AI-Memory final acceptance matrix (2026-12-10)

Status values: PASS / FAIL / BLOCKED / NOT TESTED. Evidence column points to
reproducible artifacts. All agent work: Kimi (kimi-code 2.9.0) and MCA
(mac-coding-agent, local Qwen4). Head of stack: PR #371.

| Criterion | Status | Evidence | PR / SHA | Agent | Limitations |
|---|---|---|---|---|---|
| Native MCP integration | PASS | 27-tool catalog verified; adapter + bridge live-tested for 3 phases | #358 @ 6c87eb4f | Kimi+MCA | Codex client key delivery + live certification pending (#361) |
| Memory CRUD | PASS | tool contracts + live smoke; update/correct verify stored content | #368 @ 812a0114, #371 @ 284de4aa | Kimi | — |
| Corrections | PASS | correct_page requires verification; verified re-read | #368, #371 | Kimi | — |
| Reuse across sessions | PASS | memory.confirm_reuse; scenarios C/D with real processes | #368, genuine-agent-acceptance.md | Kimi+MCA | reuse dedup scoped to correlation id |
| Multi-project resolution | PASS | atomic single-source scope; conflict rejection; MCP entry-point tests | #371 @ 284de4aa | Kimi | — |
| AuthN/AuthZ isolation | PASS | negative authorization live (mca rejected on synth); unit + e2e | #358, #371, scenario F | Kimi+MCA | token custody = root of trust |
| Memory QC | PASS | duplicates, conflicts, unverified solutions → review candidates | #370 @ a4f6188a (MCA) | MCA | body-compare may flag versioned pages |
| Cross-agent handoff | PASS | shared handoff accepted by user:agent-mca (scenario E) | #371 + genuine-agent-acceptance.md | Kimi+MCA | handoffs private unless shared:true (documented) |
| Checkpoint/recovery | PASS (page mode) | checkpoint create/resume exact-task; collab-exercise-002 | #367/#368 | Kimi+MCA | Managed/L3 NO-GO (#311); checkpoints advisory |
| Event integrity | PASS (client-side) | HMAC envelope+payload; tamper-evident; invalid vs foreign distinguished | #367, #371 | Kimi | Server-side forgery by authorized writers not preventable (ADR-001) |
| Event idempotency | PASS | native create_only PROVEN (duplicate rejected, nothing changed); deterministic dedup | #371 live probe | Kimi | per-project scope |
| Concurrency control | PASS | expected_page_id PROVEN (stale revision rejected) | #371 live probe | Kimi | — |
| Error handling/retries | PASS | classified errors; bounded retry; durable atomic spool; drain validation | #367/#371, test_reliability.py | Kimi | — |
| Complete event export | PASS | hex-bucket scan; 321 events complete=true; incomplete states explicit | #371 @ 9d56de37 | Kimi | ~1600 events/project scan ceiling (flagged, not silent) |
| Spool replay w/o duplicates | PASS | create_only dedup + quarantine of malformed records | #371 @ 284de4aa | Kimi | — |
| Backup/restore | PASS (boundary) | restore root-only by design; operator backups on host volume | e2e-certification.md #13 | Kimi | ordinary agents cannot restore (by design, #329) |
| Agent termination → fresh recovery | PASS | scenarios A/B with distinct PIDs | genuine-agent-acceptance.md | Kimi+MCA | — |
| Project switching w/o leaks | PASS | scenario F + live multi-project suite | genuine-agent-acceptance.md, test_multi_project.py | Kimi+MCA | — |
| Session lifecycle hooks | PASS | pre/post hooks validate JSON-RPC + isError | #358, hooks smoke runs | Kimi | hooks require explicit scope env |
| Monitoring/ops readiness | PASS | healthz UP; Prometheus via CT610; resource spec documented | e2e-certification #16, production-acceptance-checklist.md | Kimi | — |
| Server-enforced ledger (attribution/append-only) | BLOCKED (not authorized) | ADR-001 analysis + isolated PoC | docs/adr/EVENT-LEDGER.md, #371 | Kimi | PO decision: Option C NOT authorized; upstream contribution preserved as future work |
| T06-P / L3 managed continuity | BLOCKED | #311 open | — | — | Not claimed; explicitly gated |
| Codex certification | BLOCKED | `agent-codex.key` WSL delivery + live `tools/list`/call | #361 register | — | quota restored 2026-12-11; operator installs key, then certify |
| Token consumption metrics | NOT TESTED (unavailable) | context.usage contract ready; no genuine provider source | #368 | — | reported null, never fabricated |

## Production readiness decision

READY_FOR_FINAL_ACCEPTANCE. All client-side capabilities are implemented,
tested (120/120 unit+integration+e2e) and demonstrated with genuine agent
processes. The conditional rollout for Kimi and MCA is **active and accepted for
daily operation** by Product Owner direction on 2026-12-11 (the 24h observation
gate is closed by PO decision). Security follow-ups #329/#330 and operator-gated
isolated restore proof remain tracked separately. Codex-specific acceptance
(#361) requires independent review of #390, PO authorization, `agent-codex.key`
delivery, and live MCP certification plus retrospective audit.

## Required PO decisions

1. Authorize merge in order #358 → #367 → #368 → #371; close #369/#370 as superseded.
2. Authorize production rollout per the checklist, or request changes.
3. Ledger: keep Option A (current) + pursue upstream contribution (Option B); Option C remains not authorized.
4. Token-consumption instrumentation: decide whether agent runtimes must report measured usage.

## Merge & rollout record (2026-12-10)

- Merged: #358 `84a0fd0b`, #367 `889ef700`, #368 `bb8ad8b7`, #371 `d84db6dd`. Clean main: 120/120 OK.
- Production readiness: **CONDITIONAL ROLLOUT ACTIVE** — 24h observation started 2026-12-10T12:00Z.
- Full operational acceptance NOT yet claimed: requires 24h observation + open security gates #329/#330 + operator restore proof.

## Project adoption closeout (2026-12-10)

- Approved scopes P1–P7 provisioned & verified; MCA launcher pinned (`AI_MEMORY_AGENT=mca`, `AI_MEMORY_CONFIG_DIR`).
- Bootstrap + 11 historical candidates ingested (`hist-kimi-01..04`, `hist-mca-01..07`); `hist-mca-08` deferred pending `gestorias` repo verification.
- Security finding #329 (auto-project-creation) tracked openly; 24h observation ongoing.
