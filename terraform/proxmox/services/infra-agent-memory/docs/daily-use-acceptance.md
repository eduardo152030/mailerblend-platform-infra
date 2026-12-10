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
| Fresh MCA PID 2681718 (`mailerblend/crm`) | Recall CT618 backup storage sufficiency | **Timed out at >3 min observation cutoff** (local Qwen4 slow generation; process left running, not killed) | /tmp/daily-crm-mca-recall.log |

**Honest adoption assessment:** search-first + persist-on-gotcha works naturally
for durable operational lessons. Zero-touch memory for every micro-lookup is
neither desirable (noise) nor guaranteed in bare CLI `-p` mode without a
registered MCP server; VS Code MCP registration uses `clients/*.json`.
