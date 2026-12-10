# Daily-use acceptance evidence (2026-12-10)

## Configuration verified

- **Hooks:** `hooks/pre-session.sh` now requires explicit `AI_MEMORY_AGENT` (no
  implicit Kimi); `hooks/post-session.sh` requires explicit agent AND explicit
  outcome (no implicit `completed`).
- **Wrapper CLI:** `USER-GUIDE.md` corrected — global flags (`--agent`,
  `--workspace`, `--project`) precede the subcommand.
- **Instruction discovery:** `terraform/proxmox/AGENTS.md` (which agents read in
  normal sessions) now explicitly links Rule 19; root `AGENTS.md` has the
  unconditional search-first protocol.
- **Service mappings:** 6 `.ai-memory.toml` files added in CRM, EVA, excraper,
  Sistenovo QA/Edge, Gestoría; `memory-resolve` walks up from cwd.

## Genuine unprompted tasks (no memory instructions in prompt)

| Process / scope | Task | Observed behavior | Evidence |
|---|---|---|---|
| Fresh Kimi PID 2676628 (`mailerblend/crm`) | Summarize first 3 CRM recovery steps | Answered accurately from `RECOVERY.md`; skipped memory for a trivial read (avoiding pollution) | /tmp/daily-crm-kimi.log |
| Fresh MCA PID 2676629 (`sistenovo/platform`) | Identify CT638 purpose/IP | Answered accurately (serving/preview SGTM, 192.168.1.138); noted stale inventory status | /tmp/daily-sistenovo-mca.log |
| Fresh Kimi PID 2680264 (`mailerblend/crm`) | Verify whether `storage` datastore alone is sufficient backup for CT618 | **Searched memory first, verified gotcha in RECOVERY.md, persisted lesson** `lessons/ct618-storage-datastore-not-offhost-backup.md` | CT640 `mailerblend/crm` page + /tmp/daily-crm-kimi5.log |
| Fresh MCA PID 2681718 (`mailerblend/crm`) | Recall CT618 backup storage sufficiency | **Completed (no orphan process)** — slow local inference exceeded initial 3-min check; final answer correctly cited RECOVERY.md:113 & :207 (session `06064a66`) | /tmp/daily-crm-mca-recall.log |
| Fresh MCA PID 2688255 (`mailerblend/eva-assistant`, `timeout 180`) | How does agent-notify confirm actual Telegram delivery? | **Completed within 180s** (`--wait` polls to DELIVERED vs immediate queue exit, session `b8817957`); no lesson saved due to `AI_MEMORY_AGENT=kimi-code` override + sandbox `$HOME` friction | /tmp/daily-eva-mca.log |

**Honest adoption assessment:** search-first + persist-on-gotcha works naturally
for durable operational lessons. Zero-touch memory for every micro-lookup is
neither desirable (noise) nor guaranteed in bare CLI `-p` mode without a
registered MCP server; VS Code MCP registration uses `clients/*.json`.

## Post-closeout verification (2026-12-10)

- **MCA launcher fixed:** `/home/jainer/.local/share/mac-coding-agent/run` now pins
  `AI_MEMORY_AGENT=mca` and `AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory`
  (backup `run.bak-ai-memory`, 0600; no Mac inference server changes).
- **Verified ordinary MCA task:** PID 2825184, session `15b37e90`, completed in
  <180s with zero identity/credential errors, accurate CT618 backup answer; no
  duplicate lesson written because `lessons/ct618-storage-datastore-not-offhost-backup.md`
  was already present.
- **Approved ingestion completed:** hist-mca-01..07 ingested (sanitized, immutable
  revision `a12e284a`); hist-mca-08 deferred.
