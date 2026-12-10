# Knowledge feeding & maintenance strategy (Workstream E)

Uses existing upstream capabilities only (`memory_write_page`, `memory_query`,
`memory_feedback`, `memory_patch_page`). No ingestion service, database or
orchestration platform is created.

## 1. Three population mechanisms

1. **Initial historical bootstrap (human-approved dry-run):** select a small set
   of verified, high-value records from Git issues/PRs/ADRs/runbooks, build a
   manifest, check duplicates, and ingest only after PO approval.
2. **Continuous learning during ordinary work:** agents save lessons/solutions
   at the moment of verification (Rule 19), deduplicating via `memory.search`
   first and updating existing pages via `memory.update_page`.
3. **Correction & maintenance:** agents mark wrong/stale pages with
   `memory.feedback` and apply verified corrections with `memory.correct_page`;
   `memory-qc` periodically surfaces duplicates/conflicts/unverified solutions
   into `_qc/` review candidates for human approval.

## 2. Minimal knowledge record

Every bootstrap or distilled memory page MUST carry a compact metadata header:

| Field | Example |
|---|---|
| Project | `platform/agent-memory-platform` |
| Title | `AI-Memory: restore API is root-only in multi-user mode` |
| Problem / context | Ordinary agents cannot restore page versions after bad writes |
| Verified knowledge / solution | Delegate restore to operator via encrypted host backup; do not attempt root from agent |
| Applicability & limitations | CT640 multi-user mode; valid until #329 changes policy |
| Source reference | GitHub #371 e2e-certification #13 / commit `6bc23a7b` |
| Source revision | `6bc23a7bce10b5d9ae8458f603d9d29a8578392c` |
| Date | `2026-12-10` |
| Agent attribution | `kimi` (token-backed, unverified identity) |
| Evidence | Live probe output + test name |
| Review status | `verified` (or `needs_human_review` for historical imports) |
| Source key | `sha256("<source_url>#<source_revision>")[:16]` stored as tag `src-<key>` |

## 3. Deduplication, freshness and promotion rules

- **Stable source key:** `src-<sha256(source_ref#revision)>` as a tag.
  Before writing, query `memory.search` for the tag or title; if present with
  identical body hash, skip; if changed, update the existing page instead.
- **Never promote unverified drafts to rules:** historical imports land under
  `lessons/` or `solutions/` with review status; `_rules/` changes always go
  through Git PR review (Rule 16/19).
- **Security exclusions:** never ingest credentials, tokens, private keys, full
  conversation transcripts, raw logs, or `/tmp` scratch content.
