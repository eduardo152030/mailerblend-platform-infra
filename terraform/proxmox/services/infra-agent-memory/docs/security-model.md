# Security model — infra-agent-memory MCP integration

**Scope:** #332 native MCP client integration and contracts.
**Deferred work:** authorization hardening (#329) and least-privilege runtime (#330) remain separate; this document does not duplicate them.

## Trust boundaries

| Boundary | Mechanism | Owner |
|---|---|---|
| Network | HTTPS only, pinned self-signed CA, no redirects | CT640 service |
| Transport | TLS 1.2+, server certificate pinned in client config | Client / platform |
| Authentication | Per-agent native API key (`aim_`) issued by CT640 | CT640 service |
| Authorization | Server-side project/workspace scoping + user permissions | CT640 upstream store |
| Client identity | Agent name normalized by wrapper; not a security boundary | Workflow |
| Secret storage | Key files `0o600`, no symlinks, no commit to Git | Client host |

## Credential rules

- Each agent uses its own key file (`agent-kimi.key`, `agent-mca.key`, `agent-codex.key`).
- Keys are never committed to Git.
- Root/admin token is used only for healthchecks and admin operations; ordinary agents do not receive it.
- The WSL wrapper refuses to load credentials until the server URL is approved.

## Multi-project isolation

- Every project-scoped tool call requires `workspace` + `project`.
- The adapter resolves scope from (in order):
  1. Explicit tool arguments.
  2. `.ai-memory.toml` in the working directory or parent.
  3. Environment variables `AI_MEMORY_WORKSPACE` / `AI_MEMORY_PROJECT`.
  4. Fail safe if still ambiguous.
- Negative authorization tests confirm that an agent without Project A access cannot read Project A memory.
- Shared knowledge is explicit (e.g., `global=true` or cross-project inbox) and authorized.

## Allowed origins

The WSL wrapper and native client configurations pin:

- Host: `192.168.1.76`
- Port: `49374`
- Scheme: `https`

Any other origin is rejected before credentials are loaded.

## Data handling

- No API keys, passwords, bearer tokens, private keys, secret env vars or raw credentials are stored in memory pages.
- Full prompts/conversations are not stored by default.
- Upstream `Sanitizer` redacts known secret patterns.
- Event payloads contain metadata and evidence references, not sensitive content.

## Lifecycle hook governance

- Hooks must be bounded and observable.
- No recursive hook loops.
- Critical event delivery failures are logged; silent discard is prohibited.
- Unverified agent reasoning is not written as authoritative knowledge.

## VS Code / agent customizations

- Existing VS Code hooks and agent customizations are preserved.
- No modifications to unrelated VS Code configurations.
- No accidental fallback to external commercial models for MCA.

## Threats and mitigations

| Threat | Mitigation |
|---|---|
| Credential leak via Git | `.gitignore` for keys; wrapper enforces file permissions |
| Man-in-the-middle | Pinned CA; redirect rejection |
| Cross-project data leak | Server-side auth + explicit scope resolution + negative tests |
| Agent impersonation | Server-side identity from token; client agent name is workflow signal |
| Prompt injection from memory | `UNTRUSTED_MEMORY_NOTICE` and governance rules |
| Unlimited event growth | Bounded retention, TTL sweep, idempotent writes |
