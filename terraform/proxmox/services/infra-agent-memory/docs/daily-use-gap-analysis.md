# Daily-use integration gap analysis (Workstream C)

Verified against actual client entry points on 2026-12-10:

| Gap | Evidence | Impact | Minimal correction (this PR / PO decision) |
|---|---|---|---|
| **G1: Rule 19 not discoverable from repo root** | Rule 19 lives in `terraform/proxmox/.clinerules/19-agent-memory-client-integration.md`. Repo root has **no `AGENTS.md`** (verified); `.clinerules` at root only contains rule 17. Agents launched from `/home/jainer/work/mailerblend-platform-infra` in CLI/VS Code may never see Rule 19. | Agents forget session start / reuse / closure steps in normal sessions | Added concise root `AGENTS.md` pointing to `.ai-memory.toml`, `bin/memory`, and Rule 19. No Rule 19 duplication. |
| **G2: Default `.ai-memory.toml` scope lacks grants** | Root `.ai-memory.toml` = `mailerblend/platform-infra`; only `platform/agent-memory-platform` is granted to kimi/mca (verified live in scenario F). | Normal repo-root work without explicit scope gets "not authorized" | PO decision D1 (grant P1 or update root scope). Not self-provisioned. |
| **G3: Agent home sandbox changes token lookup** | MCA's `$HOME` resolves to `/home/jainer/.local/share/mac-coding-agent/agent-home` (verified in MCA acceptance log); default token path `~/.config/infra-agent-memory` resolves inside sandbox. | Fresh MCA sessions miss key/CA unless `AI_MEMORY_CONFIG_DIR` is set | Documented in root `AGENTS.md` + `USER-GUIDE.md`; set `AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory` in MCA launch env. |
| **G4: Automatic session-start retrieval** | `.vscode/mcp.json` exists (HTTP via `MCA_AI_MEMORY_URL`/`MCA_AI_MEMORY_TOKEN`, `chat.useHooks: true`). CLI `-p` mode without registered MCP uses wrapper via Rule 19. | Zero-config MCP injection only works when client MCP is registered | Documented; VS Code path verified, no secrets in repo. |
| **G5: Memory adoption on trivial reads vs gotchas (verified live)** | Unprompted trivial reads (Kimi PID 2676628, MCA PID 2676629) answered from Git docs without writing memory (avoids pollution). Unprompted gotcha task (Kimi PID 2680264) searched memory and persisted `lessons/ct618-storage-datastore-not-offhost-backup.md`. Bounded MCA EVA task (PID 2688255) completed in <180s with accurate answer but hit `AI_MEMORY_AGENT=kimi-code` override + sandbox `$HOME` friction before writing. | Over-eager memory writes on trivia would pollute; sandbox identity overrides must be pinned | Hooks no longer default identity/outcome. Pin `AI_MEMORY_AGENT=mca` in MCA launch profile (operator step). MCA recall on CRM completed successfully after slow inference (session `06064a66`). |

Normal WSL/VS Code workflow: run from `/home/jainer/work/mailerblend-platform-infra`
with `bin/memory` (wrapper) or native MCP bridge configs (`clients/*.json` with
`AI_MEMORY_REPO_ROOT` set). Fresh post-merge Kimi (PID 2657736) and MCA processes
verified these entry points.
