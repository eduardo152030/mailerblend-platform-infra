# 24-hour observation log — AI-Memory controlled rollout

**Start:** 2026-12-10T12:00:00Z
**End:** 2026-12-11T12:00:00Z
**Status:** IN_PROGRESS (do not claim full operational acceptance before completion)

## Baseline (2026-12-10T11:35Z)

- Health: HTTPS healthz UP; backend/ingress/cadvisor containers healthy.
- Resources: load avg 3.69/2.98/2.95; RAM 222/2048 MiB used; disk 1.7/9.8 GiB (18%).
- Backend container: 60.85 MiB / 1.758 GiB, 0.00% CPU.
- Backups: encrypted `.age` archives present at `/mnt/infra-agent-memory-backup` (0600, Dec 9 18:33).
- Spool backlog: 0 pending on workstation; malformed-record quarantine active.
- Regression: 120/120 tests OK on clean main `d84db6dd`.
- Fresh-process smoke: pending post-activation run (record below).

## Open gates tracked during observation

- #329 and #330 security follow-ups (OPEN, not waived).
- Operator-gated isolated restore verification.
- Codex retrospective audit when provider quota returns.

## Checkpoints

- [x] T+0 baseline + fresh-process smoke (Kimi PID 2657736 OK; MCA fresh recovery already verified post-activation)
- [ ] T+12h availability/resources/spool/auth-failure check
- [ ] T+24h final observation summary + PO sign-off

## Load analysis on 2 vCPU (Workstream H, read-only 2026-12-10T12:05Z)

- `nproc` = 2. `vmstat 2 3`: run queue 1–8, `us` 13–30%, `sy` 11–31%, `id` 16–37%, **`wa` (I/O wait) 24–29%**.
- cAdvisor (HTTP `:8085/metrics`): backend CPU total 389.8s over ~17.5h ≈ **0.6% average**; working set 64.8 MB (usage 79.5 MB); ingress 42.9s CPU.
- Interpretation: load average ~3 is driven by short bursts + guest I/O wait on the shared disk, not by ai-memory CPU saturation. **No resize or restart performed or recommended now**; keep watching `wa` at T+12h/T+24h.
