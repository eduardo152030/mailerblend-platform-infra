# AI-Memory practical user guide (Product Owner)

All paths below were verified in this environment on 2026-12-10. **Supported**
capabilities are working today; **Proposed / unavailable** items are labeled.

## 1. Using Kimi (VS Code or CLI)

- Repo root: `/home/jainer/work/mailerblend-platform-infra`
- Wrapper: `terraform/proxmox/services/infra-agent-memory/bin/memory`
- Public adapter: `terraform/proxmox/services/infra-agent-memory/bin/memory-adapter`
- Native MCP config template: `clients/kimi-mcp-config.json` (set `AI_MEMORY_REPO_ROOT=/home/jainer/work/mailerblend-platform-infra`).
- Root `AGENTS.md` points the agent to `.clinerules/19-agent-memory-client-integration.md`.
- Verify from CLI:
  ```bash
  cd /home/jainer/work/mailerblend-platform-infra
  terraform/proxmox/services/infra-agent-memory/bin/memory --agent kimi --workspace platform --project agent-memory-platform status
  ```

## 2. Using MCA (VS Code or CLI)

- MCA runs via `mac-coding-agent`; its sandbox changes `$HOME`, so set:
  ```bash
  export AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory
  export AI_MEMORY_AGENT=mca
  ```
- Native MCP config template: `clients/mca-mcp-config.json`.
- MCA memory scope today: `platform/agent-memory-platform` (verified live).

## 3. Starting work on an existing project

1. Agent calls `memory.start_session` and `memory.get_project_context`.
2. Agent runs `memory.search` for the topic before repeating an investigation.
3. To inspect from shell:
   ```bash
   terraform/proxmox/services/infra-agent-memory/bin/memory --agent kimi --workspace <ws> --project <proj> search "<topic>" --limit 5
   ```

## 4. Switching projects

- Working inside a service directory uses its `.ai-memory.toml` (once approved
  in the onboarding plan).
- Or pass `--workspace <ws> --project <proj>` explicitly on the wrapper, or
  both `workspace` and `project` on the adapter. Never mix sources.
- Agents without a grant on the target project receive an authorization error.

## 5. Adding a new project

Follow `docs/project-onboarding.md`: PO approves scope + grants → operator runs
`ai-memory user grant ...` → add service `.ai-memory.toml` → negative isolation
test. Agents never self-provision.

## 6. Continuing another agent's task

- Check `memory.get_project_context` / `memory.search`.
- Explicit handoff: creator runs native `memory_handoff_begin` with `shared: true`;
  receiver calls `memory.resume` with that `handoff_id`.
- Checkpoints: `memory.checkpoint` (page mode) and `memory.resume` with `task_id`.
  Managed/L3 mode is **blocked** (#311 / T06-P).

## 7. Finding previously learned knowledge

```bash
AI_MEMORY_AGENT=kimi terraform/proxmox/services/infra-agent-memory/bin/memory-events \
  --workspace platform --project agent-memory-platform --event-type memory.created --limit 50
```
Or ask the agent to search; ask it to call `memory.confirm_reuse` when it uses a page.

## 8. Correcting incorrect memory

- Report signal: `memory.feedback` (`signal: helpful|not_helpful|stale|wrong`).
- Apply verified correction: `memory.correct_page` (requires `verification`).
- Run `python3 bin/memory-qc --workspace <ws> --project <proj>` to produce
  `_qc/` review candidates (human approval; nothing auto-deleted).

## 9. Verifying agents are using memory

- Ask the agent for its `correlation_id`, page_id, or `memory.reused` event id.
- Run `bin/memory-analytics --workspace <ws> --project <proj>` to see event
  counts by agent (`events_by_agent`).

## 10. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `not authorized for <project>` | Agent lacks grant — request PO approval (D1–D7); never borrow another agent's key |
| `missing credentials` inside MCA | Set `AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory` |
| `conflicting scope configuration` | Pass workspace+project together from one source (args OR env OR `.ai-memory.toml`) |
| Agent doesn't follow memory steps | Check root `AGENTS.md` and Rule 19; ensure working directory is inside the repo |

## 11. Codex integration

Provider quota was restored by Product Owner direction on 2026-12-11, and the
`agent-codex` identity already has `write` on `mailerblend/platform-infra`.
Remaining gates: operator delivery of `~/.config/infra-agent-memory/agent-codex.key`
(`0600`) via [AGENT-MEMORY-CLIENT.md](../../../docs/runbooks/AGENT-MEMORY-CLIENT.md),
PR #390 merge, and live MCP certification (`tools/list` + scoped call) tracked in
issue #361, which also covers the retrospective audit.

## 12. Official knowledge platform publication (Rule 16)

This guide is versioned in Git as the canonical source. Publishing a summary to
Outline (`https://infra-doc.mailerblend.com`) must go through the approved
Content Agent workflow in Rule 16 — it was **not** published directly here.

## Verified daily-use notes (2026-12-10)

- **Global flags MUST precede the subcommand** (`bin/memory --agent <you> --workspace <ws> --project <proj> search ...`); placing them after the subcommand fails with argparse unrecognized-arguments.
- **Hooks:** `hooks/pre-session.sh` requires explicit `AI_MEMORY_AGENT`; `hooks/post-session.sh` requires explicit agent AND outcome (no implicit Kimi or completed defaults).
- **Instruction discovery:** agents read `terraform/proxmox/AGENTS.md`; Rule 19 is now linked there as well as in root `AGENTS.md`.
- **CLI print mode without registered MCP server:** zero-prompt trivial lookups may skip memory writes (avoiding pollution); durable gotchas are persisted and retrievable across fresh Kimi/MCA processes.
