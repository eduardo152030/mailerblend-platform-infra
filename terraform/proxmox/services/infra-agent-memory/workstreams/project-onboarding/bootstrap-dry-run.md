# Bootstrap dry-run evidence (Workstream F)

**No production bulk ingestion was executed.** Manifest:
`workstreams/project-onboarding/bootstrap-dry-run.json`.

## Manifest summary

| Candidate | Target | Disposition | Rationale |
|---|---|---|---|
| cand-001 restore admin boundary | `platform/agent-memory-platform` | Proposed (verified) | Live 403 probe in PR #371 |
| cand-002 upstream query ~100 cap | `platform/agent-memory-platform` | Proposed (verified) | Phase III export investigation (304 pages via hex buckets) |
| cand-003 PVE root credential governance | `platform/shared-engineering` | Deferred | Target project not yet granted (PO decision D7) |
| cand-004 SSH -J order | `platform/agent-memory-platform` | **Duplicate — skip** | Already exists as `lessons/certification/kimi-ssh-jump-note.md` |
| cand-005 unverified diff draft → `_rules/` | `platform/agent-memory-platform` | **Excluded** | Unverified reasoning draft + forbidden auto-promotion to `_rules/` |

- Expected storage impact: **983 bytes** across 2 new pages (excluding the deferred project and skipped/excluded items).
- Every candidate carries `source_key = src-<sha256(source_ref#revision)>`.

## Synthetic mechanism test (`synth-overnight/dryrun-test`, Kimi token)

- Pass 1: `memory_write_page` with `create_only: true` → **created** (`lessons/src-dryrun-synth-0001.md`).
- Pass 2: identical retry with `create_only: true` → **skipped** (`precondition failed`; nothing changed).
- Pass 3: `memory_query` with `tag=dryrun` + source key → **1 hit** (no duplicates).
