# Production acceptance checklist & rollback plan — infra-agent-memory

## Pre-merge gates (PO authorization required)

- [ ] Independent review approved for #358 → #367 → #368 → #371 (merge order).
- [ ] #369/#370 disposition recorded (integrated in #371; close as superseded).
- [ ] Codex retrospective audit executed when quota returns (register: #361).
- [ ] T06-P / L3 managed continuity: still gated on #311; no claims made.

## Security & operations evidence

- [x] Per-agent native tokens (aim_), no root credentials distributed (#329 workstream — referenced, not duplicated).
- [x] HTTPS-only pinned origin; redirect rejection; per-agent authorization with project isolation (#329/#330 workstreams — referenced).
- [x] Backup: encrypted backups on CT640 host volume /mnt/infra-agent-memory-backup; restore is root-only by design.
- [x] Monitoring: Prometheus published via CT610; healthz verified UP throughout certification.
- [ ] Outstanding #329/#330 dependencies: none blocking adapter operation; any further hardening stays in their workstreams.

## Post-merge rollout plan (when authorized)

1. Merge in order #358, #367, #368, #371 (rebase-free; merge commits preserve SHAs).
2. Verify CI/unit suite: `python3 -m unittest discover -s terraform/proxmox/services/infra-agent-memory/tests` (120 tests).
3. Smoke: adapter initialize + save_lesson + search + end_session with kimi token; then mca token.
4. Hooks: pre-session/post-session with explicit AI_MEMORY_WORKSPACE/AI_MEMORY_PROJECT.
5. Observe CT610 monitoring dashboards for 24h before declaring operational.

## Rollback plan

- Revert the merge commits in reverse order (#371 → #368 → #367 → #358).
- No server-side schema changes were made; rollback is client-side only.
- Event pages already written to CT640 remain (append-only knowledge is harmless).
- Spool dirs (~/.cache/infra-agent-memory/event-spool) can be drained or deleted safely.
- No production deployment was performed at any point in this mission.
