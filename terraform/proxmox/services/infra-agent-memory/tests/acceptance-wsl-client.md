# Agent Memory WSL Client — Acceptance Evidence

Date: 2026-12-09 (Europe/Madrid)
Endpoint: https://192.168.1.76:49374
Project: agent-memory-test/cross-agent (synthetic restricted project)

These are protocol-level cross-key tests. Each command uses the WSL wrapper
with one native API key; they do not prove fresh LLM model sessions.

## T1. Kimi key records an engineering decision

```bash
memory --agent kimi --workspace agent-memory-test --project cross-agent write --path decisions/kimi-tls-trust.md --title 'Kimi decision: verify TLS with pinned CA' --kind decision --tag tls --tag ct640 --body '# Decision\n\nFor CT640 infra-agent-memory, Kimi will trust the pinned self-signed CA certificate stored at ~/.config/infra-agent-memory/ca.crt instead of disabling TLS verification.\n\nRationale: this keeps the channel encrypted and authentic without depending on a public CA, which matches the current LAN trust model.\n\nRecorded by: agent-kimi\nDate: 2026-12-09'
```

```text
{
  "page_id": "01a25c68-313f-72d2-a4b3-972a0bb9bb9b",
  "path": "decisions/kimi-tls-trust.md",
  "checkpoint": null
}
```

## T2. Kimi key retrieves the decision via search

```bash
memory --agent kimi --workspace agent-memory-test --project cross-agent search 'TLS trust pinned CA'
```

```text
decisions/kimi-tls-trust.md
  title: Kimi decision: verify TLS with pinned CA
  snippet: # Decision\n\nFor CT640 infra-agent-memory, Kimi will trust the pinned self-signed CA certificate stored at ~/.config/infra-agent-memory/ca.crt instead of disabling TLS verification…
```

## T3. MCA key retrieves the Kimi-authored decision by path

```bash
memory --agent mca --workspace agent-memory-test --project cross-agent read --path decisions/kimi-tls-trust.md
```

```text
# Kimi decision: verify TLS with pinned CA
path: decisions/kimi-tls-trust.md
page_id: 01a25c68-313f-72d2-a4b3-972a0bb9bb9b
author: agent-kimi (kimi agent)

# Decision\n\nFor CT640 infra-agent-memory, Kimi will trust the pinned self-signed CA certificate stored at ~/.config/infra-agent-memory/ca.crt instead of disabling TLS verification.\n\nRationale: this keeps the channel encrypted and authentic without depending on a public CA, which matches the current LAN trust model.\n\nRecorded by: agent-kimi\nDate: 2026-12-09
```

## T4. MCA key records a separate engineering finding

```bash
memory --agent mca --workspace agent-memory-test --project cross-agent write --path findings/mca-mcp-wrapper.md --title 'MCA finding: MCP HTTP wrapper works without native client' --kind fact --tag mcp --tag wrapper --body '# Finding\n\nThe ai-memory /mcp endpoint accepts standard JSON-RPC tools/call requests when the request includes Accept: application/json, text/event-stream and a valid native API key.\n\nThis lets Kimi and MCA read, search, and write memory from WSL using curl or a thin wrapper, without installing a native MCP client.\n\nRecorded by: agent-mca\nDate: 2026-12-09'
```

```text
{
  "page_id": "01a25c68-3227-7e31-988d-e257504d0059",
  "path": "findings/mca-mcp-wrapper.md",
  "checkpoint": null
}
```

## T5. Kimi key retrieves the MCA-authored finding via query

```bash
memory --agent kimi --workspace agent-memory-test --project cross-agent read 'MCP wrapper native client'
```

```text
# MCA finding: MCP HTTP wrapper works without native client
path: findings/mca-mcp-wrapper.md
page_id: 01a25c68-3227-7e31-988d-e257504d0059
author: agent-mca (mca agent)

# Finding\n\nThe ai-memory /mcp endpoint accepts standard JSON-RPC tools/call requests when the request includes Accept: application/json, text/event-stream and a valid native API key.\n\nThis lets Kimi and MCA read, search, and write memory from WSL using curl or a thin wrapper, without installing a native MCP client.\n\nRecorded by: agent-mca\nDate: 2026-12-09
```

## T6. Verify author identity in page frontmatter

```bash
memory --agent kimi --workspace agent-memory-test --project cross-agent --json read --path findings/mca-mcp-wrapper.md | python3 -c 'import sys,json; d=json.load(sys.stdin); print(json.dumps(d.get("frontmatter",{}).get("last_modified_by",{}), indent=2))'
```

```text
{
  "username": "agent-mca",
  "name": "mca agent",
  "email": "agent-mca@infra.local"
}
```

## T7a. Kimi key begins an explicit handoff

```bash
memory --agent kimi --workspace agent-memory-test --project cross-agent handoff-begin --summary 'Handoff: Kimi key recorded the TLS trust decision. Next step is for MCA to validate the wrapper script and add a lessons-learned page.' --next-steps 'Validate memory wrapper script from WSL' --next-steps 'Document remaining MCP-client limitation'
```

```text
{
  "handoff_id": "01a25c7d-7afb-7c11-afa4-1ff180b9afbf"
}
```

## T7b. Kimi key accepts the same-operator handoff

```bash
memory --agent kimi --workspace agent-memory-test --project cross-agent handoff-accept --id 01a25c7d-7afb-7c11-afa4-1ff180b9afbf
```

```text
{
  "handoff": {
    "id": "01a25c7d-7afb-7c11-afa4-1ff180b9afbf",
    "workspace_id": "01a25c62-4816-74b2-a251-8f56fcf9068c",
    "project_id": "01a25c62-4818-7071-ad06-6f58ac202f62",
    "from_session_id": null,
    "from_agent": "other",
    "to_agent": null,
    "cwd": null,
    "owner_user": "user:agent-kimi",
    "summary": "Handoff: Kimi key recorded the TLS trust decision. Next step is for MCA to validate the wrapper script and add a lessons-learned page.",
    "open_questions": [],
    "next_steps": [
      "Validate memory wrapper script from WSL",
      "Document remaining MCP-client limitation"
    ],
    "files_touched": [],
    "state": "accepted",
    "created_at": "2026-12-09T20:27:37.083526Z",
    "accepted_by": "other",
    "accepted_at": "2026-12-09T20:27:37.158895Z",
    "accepted_by_session": null,
    "accepted_by_user": "user:agent-kimi"
  },
  "status": "claimed"
}
```

## T8. Persistence: recent pages in synthetic project

```bash
memory --agent mca --workspace agent-memory-test --project cross-agent recent --limit 5
```

```text
{
  "hits": [
    {
      "id": "01a25c68-3227-7e31-988d-e257504d0059",
      "path": "findings/mca-mcp-wrapper.md",
      "title": "MCA finding: MCP HTTP wrapper works without native client",
      "snippet": "# Finding\\n\\nThe ai-memory /mcp endpoint accepts standard JSON-RPC tools/call requests when the request includes Accept: application/json, text/event-stream and a valid native API key.\\n\\nThis lets Kimi and MCA read, search, and write memo…",
      "rank": 1796846662183375.0,
      "trust_class": "operator_authored"
    },
    {
      "id": "01a25c68-313f-72d2-a4b3-972a0bb9bb9b",
      "path": "decisions/kimi-tls-trust.md",
      "title": "Kimi decision: verify TLS with pinned CA",
      "snippet": "# Decision\\n\\nFor CT640 infra-agent-memory, Kimi will trust the pinned self-signed CA certificate stored at ~/.config/infra-agent-memory/ca.crt instead of disabling TLS verification.\\n\\nRationale: this keeps the channel encrypted and authe…",
      "rank": 1796846661951397.0,
      "trust_class": "operator_authored"
    },
    {
      "id": "01a25c66-c3e3-7342-8ffe-a313d5e6b469",
      "path": "lessons/handoff-limitation.md",
      "title": "Handoff cross-operator limitation",
      "snippet": "# Lesson learned\\n\\nIn ai-memory v3.7.4 multi-user mode, \\memory_handoff_accept\\ for another operator&#39;s baton requires root (any_owner is root-only). For cross-agent handoffs between Kimi and MCA, use durable pages or same-operator handoff…",
      "rank": 1796846568419502.0,
      "trust_class": "operator_authored"
    },
    {
      "id": "01a25c62-4841-72d3-ba6a-754a2ba6e146",
      "path": "__init__",
      "title": "Synthetic test project",
      "snippet": "Restricted synthetic project for cross-agent acceptance tests.",
      "rank": 1796846274625174.0,
      "trust_class": "operator_authored"
    }
  ]
}
```

## T9. Negative project isolation: MCA key rejected from ungranted project

```bash
memory --agent mca --workspace agent-memory-test --project isolated --json read --path __init__
```

```text
Error: JSON-RPC error: not authorized for isolated. This is an access problem, not an empty memory — ask the server operator to grant you read access on it.
```

## Summary

- Kimi and MCA keys can read, write, search and recover persistent memory.
- Cross-key reads work; author identity is preserved in page frontmatter.
- Explicit handoffs work within the same operator; accepting another operator's handoff requires root in multi-user mode.
- Project isolation enforced: an ungranted key is rejected from `agent-memory-test/isolated`.
- Native MCP client integration remains deferred to #332.
- Codex integration remains BLOCKED_BY_PROVIDER_QUOTA and was not attempted.
- These tests exercise the WSL wrapper and API keys, not independent LLM sessions.
