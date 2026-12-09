# Repository review — MCA VS Code customizations

Reviewed at base `8abbfd9ea6bc34508c769f559e4985c084e019e2` (merged PR #325). Work occurs in `/home/jainer/work/mailerblend-platform-infra-vscode-agents` on `chore/vscode-agent-customizations`.

## 1. Stack and exact commands

This is a multi-project infrastructure monorepo, not a single buildable application.

- **IaC/configuration:** Terraform, YAML inventory, Docker Compose, Nginx and shell. Terraform 1.14.3 is installed.
- **Python:** 3.10+ standard-library `unittest`; FastAPI/SQLAlchemy and Requests in service-specific environments. Contracts live under `terraform/proxmox/tests/`.
- **Node:** Mac AI pins `opencode-ai` 1.19.6 with npm lockfile; nested CRM/UI projects have separate manifests.
- **Frontend:** nested TypeScript/React CRM code; no root build command.
- **Automation:** GitHub Actions for notification, CRM/LSS, auth, mail and worker contracts.

Verified locally in this review (all PASS):

```bash
python3 -m unittest discover -s terraform/proxmox/tests/mac_ai -v
# Ran 14 tests — OK
python3 -m unittest discover -s terraform/proxmox/tests/knowledge-platform -v
# Ran 9 tests — OK
python3 -m unittest discover -s terraform/proxmox/tests/agent_notifications -v
# Ran 42 tests — OK
terraform -chdir=terraform/proxmox fmt -check -recursive
bash -n terraform/proxmox/scripts/mac-ai/install.sh \
  terraform/proxmox/scripts/mac-ai/bootstrap.sh \
  terraform/proxmox/scripts/mac-ai/uninstall.sh
python3 -m py_compile terraform/proxmox/scripts/mac-ai/mac_ai.py \
  terraform/proxmox/scripts/knowledge-platform/publish.py \
  terraform/proxmox/docs/runbooks/knowledge-platform/outline-example.py
# The last three commands exited 0.
```

CI-defined scoped commands (not claimed as locally rerun):

```bash
python -m unittest discover -s terraform/proxmox/tests/crm -p 'test_lss_wave2_qa.py' -v
python -m unittest discover -s terraform/proxmox/tests/crm -p 'test_lss_inference_transport.py' -v
python -m unittest discover -s terraform/proxmox/tests/crm -p 'test_lss_on_demand.py' -v
python -m unittest discover -s terraform/proxmox/tests/crm -p 'test_lss_*artifacts.py' -v
python terraform/proxmox/scripts/generate-lxc-inventory.py --check
```

Mac AI dependency installation is `npm ci --prefix <runtime-prefix> --no-audit --no-fund`; no install/UI build was needed. No safe repository-wide `make test` or root lint exists. `make apply`, `make deploy-all`, `terraform apply` and `terraform destroy` are operational mutations, not validation.

## 2. Existing governance to inline

Sources are `terraform/proxmox/AGENTS.md`, `.clinerules/01`–`17`, and PR #325's native instruction artifact. This package does not modify them.

1. **01/02 — action and read-loop control:** direct action, scoped reads, bounded retries, evidence rather than private reasoning.
2. **03 — Git:** current base, dedicated worktree/branch, plan traceability and preservation of others' changes. This task explicitly permits local commit only, leaving push/PR pending.
3. **04 — test-loop prevention:** authoritative final output; diagnose rather than repeat unchanged suites.
4. **05 — plans:** canonical implementation plans live in `terraform/proxmox/docs/roadmap/planes/`. The requested root `PLAN.md` is an MCA execution brief, not a silent replacement for an approved canonical plan.
5. **06/10 — closeout/diff:** scoped staging, cached/full diff checks, independent review, base/final SHA evidence and separate integration authorization.
6. **07/09 — LXC routing:** preserve inventory, Notes and documentation ownership.
7. **08/12 — IaC/AWS:** declarative authorized changes only; no interactive production mutation or unsafe SSH/TLS bypass.
8. **11 — issues:** preserve ticket authority and traceability; no GitHub mutation here.
9. **13 — CT637 QA:** shared-environment isolation, synthetic fixtures, scoped cleanup and evidence; unit tests do not prove production acceptance.
10. **14/15 — centralized auth/email:** reuse approved CT639/CT632 rather than inventing alternatives.
11. **16 — knowledge:** search CT633 first, canonical UUIDs, minimal revisioned patches, editable CT634/635 diagrams, read-back and idempotency.
12. **17 — notifications:** opt-in, durable intent, central `agent-notify`, `DELIVERED` rather than `QUEUED`, no bot token/chat ID or blind retries.

Cross-cutting: requirements are authoritative; synthetic data only here; distinguish local/tests/deployment/acceptance; exact commands/results; checkpoint `STATE.md`; never touch llama-server or credentials.

## 3. Repetitive workflows that need compression

Evidence from the last 100 commits, scripts and CI shows recurring scoped Python tests, LSS/CRM idempotency and concurrency contracts, CT637 acceptance, Terraform validation, canonical plan/diff evidence, Outline revisioned publication, and durable Telegram notification. The previous notification failure inspected internal EVA auth instead of using `agent-notify`. Skills compress these workflows into tests, checkpoints, critical probes, spec compliance, safe Git, knowledge publication and notification delivery.

## 4. Risk zones — edit denial

The pre-tool guard protects:

- `.clinerules/`, `AGENTS.md`, instructions, `.github/workflows/`, hooks and VS Code execution settings.
- `docs/roadmap/`, tickets/issues/specs, ADRs, and all `README*` files (conservative because requirement sections cannot be identified reliably by path).
- Hidden-test paths; visible tests require approved scope.
- `.env*`, secret/credential/key material, private keys, Terraform state and variables.
- Terraform IaC/inventory, deployment Compose files and edge-router configuration.
- `.terraform.lock.hcl`, `package-lock.json`, `uv.lock`, `yarn.lock`, `pnpm-lock.yaml`, `Cargo.lock`, `go.sum` and equivalent locks.

Shell denial covers destructive/deployment operations, detected writes outside the repository and llama-server process/launch configuration commands. Hooks are application guardrails, not an OS sandbox; actual Local tool schemas require live verification.

## 5. MCP servers and exact tool needs

### ai-memory — pending, not operational

The owner states ai-memory is not yet defined. `.vscode/mcp.json` declares only a future **synthetic/test** HTTP endpoint through `${env:MCA_AI_MEMORY_URL}` and `${env:MCA_AI_MEMORY_TOKEN}`. No production endpoint, server implementation or tool name is invented. Agents use built-ins until a synthetic `tools/list` inventory exists. Their fallback records `MEMORY: UNAVAILABLE — not queried` and uses `STATE.md`.

When defined, MCA needs only task-start query/recall and checkpoint/write. Exact names must come from that inventory before adding them to agent `tools`.

### Outline CT633 — existing integration, no extra workspace MCP server

The repository inventory names `list_collections`, `list_documents`, `list_collection_documents`, `fetch`, `list_comments`, `get_document_changes`, `list_templates`, and `list_users` at `https://infra-doc.mailerblend.com/mcp`; the verified key is read-only. Because workspace MCP is limited to ai-memory, Content Agent uses the versioned REST client for search/read/create/guarded patch. CT634 uses the browser E2E mechanism; CT635 uses `publish.py`. No unsupported Draw.io or PlantUML MCP server is invented.

MCA uses exact Local references from the official inventory, not aliases that expand unused tools: planner 6, implementer 9, reviewer 7, Content Agent 9, and Agent Notifier 2. There is no wildcard, reviewer has no edit capability, and planner's edit hook is limited to `PLAN.md`/`STATE.md`.
