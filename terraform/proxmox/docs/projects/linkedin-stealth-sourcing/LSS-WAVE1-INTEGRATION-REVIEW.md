# Wave 1 combined integration review

## review-02 — 03/12/2026

- Base común actual: `d9d5cf739b007c989cd090fc159ad36002756830`.
- #244 sincronizado `eeac563b79b18b98506d0943e4db8e696818ea67`: 58 passed/2 failed/0 skipped.
- Árbol temporal basado en ese #244 más el archivo `test_l4_release_profiles.py` del PR #253: 60 passed/0 failed/0 skipped. Es working tree desechable, sin commit/push/merge.
- #245 tiene una ronda provider posterior; exige una integración nueva con el HEAD final de ambos PR antes de cualquier aceptación. No reutilizar `82bb1dd4` como evidencia actual.
- Toda evidencia de esta sesión es implementación/prueba, no revisión independiente.

## Histórico — review-01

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
