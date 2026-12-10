# Genuine agent acceptance — Kimi & MCA (final certification, 2026-12-10)

All scenarios executed with REAL agent processes (distinct PIDs, own credentials).
No credential sharing, no protocol-level substitution. Evidence files in /tmp
(cert-*.json/log) and event correlation IDs on CT640.

**Model identities:** Kimi = kimi-code CLI 2.9.0 (Moonshot Kimi). MCA = mac-coding-agent (local Qwen4 on Mac).

## Scenario A — Kimi creates, fresh Kimi process recovers (PASS)
- Creator: Kimi session (cert), lesson `lessons/certification/kimi-ssh-jump-note.md`, page `01a25f85-cefb-7e30-87c3-55a62f7e7980`, correlation `cert-scenario-ACD`.
- Fresh process: `kimi -p` PID 2608871 (independent process, its own session `session_6665546a-…`).
- Result: retrieved the lesson via `memory.search` (hit page id matches). Evidence: /tmp/cert-a-result.json, /tmp/cert-scenario-a.log.

## Scenario B — MCA creates, fresh MCA process recovers (PASS)
- Creator: fresh MCA process PID 2610179, lesson `lessons/certification/mca-docker-compose-note.md`, page `01a25f88-0c2b-7593-aabf-24d732b499d7`, correlation `cert-scenario-B`.
- Recovery: fresh MCA process PID 2612258 (session `session_d0781eb1-…`) searched "compose env_file precedence" and found its own previous page. Evidence: /tmp/cert-b-create.json, /tmp/cert-be-result.json.

## Scenario C — Kimi knowledge retrieved by MCA (PASS)
- Fresh MCA process PID 2608872 searched Kimi's SSH lesson, found page `01a25f85-cefb-…`, and applied it: stated correct `ssh -J` usage and referenced D-025 SSH rules. Evidence: /tmp/cert-scenario-d.log.

## Scenario D — MCA knowledge retrieved and reuse-confirmed by Kimi (PASS)
- Kimi session searched `compose env_file precedence` (3 hits), read page `01a25f88-0c2b-…`, executed `memory.confirm_reuse` → `{"reused": true, "confirmation_explicit": true}`, correlation `cert-scenario-CD`. Reuse event dedup key scoped to correlation (PR #371 final corrections).

## Scenario E — explicit cross-agent handoff, own credentials (PASS after 1 defect fix)
- Kimi (kimi token) `memory_handoff_begin` with `shared: true` → handoff `01a25f8b-80b3-78e0-8800-5a0aac5445ba`.
- Fresh MCA process (own mca token, PID from session `session_6086044b-…`) `memory.resume handoff_id=…` → `resumed: true`, handoff accepted by `user:agent-mca`, summary + next steps visible. Correlation `cert-scenario-E3`.
- **Defect found & fixed during certification:** adapter matched `handoff_id` but upstream `memory_handoff_list` keys it as `id`; fixed in PR #371 (284de4aa follow-up commit).
- **Upstream semantic documented:** handoffs are private to the creating operator unless `shared: true` (schema: "a handoff belongs to the operator that created it").

## Scenario F — project switching and isolation (PASS)
- Kimi operates across `platform/agent-memory-platform` and synthetic `synth-overnight/{synth-mailerblend,synth-sistenovo,synth-gestifix}` without leaks (live tests, test_multi_project.py).
- Genuine MCA process attempted write to `synth-mailerblend` with its own token → **properly rejected**: "not authorized for synth-mailerblend … project access is restricted" (evidence /tmp/cert-b-create.json id:2). Negative authorization by a real agent.
- Synthetic marker content never appears in platform project search (verified: only unrelated coordination docs match the text query).

## Agent termination / fresh session proof
Every scenario above ran in a separately spawned OS process (PIDs 2608871, 2608872, 2610179, 2612258 + handoff-accept process) with new agent sessions; no shared session state. A new correlation ID alone was never used as proof — page ids, event ids, process ids and session ids were cross-checked.

## Codex
Certification remains BLOCKED_BY_PROVIDER_QUOTA (no Codex execution performed).
