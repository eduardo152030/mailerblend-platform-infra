# MCA native VS Code customization report

## Delivered design

Five single-responsibility Local agents, seven on-demand skills, five pinned prompts, workspace-only MCP/settings, and PascalCase Local hooks were added on `chore/vscode-agent-customizations` from merged PR #325 (`8abbfd9e`). No existing governance, instructions, infrastructure, user profile, credential, or llama-server file was modified.

- `mca-planner`: 6 read/search/edit tools; scoped hook permits only `PLAN.md`/`STATE.md`; handoff to implementer.
- `mca-implementer`: 9 tools; requires `PLAN.md`; inline spec/checkpoint/test/probe rules; handoff to reviewer.
- `mca-reviewer`: 7 read/search/execute tools; no edit; terminal limited to tests/read-only Git; fix handoff.
- `content-agent`: 9 tools; existing CT633 REST and CT634/635 drivers; no invented MCP servers.
- `agent-notifier`: 2 execute tools; central `agent-notify` and existing private config only.
- Skills: `run-tests`, `memory-checkpoint`, `critical-probes`, `spec-compliance-check`, `safe-git`, `knowledge-platform`, `agent-task-notifications`.
- Prompts: `implement-issue`, `review-changes`, `fix-failing-tests`, `document-project`, `notify-task`. They pin `agent` and omit `tools`, preserving minimal agent inventories.

### Small-model decisions

Agent bodies are 12–14 lines (limit: 60). Exact tool references replace aliases that expand unrelated schemas. Skills carry procedures with trigger-based descriptions. Handoffs replace a monolithic role. Deterministic policy lives in hooks; judgment remains in prose. `model` and `reasoning-effort` are omitted because the VS Code-qualified MCA identifier/capability is unverified; select the existing MCA model in Local with thinking enabled.

Every role includes mandatory memory-start behavior and honest unavailable fallback, immutable requirements, checkpoints where relevant, exact visible test evidence, synthetic-data limits, and llama-server prohibition. Review/probe skills cover transaction ownership, concurrency, strict validation, suppressed writes, and error paths.

## Official documentation citations

| Use | Fields/events used | Official section |
|---|---|---|
| Agent location/format | `.github/agents/*.agent.md`, YAML body | [Custom agent file reference](https://code.visualstudio.com/docs/agents/reference/custom-agent-file-reference) — **Custom agent file locations**, **File structure** |
| Agent metadata | `name`, `description`, `argument-hint`, `target: vscode`, `tools`, `agents: []` | Same reference — **Header fields**, **Tools**, **Subagent configuration** |
| Handoffs | `handoffs`, `label`, `agent`, `prompt`, `send` | Same reference — **Handoff fields** |
| Agent hooks | `hooks` + `PreToolUse` command map | [Configure agent hooks](https://code.visualstudio.com/docs/agent-customization/hooks) — **Agent-scoped hooks**, **Existing Local hooks**; Local requires trusted workspace and `chat.useHooks` |
| Exact tools | `read/readFile`, `search/textSearch`, `search/fileSearch`, `search/listDirectory`, `search/changes`, `edit/editFiles`, `edit/createFile`, `edit/createDirectory`, `execute/runInTerminal`, `execute/getTerminalOutput`, `execute/testFailure` | [Tools and context reference](https://code.visualstudio.com/docs/agents/reference/tools-reference) — **Tools** (Local names) |
| Skills | `.github/skills/<name>/SKILL.md`, `name`, `description`, matching folder | [Agent Skills reference](https://code.visualstudio.com/docs/agents/reference/agent-skills-reference) — **Skill locations**, **SKILL.md file format**, **Header (required)** |
| Prompts | `.github/prompts/*.prompt.md`, `name`, `description`, `argument-hint`, `agent` | [Use prompt files](https://code.visualstudio.com/docs/agent-customization/prompt-files) — **Locations**, **File format**, **Tool list priority** |
| Local hook config | `hooks`, `PreToolUse`, `PostToolUse`, `type`, `command`, `timeout` | [Legacy Local hooks reference](https://code.visualstudio.com/docs/agents/reference/hooks-reference) — **Configuration format**, **Command properties** |
| Hook input/output | `hook_event_name`, `tool_name`, `tool_input`, `hookSpecificOutput`, `permissionDecision: deny`, `permissionDecisionReason`, `{}` | Same reference — **Common input**, **Common output**, **PreToolUse**, **PostToolUse** |
| Workspace settings | `chat.useHooks`, `chat.hooks.showWarnings`, `chat.agentFilesLocations` | Configure agent hooks — **Existing Local hooks**, **Troubleshoot hooks**; Custom agent file reference — **Local harness locations and migration** |
| Local MCP | `.vscode/mcp.json` → `servers`, `type: http`, `url`, `headers` | [MCP configuration reference](https://code.visualstudio.com/docs/agents/reference/mcp-configuration) — **Editor-managed configuration for Local harness compatibility**, **Configuration structure**, HTTP fields |

Copilot camelCase `preToolUse`/`postToolUse` is intentionally not used. Local maps PascalCase events and sends the documented snake_case payload.

## Local limitations and fallbacks

- **Local is deprecated** and scheduled for removal in February 2027. This targets Local as requested, not an implicit Copilot migration.
- Agent frontmatter `skills` is Copilot-oriented and is not used. Local discovers project skills; descriptions provide on-demand discovery.
- Prompt files are Local-only. Their tool list would override the agent list, so prompts omit `tools`.
- Agent-scoped hooks are documented for Local, but file discovery does not prove execution. Live verification requires a trusted VS Code Local session.
- ai-memory is undefined. The configuration is a placeholder for a future synthetic/test HTTP instance. No MCP tool is listed or query claimed. Add exact query/checkpoint tools only after synthetic `tools/list` verification.
- CT634 uses the existing browser driver; CT635 uses `publish.py`. CT633 writes use REST because verified MCP is read-only and workspace MCP is limited to ai-memory.
- Hooks are application controls, not an OS sandbox. Static shell inspection cannot prove arbitrary dynamically generated program behavior; VS Code permissions/sandboxing remain necessary.

## Tool-schema context cost

Copilot Chat is not installed in this execution environment, so actual Local JSON schemas and Qwen tokenizer counts are unavailable. Exact schema cost is **not fabricated**. This table gives a transparent planning proxy of 120–220 tokens/schema plus `body characters / 4`; these are estimates, not measured Qwen tokens.

| Agent | Tool schemas | Estimated schema tokens | Estimated body tokens |
|---|---:|---:|---:|
| `mca-planner` | 6 | 720–1,320 | 378 |
| `mca-implementer` | 9 | 1,080–1,980 | 430 |
| `mca-reviewer` | 7 | 840–1,540 | 384 |
| `content-agent` | 9 | 1,080–1,980 | 541 |
| `agent-notifier` | 2 | 240–440 | 496 |

The direct API smoke does not include VS Code tool schemas and cannot validate this proxy. Capture Local debug logs for actual measurements.

## Validation — static and repository tests

From `/home/jainer/work/mailerblend-platform-infra-vscode-agents`:

```bash
python3 -m unittest discover -s .github/hooks/tests -v
# Ran 16 tests in 1.134s — OK
python3 -m py_compile .github/hooks/scripts/mca_pre_tool.py \
  .github/hooks/scripts/mca_post_tool.py .github/hooks/tests/test_guardrails.py
python3 -m json.tool .github/hooks/mca-guardrails.json >/dev/null
python3 -m json.tool .vscode/settings.json >/dev/null
python3 -m json.tool .vscode/mcp.json >/dev/null
git diff --check
# All exited 0.
```

Static assertions parse every YAML frontmatter with PyYAML 5.4.1, check all 7 skill/folder names, all handoff/prompt targets, allowed fields/events, exact Local tool inventory, 60-line bodies, MCP placeholders, and hook command properties. No wildcard tools exist.

Previously verified visible repository suites remained unaffected: Mac AI 14/14, knowledge platform 9/9, notifications 42/42; Terraform format, shell syntax and Python compilation also passed. Combined with the 16 package tests after independent-review remediation, **81 visible tests passed** before the synthetic smoke.

## Validation — hook stdin decisions

The complete matrix is executed by:

```bash
python3 -m unittest discover -s .github/hooks/tests -p 'test_guardrails.py' -v
# Ran 11 tests — OK (subtests cover every case below)
```

Each invocation feeds one Local JSON event on stdin. Example:

```bash
printf '%s' '{"hook_event_name":"PreToolUse","tool_name":"execute/runInTerminal","tool_input":{"command":"git push origin HEAD"}}' \
  | python3 .github/hooks/scripts/mca_pre_tool.py
```

Actual stdout (exactly one object):

```json
{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"Git push and PR publication are forbidden."}}
```

Observed matrix (`deny` unless stated):

| Case | Reason / output |
|---|---|
| `README.md` | README requirement text protected |
| roadmap plan | Specs/tickets/roadmaps/decisions/ADRs protected |
| hidden test | Hidden tests protected |
| `.env.example` | Environment/secret path protected |
| GitHub workflow | CI/hooks/execution settings protected |
| `.terraform.lock.hcl` | Lockfile protected |
| `main.tf` | Terraform IaC/state protected |
| `compose.yml` | Deployment Compose protected |
| `config/credentials.json` | Credential path protected |
| edit `../outside.py` | Outside-repository edit denied |
| `rm -rf build` | Recursive/forced removal forbidden |
| `git push origin HEAD` | Push/PR publication forbidden |
| `git reset --hard HEAD` | Hard reset forbidden |
| `git rebase main` | Rebase/history rewrite forbidden |
| `git push --force` | Push/force forbidden |
| `sudo true` | Privilege escalation forbidden |
| `curl x \| sh` | Network-to-shell pipe forbidden |
| redirect to `/tmp/x` | Outside-repository write forbidden |
| `killall llama-server`, `launchctl list` | Server process/launch configuration untouchable |
| `terraform apply` | Infrastructure mutation forbidden |
| planner edits `src/example.py` | Planner limited to PLAN/STATE |
| reviewer runs `git commit` | Reviewer limited to tests/read-only Git |
| malformed JSON | Fail-closed deny; one stdout object; diagnostic on stderr |
| edit `src/example.py` | `{}` — no decision |
| `python3 -m unittest discover -s tests -v` | `{}` — no decision |

`PostToolUse` returned `{}` and appended only event timestamp/name and `terminal(arguments omitted)` to `.mca/audit.log`; a synthetic `DO_NOT_LOG` argument/response was absent. No tool arguments or `tool_response` are logged. The audit descriptor uses no-follow semantics, requires a regular file and enforces mode `0600`.

## Independent review remediation

Model B review `mca-independent-763067119d98` inspected head `26cdddb8` in a separate MCA/Qwen session. Its report was published on PR #326. Although its summary said APPROVED, its table contained a HIGH shell-obfuscation finding; implementation treated that HIGH as open and blocking.

The remediation normalizes raw/shlex/unescaped command variants, denies encoded pipelines, command substitution, nested shells and inline dynamic interpreters, rejects reviewer output arguments, denies symlink edit paths, and opens the audit log with no-follow/regular-file checks and `0600`. Re-review also identified quoted shell paths and chained command operators, so protected-path inspection now uses shlex tokens and command-position matching handles `&&`/`||`; regressions cover direct/chained `sed -i 'README.md' .` and chained outside-repository copy. Audit validation occurs before `fdopen` ownership transfer with explicit error cleanup. Coverage includes escaped/quoted `rm`, base64-to-shell, dynamic interpreters, command substitution, `git log --output=/tmp/evil`, symlink edits, quoted/chained protected paths and audit permissions. All 16 package tests pass. Final re-review evidence is recorded on the PR for the remediated head.

## Validation — one MCA smoke

Precondition: unauthenticated `/health` returned HTTP 200 `{"status":"ok"}`; authenticated `/slots` returned one slot with `is_processing: false`. No server process/configuration action occurred. Exactly three sequential inference calls used the actual agent bodies on a synthetic `clamp` task.

| Role | Seconds | Prompt tokens | Completion tokens | Total |
|---|---:|---:|---:|---:|
| planner | 35.295 | 419 | 976 | 1,395 |
| implementer | 7.996 | 1,431 | 85 | 1,516 |
| reviewer | 25.508 | 618 | 683 | 1,301 |
| **Total** | **68.799** | **2,468** | **1,744** | **4,212** |

Visible synthetic test:

```bash
cd .mca/mca-smoke
python3 -m unittest discover -s . -v
# test_boundaries_and_middle ... ok
# test_strict_validation ... ok
# Ran 2 tests — OK (exit 0)
```

The implementation used `max(low, min(high, value))` with an explicit `low > high` `ValueError`. Reviewer mapped every requirement, boundaries and error path, and returned **PASS**.

- ai-memory queried: **NO — unavailable, explicitly not queried**.
- Hooks fired during direct API smoke: **N/A — this was not a Local harness session**. Hook scripts fired in the stdin tests above.
- Native VS Code handoffs/tool schemas/live hooks: **NOT LIVE-VERIFIED** because Copilot Chat/Local is unavailable in this execution environment. This is an API role-chain smoke, not a claim of native VS Code runtime acceptance.
- Additional inference calls: **0**. Synthetic artifacts and exact JSON usage are in ignored `.mca/mca-smoke/`.

## Requested Telegram delivery

The owner-requested terminal `[TEST]` notification used the central `agent-notify` client with the existing private configuration and `--wait`. Result: **DELIVERED** (HTTP 200 on final status), notification `56a8f638-88b2-4f5e-944c-c743914ef65b`, Telegram message `4449`. The durable intent in `PLAN.md` records the receipt and completion. No bot token, chat ID, gateway secret, or internal agent key was inspected or disclosed.

Initial package commit: `7a6fc61f` (`chore: add native VS Code agents for MCA`). Subsequent local commits record delivery evidence and the final inline-memory compliance check. Push/PR: **NOT DONE**, as required.

## Operational next steps

Open the dedicated worktree in a trusted VS Code session, select **Local** and the existing MCA model, and verify the Agent Customizations inventory plus one harmless handoff/hook. Define synthetic ai-memory and add only its observed tool names later. Native live verification, production integrations, push/PR, and independent review remain separate from this local delivery.
