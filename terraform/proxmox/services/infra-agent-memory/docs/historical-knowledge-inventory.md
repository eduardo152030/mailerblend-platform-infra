# Historical knowledge source inventory (Workstream D)

GitHub and Outline remain authoritative; AI-Memory is a derived, reusable
engineering index — never a replacement.

| Source | Location / verified example | Authority | Ownership | Freshness | Provenance | Sensitivity | Reusability / ingestion eligibility |
|---|---|---|---|---|---|---|---|
| GitHub issues & PRs | `eduardo152030/mailerblend-platform-infra` (#328/#329/#330 security, #332/#358–#372 AI-Memory) | **Authoritative** for decisions/findings | Per repo/project | High (timestamped) | GitHub user + SHA | Public-to-repo metadata; may reference internal hostnames | High: ingest distilled decisions/findings with issue/PR URL + SHA, not whole threads |
| `.clinerules` | `terraform/proxmox/.clinerules/01..19` | **Authoritative** engineering policy | Platform infra | High (merged via PR) | Git history | Low | High for procedure lookup; do not copy raw rules as "lessons" — reference them |
| ADRs / roadmap plans | `services/infra-agent-memory/docs/adr/EVENT-LEDGER.md`, `docs/roadmap/planes/*` | Authoritative design rationale | Per service | Medium | Git author/commit | Low | High: ingest rejected-option rationale (e.g., why Option C not authorized) |
| Runbooks & LXC inventory | `services/infra-agent-memory/docs/runbooks/*`, `docs/inventory/*-LXC-INVENTORY.md` | **Authoritative** ops procedures | Platform infra | Mixed — `LXC-INVENTORY.md` summary rows partially stale vs per-CT fiches | Git history | Internal IPs/ports (private) | Medium-high: ingest gotchas/verified recovery notes; mark stale rows as do-not-ingest |
| Outline CT633 | `https://infra-doc.mailerblend.com` (CT633 Outline 1.13.0) | **Authoritative** project docs | Per project collection | Varies | Outline revision + author | Internal business docs | Read via approved Rule 16 workflow only; distill pointers, no bulk scraping |
| Verified QA evidence | `tests/test_mcp_native.py`, `docs/genuine-agent-acceptance.md`, `workstreams/overnight-mcp/acceptance-evidence/` | High for acceptance facts | AI-Memory | High | Test run + SHA + PID | Logs may contain local paths; scrubbed of secrets | Medium: ingest conclusions + test/SHA reference only |
| Selected `reasoning-content` reports | `/home/jainer/work/mailerblend-platform-infra/reasoning-content/Diff/*` | **Low / unverified** working drafts | Mixed | Often stale/superseded | Filename timestamp | May contain transient commands/paths | **Default EXCLUDE** unless independently verified against Git/live service |
| Existing AI-Memory pages | CT640 `platform/agent-memory-platform` (321 events, lessons/checkpoints) | Derived / unverified unless provenance attached | Per CT640 project | High for this mission | Envelope `attribution` + HMAC | Low (sanitized metadata only) | Deduplicate by stable source key before adding |

## Ingestion eligibility rule

Eligible = verified fact + stable source reference + project scope + no secrets.
Ineligible = raw transcripts, credentials, unverified reasoning drafts, stale
inventory summary rows, authoritative policy text copied verbatim without link.
