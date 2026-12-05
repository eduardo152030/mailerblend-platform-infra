# Fase 7 · LSS · persistencia de research y evidencia

Estado: PROPUESTO. Rama `feat/lss-research-persistence-219`, worktree
`/home/jainer/work/mailerblend-platform-infra-lss-research-219`, base `origin/main`.
Issue #219 / #212. No se adquiere el lock de CT637 mientras Codex ejecuta E2E.

## Alcance

- Migración 31 aditiva: evidencia PLACES y ledger de requests idempotentes.
- Alta autenticada por editor humano o `X-LinkedIn-Import-Token` dedicado.
- Provenance: lead/batch, provider/model, prompt/schema versions, signal_hash,
  execution/correlation IDs, observed_at y payload mínimo permitido.
- Snapshot y detalle UI de solo lectura. Recomendaciones/qualification quedan HYPOTHESIS.
- No cambios de scoring comercial, mensajes automáticos, producción ni LinkedIn externo.

## Criterios y pruebas

- Persistencia y replay exacto conservan lead/batch/evidence IDs.
- Conflicto de key/contenido 409; batch ajeno 409; concurrencia sin duplicados.
- Payload sensible rechazado; ausencia de identidad/key bloqueada.
- Snapshot devuelve [] antes de migración y evidencia después.
- Rollback con evidencia conserva datos; no reescribe registros históricos.
- Suites existentes Wave1/atomic y UI se conservan.

No se aplicará la migración ni se desplegará sin revisión independiente y aceptación
PO exacta. Codex recibirá el contrato para E2E cuando esté revisado.
