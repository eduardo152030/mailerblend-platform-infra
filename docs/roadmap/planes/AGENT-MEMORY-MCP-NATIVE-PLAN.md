# Plan: Native MCP client integration and memory/event contracts (#332)

## Metadata
- **Status**: approved (overnight mission)
- **Related issue**: https://github.com/eduardo152030/mailerblend-platform-infra/issues/332
- **Parent epic**: #309
- **Branch**: `feat/agent-memory-mcp-native`
- **Worktree**: `/home/jainer/work/mailerblend-platform-infra-overnight-mcp`
- **Base SHA**: `a79c414d2a9234a4b8715418672ba7a9c486d4c7`
- **Scope owner**: Kimi_Moonshot (coordinator)
- **Delegated owner**: Mac Coding Agent (MCA)

## Scope

Deliver the native MCP client integration and foundational contracts for the centralized multi-project agent memory platform (CT640).

Includes:
1. **Phase A** — Upstream capability discovery for `ai-memory` v3.7.4 (tool catalog, schemas, auth, events, persistence, multi-project scoping).
2. **Phase B** — Proposed MCP tool contracts mapped to native tools.
3. **Phase C** — Structured event envelope and correctness rules.
4. **Phase D** — Future analytics feasibility matrix.
5. **Phase E** — L1/L2/L3 maturity status.
6. **Phase F** — Native MCP client configuration for Kimi and MCA.
7. **Phase G** — Lifecycle hook design and CT640 fallback semantics.
8. **Acceptance tests** — Isolated integration tests and a short real-agent collaboration exercise.
9. **Documentation** — Runbooks, capability matrix, event contracts, security model, maturity matrix.

Explicitly excluded:
- Codex live integration (BLOCKED_BY_PROVIDER_QUOTA).
- Production deployment of unfinished functionality.
- Closure of #309, #311 or T06-P acceptance.
- Authorization hardening (#329) and least-privilege runtime (#330); tracked separately.
- Dashboard implementation.

## Workstream allocation

- **Kimi**:
  - Upstream tool catalog and capability matrix.
  - Tool contract mapping and proposed adapter semantics.
  - Kimi native MCP client configuration and tests.
  - Cross-agent coordination, PR governance and morning report.

- **MCA**:
  - Independent upstream capability verification.
  - Event envelope schemas and compatibility tests.
  - MCA native MCP client configuration.
  - Cross-review of Kimi's implementation.

- **Coordinated**:
  - Lifecycle hook design.
  - Cross-agent acceptance exercise.
  - Security review.
  - Documentation consolidation.
  - EVA Telegram final report.

## Acceptance criteria

- [ ] Actual upstream tool catalog captured with 27 tools and schemas.
- [ ] Capability matrix covers all proposed tools with native/adapter/blocked classification.
- [ ] Tool contract document defines input/output schemas, auth, scope, idempotency and event emission.
- [ ] Event envelope versioned and multi-project aware.
- [ ] Native MCP client configs for Kimi and MCA tested for discovery and tool invocation.
- [ ] Isolated integration tests pass for tool discovery, auth rejection, multi-project isolation and event export.
- [ ] Real-agent collaboration exercise completes within 6 contributions / 10 minutes with correlation evidence.
- [ ] All new PRs registered for retrospective Codex review.
- [ ] Final report persisted in CT640 and delivered via EVA Telegram.

## Known blockers

- Codex provider quota exhausted; no live Codex work.
- #329 and #330 deferred; do not duplicate.
- #311 / T06-P remains NO-GO.
