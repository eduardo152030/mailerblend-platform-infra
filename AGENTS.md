# Repository agent guidance (AI-Memory onboarding)

For work under `terraform/proxmox/`, follow `terraform/proxmox/.clinerules/`,
especially `03-git-workflow.md`, `06-task-commit-closeout.md`, `11-issue-workflow.md`,
`16-centralized-knowledge-documentation.md`, `17-agent-task-notifications.md`,
`18-pve-host-credentials.md`, `19-agent-memory-client-integration.md`, and
`21-agent-workstream-coordination.md`.

## AI-Memory session protocol (applies to EVERY task in this repository)

Wrapper: `terraform/proxmox/services/infra-agent-memory/bin/memory`.
**Global flags (`--agent`, `--workspace`, `--project`) MUST precede the subcommand.**
If `$HOME` is sandboxed (MCA), set `AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory`.
Use only your own agent token.

1. **Resolve scope:** check `.ai-memory.toml` in the current service directory or
   use `AI_MEMORY_WORKSPACE` / `AI_MEMORY_PROJECT`. Do not mix sources.
2. **Search first (always, even for quick lookups):** before reading docs or investigating, run:
   `bin/memory --agent <you> --workspace <ws> --project <proj> search "<topic>" --limit 5`
3. **Persist verified findings:** if you verified a reusable solution or gotcha
   (or confirmed an existing memory page was useful), save it before closing:
   `bin/memory --agent <you> --workspace <ws> --project <proj> write --path lessons/<topic>.md --title "<title>" --body "<concise lesson + source file/line>"`
4. **Close / handoff:** report failures with `memory.report_failure` and use
   `shared: true` handoffs when passing work. Never use root credentials.
