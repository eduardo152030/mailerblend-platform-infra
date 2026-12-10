# Repository agent guidance (AI-Memory onboarding)

For work under `terraform/proxmox/`, follow `terraform/proxmox/.clinerules/`,
especially:

- `03-git-workflow.md`, `06-task-commit-closeout.md`, `11-issue-workflow.md`
- `16-centralized-knowledge-documentation.md`
- `17-agent-task-notifications.md`
- `18-pve-host-credentials.md`
- `19-agent-memory-client-integration.md` — daily AI-Memory workflow

## AI-Memory quick start (Kimi & MCA)

- Wrapper: `terraform/proxmox/services/infra-agent-memory/bin/memory`
- Public adapter: `terraform/proxmox/services/infra-agent-memory/bin/memory-adapter`
- Default scope: `.ai-memory.toml` in the current directory (service directories
  may override the repository root scope). Never mix argument/env scopes.
- Sandbox note: if `$HOME` is redirected (e.g., mac-coding-agent), set
  `AI_MEMORY_CONFIG_DIR=/home/jainer/.config/infra-agent-memory`.
- Use only your own agent token (`AI_MEMORY_AGENT=kimi` or `mca`). Never use
  root credentials or another agent's credentials.
- At session start: retrieve project context; search memory before repeating
  investigations; save verified lessons/solutions; confirm actual reuse; close
  with `memory.end_session`.
