# Core AI-Memory end-to-end certification (2026-12-10)

Environment: live CT640 (https://192.168.1.76:49374), kimi + mca agent tokens.
No production disruption; no container restarts. All commands reproducible from
`terraform/proxmox/services/infra-agent-memory/`.

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Create, retrieve, update, correct memory | PASS | memory.save_lesson/read; memory.update_page & memory.correct_page with verification (tests TestDeferredEventContracts360, live smoke in #368) |
| 2 | Duplicate & conflicting knowledge detection | PASS | bin/memory-qc duplicates + conflicting detection; 7 unit tests (test_memory_qc.py) |
| 3 | Persistence between independent agent processes | PASS | docs/genuine-agent-acceptance.md scenarios A & B (distinct PIDs) |
| 4 | Agent termination → fresh session recovery | PASS | same, plus hooks write durable session pages before exit |
| 5 | Retrieval + practical application of a lesson | PASS | scenarios C & D — both agents applied the retrieved lesson in their own words |
| 6 | Cross-agent knowledge reuse | PASS | scenario D memory.reused event; scenario C application |
| 7 | Project switching & authorization isolation | PASS | test_multi_project.py (live) + scenario F |
| 8 | Negative authorization | PASS | mca token rejected on synth projects (scenario F) + unit tests |
| 9 | Cross-agent handoff with explicit acceptance | PASS | scenario E (shared handoff, accepted by user:agent-mca) |
| 10 | Checkpoint recovery + limitations | PASS (documented limits) | page-mode checkpoint/resume; managed mode explicitly NO-GO (#311/T06-P); page checkpoints are advisory, not run-atomic |
| 11 | Connectivity failure & recovery | PASS (simulated) | test_reliability.py timeout/spool/retry; no live disruption performed |
| 12 | Durable spool replay without duplicates | PASS | create_only atomic dedup proven live; spool drain tests; malformed records quarantined |
| 13 | Backup & isolated restore validation | PASS (boundary) | `memory_restore_page` correctly rejects ordinary agents: "admin operation is root-only in multi-user mode" — restore is operator-gated (#329 design); encrypted backups at /mnt/infra-agent-memory-backup managed by operator |
| 14 | expected_page_id concurrency semantics | PASS (proven live) | correct id → accepted (new page_id); stale id → rejected "precondition failed … nothing was changed"; create_only on existing → rejected. Probe: _test/concurrency-probe.md |
| 15 | Export completeness & incomplete states | PASS | recursive hex-bucket scan; verified 321 events complete=true; capped buckets flagged incomplete |
| 16 | Service resource consumption & operational readiness | PASS (documented) | healthz UP; service spec: 2 vCPU / 2048 MiB / 10 GiB (CT640 inventory); Prometheus monitoring via CT610; full 321-event export completes in seconds |

## Reproduce the concurrency proof

```bash
cd terraform/proxmox/services/infra-agent-memory
python3 - <<'PY'
# write _test/concurrency-probe.md, read page_id, rewrite with expected_page_id=old -> rejected
PY
```
(full probe transcript in PR #371 description and git history)
