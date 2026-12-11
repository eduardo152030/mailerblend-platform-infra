# Agent MCP configuration runbook — infra-agent-memory

## Prerequisites

- CT640 deployed and reachable at `https://192.168.1.76:49374`.
- Pinned CA certificate at `~/.config/infra-agent-memory/ca.crt`.
- Per-agent API key file at `~/.config/infra-agent-memory/agent-<agent>.key`.
- Key file permissions `0o600` and not a symlink.

## Supported clients

- **WSL wrapper:** `terraform/proxmox/services/infra-agent-memory/bin/memory` (fallback, fully supported).
- **Native MCP:** configuration files in `clients/kimi-mcp-config.json` and `clients/mca-mcp-config.json` for clients that support MCP over HTTP/SSE.

## Native client configuration

### Kimi (Moonshot Kimi Code CLI)

Use `clients/kimi-mcp-config.json`:

```json
{
  "mcpServers": {
    "infra-agent-memory": {
      "command": "python3",
      "args": [
        "${AI_MEMORY_REPO_ROOT}/terraform/proxmox/services/infra-agent-memory/bin/memory",
        "--agent", "kimi",
        "mcp-bridge"
      ],
      "env": {
        "AI_MEMORY_SERVER_URL": "https://192.168.1.76:49374",
        "AI_MEMORY_AGENT": "kimi"
      }
    }
  }
}
```

If the native client supports HTTP transport directly:

```json
{
  "mcpServers": {
    "infra-agent-memory": {
      "url": "https://192.168.1.76:49374/mcp",
      "headers": {
        "Authorization": "Bearer ${AI_MEMORY_KIMI_TOKEN}"
      }
    }
  }
}
```

### MCA (mac-coding-agent / local Qwen4)

Use `clients/mca-mcp-config.json`:

```json
{
  "mcpServers": {
    "infra-agent-memory": {
      "command": "python3",
      "args": [
        "${AI_MEMORY_REPO_ROOT}/terraform/proxmox/services/infra-agent-memory/bin/memory",
        "--agent", "mca",
        "mcp-bridge"
      ],
      "env": {
        "AI_MEMORY_SERVER_URL": "https://192.168.1.76:49374",
        "AI_MEMORY_AGENT": "mca"
      }
    }
  }
}
```

## Public adapter configuration

Use `clients/kimi-public-adapter-mcp-config.json` or `clients/mca-public-adapter-mcp-config.json` for the public contract adapter. These configs require `AI_MEMORY_REPO_ROOT` to be set in the environment and do **not** include a hardcoded worktree path or default project.

```bash
export AI_MEMORY_REPO_ROOT=/home/jainer/work/mailerblend-platform-infra-overnight-mcp
```

The adapter itself requires explicit `workspace` and `project` per tool call (or via `AI_MEMORY_WORKSPACE` / `AI_MEMORY_PROJECT`); it has no hardcoded defaults.

## Scope resolution

Create a `.ai-memory.toml` in the repository root or service directory:

```toml
workspace = "platform"
project = "agent-memory-platform"
```

> Replace with the actual workspace/project. The value above is an example, not a default.

For multi-project work, override per invocation with `--workspace` and `--project`.

## Verification

```bash
# Tool discovery
memory --agent kimi status

# Search
memory --agent kimi search "MCP" --limit 5

# Write a lesson
memory --agent kimi write --path lessons/mcp-lesson-001.md \
  --title "MCP native client lesson" \
  --body "Verified native MCP discovery and tool invocation."

# Read it back
memory --agent kimi read lessons/mcp-lesson-001.md --path
```

## Security checks

- Verify key file permissions: `ls -l ~/.config/infra-agent-memory/`.
- Confirm HTTPS origin rejection: set `AI_MEMORY_SERVER_URL=http://...` and see immediate exit.
- Confirm invalid token rejection: rename key file temporarily.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `credential file permissions contain disallowed bits` | Key file readable by group/other | `chmod 600` |
| `refusing to send credentials to unapproved server` | Wrong URL or HTTP | Check `AI_MEMORY_SERVER_URL` |
| `JSON-RPC error: unauthorized` | Token lacks project access | Request access from CT640 admin |
| Empty search results | Scope mismatch or no pages | Verify `.ai-memory.toml` |

## Codex compatibility

Provider quota was restored by Product Owner direction on 2026-12-11. Codex
uses its own pre-existing `agent-codex` identity (`write` on
`mailerblend/platform-infra`). Client templates live in
`clients/codex-mcp-config.json`, `clients/codex-public-adapter-mcp-config.json`
and `clients/vscode/codex-*.json`; onboarding is documented in
[AGENT-MEMORY-CLIENT.md](../../../docs/runbooks/AGENT-MEMORY-CLIENT.md).
Live certification remains gated on
operator delivery of `~/.config/infra-agent-memory/agent-codex.key` (`0600`)
and is tracked in #361.

## Daily-use activation (Kimi & MCA)

After the stack merge (#358 → #367 → #368 → #371), native MCP configs live in
`clients/kimi-mcp-config.json` and `clients/mca-mcp-config.json`. Export
`AI_MEMORY_REPO_ROOT` (or register the repo path) so the WSL bridge locates
`bin/memory`. Agents must:

1. Start sessions with `memory.start_session` and read project context at start.
2. `memory.search` before repeating investigations; `memory.get_rules` for
   advisory project rules (always cross-check authoritative Git `.clinerules`).
3. Persist verified knowledge (`memory.save_lesson`, `memory.save_solution`),
   record failures/blockers (`memory.report_failure`), and confirm actual reuse
   (`memory.confirm_reuse` with `confirmed=true`).
4. Use page checkpoints (`memory.checkpoint`) and explicit shared handoffs
   (`memory_handoff_begin shared=true` → `memory.resume handoff_id=...`).
5. Close with `memory.end_session`. Never share tokens or use root credentials.
