# Agent Memory WSL Client

This runbook enables Kimi and Mac Coding Agent (MCA) to read, write, share and
recover persistent engineering memory on CT640 `infra-agent-memory` without
native MCP client integration.

- Endpoint: `https://192.168.1.76:49374`
- Image: `akitaonrails/ai-memory:3.7.4`
- Interface: MCP HTTP endpoint (`/mcp`) with JSON-RPC `tools/call`
- Transport: TLS with the pinned self-signed CA

## One-time setup

1. Create the local config directory and set restrictive permissions:

   ```bash
   mkdir -p -m 700 ~/.config/infra-agent-memory
   chmod 700 ~/.config/infra-agent-memory
   ```

2. Copy the pinned CA certificate from CT640:

   ```bash
   scp root@192.168.1.76:/opt/infra-agent-memory/secrets/tls/infra-agent-memory.crt \
     ~/.config/infra-agent-memory/ca.crt
   chmod 600 ~/.config/infra-agent-memory/ca.crt
   ```

3. Copy your agent API key. Ask the CT640 administrator to place it on the
   host, then copy it locally:

   ```bash
   # For Kimi
   scp root@192.168.1.76:/opt/infra-agent-memory/secrets/agent-kimi.key \
     ~/.config/infra-agent-memory/agent-kimi.key
   # For MCA
   scp root@192.168.1.76:/opt/infra-agent-memory/secrets/agent-mca.key \
     ~/.config/infra-agent-memory/agent-mca.key
   chmod 600 ~/.config/infra-agent-memory/agent-*.key
   ```

4. Add the wrapper to your PATH. From the repository root:

   ```bash
   export PATH="$PWD/terraform/proxmox/services/infra-agent-memory/bin:$PATH"
   # Optional: set a default identity for the session
   export AI_MEMORY_AGENT=kimi
   ```

The wrapper never sends the root token and keeps each agent identity separate.

## Daily operations

### Search existing memory

```bash
memory --agent kimi search "TLS trust"
memory --agent mca search "MCP wrapper" --json
```

### Read a page

By exact path:

```bash
memory --agent kimi read --path decisions/kimi-tls-trust.md
```

By FTS5 query (returns the top hit):

```bash
memory --agent mca read "TLS pinned CA"
```

### Record a decision

```bash
memory --agent kimi write \
  --path decisions/ct640-tls.md \
  --title "Use pinned CA for CT640 memory client" \
  --kind decision \
  --tag tls \
  --tag ct640 \
  --body "# Decision\n\nTrust the self-signed CA certificate shipped in ~/.config/infra-agent-memory/ca.crt."
```

### Record a lesson learned

```bash
memory --agent mca write \
  --path lessons/mcp-http-wrapper.md \
  --title "MCP HTTP wrapper avoids native client" \
  --kind gotcha \
  --tag mcp \
  --tag wrapper \
  --body-file /tmp/lesson.md
```

### Retrieve recent pages

```bash
memory --agent kimi recent --limit 5
```

### Prepare an explicit handoff

```bash
memory --agent kimi handoff-begin \
  --summary "Handoff: validated memory client for Kimi" \
  --next-steps "MCA validates same client" \
  --next-steps "Document remaining MCP-client limitation"
```

List and accept your own open handoffs:

```bash
memory --agent kimi handoff-list
memory --agent kimi handoff-accept
```

## Project scope

The repository root contains `.ai-memory.toml` with
`workspace = "mailerblend"` and `project = "platform-infra"`. The wrapper reads
this file when `--workspace` and `--project` are not supplied. Override with:

```bash
memory --agent kimi --workspace agent-memory-test --project cross-agent search "test"
```

## Verified synthetic acceptance tests

The following cross-agent scenarios were executed against the dedicated
synthetic project `agent-memory-test/cross-agent`:

| Step | Result |
|---|---|
| Kimi records a decision | ✅ `decisions/kimi-tls-trust.md` |
| Fresh Kimi session retrieves that decision | ✅ via `memory_query` + `memory_read_page` |
| MCA retrieves the Kimi-authored decision | ✅ using `agent-mca` key |
| MCA records a separate finding | ✅ `findings/mca-mcp-wrapper.md` |
| Kimi retrieves the MCA-authored finding | ✅ using `agent-kimi` key |
| Author identity preserved | ✅ `frontmatter.last_modified_by.username` shows the agent |
| Project isolation | ✅ agents can only read/write granted projects |
| Handoff supported | ✅ `memory_handoff_begin` works; same-operator accept works |
| Cross-operator handoff accept | ⚠️ requires root token (`any_owner` is root-only) |
| Persistence across sessions | ✅ pages survive independent tool calls |

## Limitations

- This wrapper uses the **MCP HTTP API**, not a native MCP client. Native MCP
  client integration is tracked in #332.
- `memory_handoff_accept` for another operator's handoff is root-only in
  multi-user mode. Cross-agent batons can therefore be implemented as durable
  pages or as same-operator handoffs.
- Codex integration is **BLOCKED_BY_PROVIDER_QUOTA** and was not attempted.
- The TLS certificate is self-signed; clients must trust the pinned CA file.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `CA file not found` | Missing pinned certificate | Copy `infra-agent-memory.crt` as `~/.config/infra-agent-memory/ca.crt` |
| `token file not found` | Missing API key | Copy `agent-<name>.key` to `~/.config/infra-agent-memory/` |
| `admin operation is root-only` | Using CLI `/admin/*` endpoints | Use this MCP wrapper instead of `ai-memory search`/`read-page` |
| `401` / `403` | Wrong or revoked key | Verify the key file and agent username |
