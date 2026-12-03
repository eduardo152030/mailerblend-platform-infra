# LSS Wave 1 — CRM integrity (#195/#196/#200/#201/#203)

- **Estado:** IN PROGRESS; implementación local, sin despliegue.
- **Rama/worktree:** `feat/lss-wave1-crm-integrity`, `/home/jainer/work/mailerblend-platform-infra-lss-wave1-crm`.
- **Base y SHA inicial `implementation`:** `06e45713a02c3f1d6829035c815de213809bf7dc`.
- **Wave 0:** PR #237 MERGED; merge commit `06e45713a02c3f1d6829035c815de213809bf7dc`; 25 archivos de auditoría verificados en `origin/main`.
- **Epic:** #176; root #173.

## Alcance y orden

Grupo estrechamente acoplado para evitar migraciones contradictorias. Orden de
implementación: #195 (importación/reconciliación), #196+#200 (separar aprobación,
acción manual y lifecycle), #201 (actor JWT/contenido/atomicidad), #203 (ledger).
Una sola migración `28_linkedin_wave1_integrity.sql` y rollback asociado.

Se preserva `linkedin_leads.status` para compatibilidad, pero sus transiciones se
separan de draft/aprobación, acción manual, relación, cualificación, meeting y
oportunidad. No se cambian scoring, packs, precios ni identidades. No se crean
rutas de outreach ni verificación de provider. USER_REPORTED siempre queda
UNVERIFIED. No se ejecuta nada contra producción.

## Criterios y pruebas

- Import no inserta INVITE/COMPLETED; fixture histórica de 67 y invite legítimo.
- Reconciliación conserva valores originales, es repetible, genera pre/post y rollback.
- Aprobar/rechazar no crea conversación SENT ni outreach; digest y actor JWT.
- Aprobación usa row lock/transacción, espera digest actual y evita dobles efectos.
- Lifecycle separado con autoridad/transiciones documentadas y versión optimista.
- Ledger append-only con actor, lead, tipo, tiempos, fuente, approval, correlación,
  idempotencia y verificación; correcciones por nuevos eventos.
- Tests anon/viewer/cross-project/forged actor, concurrencia, stale content,
  duplicados, invalid transitions, import y migration forward/repeat/rollback.
- Tests unitarios y PostgreSQL desechable/socket-only con datos sintéticos;
  proveedores externos mockados y red externa no requerida.

## PR y aceptación

Un PR para el grupo CRM por compartir esquema/transacciones. Referencias #195,
  #196, #200, #201, #203 y #176, sin keywords de cierre: faltan revisión
independiente, QA y despliegue/aceptación separados. Incluir comandos, conteos,
artefactos y diff. Segunda migración idempotente y rollback probados.

## Resultado

Implementación local completa para revisión. Python 3.12: 9/9 pruebas Wave 1 PASS;
suite API 38 PASS/16 SKIP/2 FAIL, cuyos dos fallos de atribución se reproducen en
la base limpia `06e45713` y no son introducidos. OpenAPI importa 92 rutas con
actions/lifecycle; Ruff E9/F PASS; Markdown y Mermaid del state machine PASS.

Ensayo PostgreSQL 16 socket-only: fixture 67 → 67 preservadas/reclasificadas,
invitación legítima=1 y control unrelated=1 intactos; repetición=67, rollback
restaurado=67 y reapply=67. Evidencia `/tmp/lss-wave1-test-artifacts/migration-reconciliation.json`.
**PR:** [#244](https://github.com/eduardo152030/mailerblend-platform-infra/pull/244).
Revisión independiente pendiente; issues abiertos para QA/despliegue/aceptación.

## Ronda `review-02` — sincronización y ejecución PostgreSQL completa

- Base main: `d9d5cf739b007c989cd090fc159ad36002756830`; inicio tras merge: `eeac563b79b18b98506d0943e4db8e696818ea67`.
- Implementación/pruebas: sesión Cline actual; no es revisión independiente y la evidencia anterior no cubre el nuevo HEAD.
- #244 sincronizado: **58 passed, 2 failed, 0 skipped**. Los dos fallos son exclusivamente la fixture preexistente #246; las 16 integraciones PHASE3 y los 12 casos Wave 1 con `LSS_TEST_PG_BIN` se ejecutaron.
- Temporal no publicado: #244 `eeac563b…` + archivo de test de #253: **60 passed, 0 failed, 0 skipped**.
- Main intacto `d9d5cf…`: 45 passed, 2 failed, 0 skipped. No hay fallo nuevo atribuible a #244.
- Logs: `/tmp/lss-244-eeac563-all-pg16.log`, `/tmp/lss-244-eeac563-plus-246-all-pg16.log`; entorno PostgreSQL 16.16 socket-only/TCP disabled.
- Pendientes: revisión independiente del HEAD final, CI del nuevo push, rehearsal/QA CT637 y aceptación PO. No merge/despliegue.

## Ronda `review-01` — evidencia histórica

- **SHA original revisado:** `e80946db3bbf94cb868a17a1354485076772b6a5`.
- **Alcance:** auditoría completa, remediación de rollback/ambigüedad/lifecycle,
  regresiones baseline/skips e integración temporal con PR #245.
- **Hallazgos iniciales:** rollback sin guarda ante escrituras nuevas; selección de
  metadata ambigua demasiado amplia; faltan invariantes cross-dimension y carreras
  approve/reject. Suite completa sigue roja por dos tests consent-v1 preexistentes;
  16 skips son integración PostgreSQL sin `PHASE3_PG_SOCKET`.
- **Límite:** no merge, producción ni corrección de atribución fuera de alcance.
- **Resultado:** remediación `99bb8637`; 13/13 focused PASS; full 42/16/2; regresión
  preexistente #246. Main avanzó a `8f4844dc`, conflictos documentales resueltos sin
  pérdida. Integración local `82bb1dd4`: 13+7 PASS y mismos 2 FAIL/16 SKIP. Veredicto
  BLOCKED — DEPENDENCY OR QUALITY GATE; regla 06 exige sesión independiente nueva.
