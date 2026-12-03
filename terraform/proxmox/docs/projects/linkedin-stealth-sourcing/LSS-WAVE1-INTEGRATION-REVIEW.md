# Wave 1 combined integration review

- **Initial base:** `06e45713a02c3f1d6829035c815de213809bf7dc`.
- **Updated base:** `8f4844dc2b5048d9e8bbf3dd8d73721a175b1ce5` after concurrent #241/#242 and #182.
- **Local-only candidate:** `82bb1dd4eecdc6e3111db765805bc9b17f599043`; never pushed or merged to main.
- **Changed paths:** 31; shared path intersection between PR #244 and #245: zero.

Main synchronization initially conflicted in ROADMAP/CURRENT-STATUS. Both documentation
streams were preserved. After synchronization the candidate merged cleanly.

## Combined evidence

- Focused CRM: **13 passed**.
- Worker security: **7 passed**.
- Full CRM: **42 passed, 16 skipped, 2 failed**, exit 1; identical pre-existing #246 cases.
- Isolated nft syntax/load/reapply, INPUT/FORWARD allow/deny, established responses,
  SSH/monitoring, browser denial and rollback: PASS on the candidate.
- Actual Docker NAT/DOCKER-USER and IPv6 runtime: NOT TESTED.
- `git diff --check`: PASS.

## Merge order and governance

Recommended order remains #244 then #245, with #245 rebased/reconciled and combined
checks rerun after #244 integrates. Neither is currently eligible.

The base now enforces rule 06 independent-review governance. This review/remediation
session is not a separate session independent of implementation and therefore cannot
supply an A/B independent approval. Both PRs are high-risk (migration/auth/firewall):
they require a new independent report on exact final SHA/base, resolved HIGH findings,
required checks, explicit owner integration acceptance and residual-risk/reversal approval.
This technical report does not authorize or recommend immediate integration.
