# ISSUE-364 — Handoffs y notificaciones EVA con cero inferencia comercial rutinaria

- **Estado:** READY_FOR_INDEPENDENT_REVIEW
- **Issue:** [#364](https://github.com/eduardo152030/mailerblend-platform-infra/issues/364)
- **Rama:** `ops/issue-364-token-savings`
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-issue-364`
- **SHA base:** `5aae2211cce69c3464e8d26c42fff01df7d30ad6`
- **Fecha:** 2026-12-13 (Europe/Madrid)

## Verificación de dependencias previas

- **Notificaciones EVA (`agent-notify`):** cliente Python stdlib puro; transmisión, reintentos, clave de idempotencia determinista y verificación `--status-id` ya funcionan con **0 llamadas LLM** (PRs #315–#319, #414).
- **Intención persistente (`intent.py`):** bloque JSON en el plan con `compact_plan`, `handoff_intent`, deduplicación por `occurrence_key` y reconciliación de `DELIVERY_UNKNOWN` (Regla 17).
- **Espera local (`wait-mca.sh`):** monitor determinista por `pidfd` (PR #383), sin polling comercial.
- **Brecha cubierta aquí:** no existía un constructor determinista y acotado del contexto de handoff a partir de Git + `intent.py`.

## Alcance y límites

- Nuevo script stdlib `services/infra-pulpo/agent-notifications/handoff-pack.py` (<16 KiB de salida) que extrae SHAs, commits, diff-stat, estado del árbol y eventos pendientes del plan sin inferencia comercial.
- Pruebas y benchmark reproducible en `tests/agent_notifications/test_handoff_pack.py`.
- **Sin nuevas plataformas, dashboards ni frameworks.** Sin cambios en producción ni envíos reales a Telegram.
- **Limitación de telemetría:** Kimi CLI (`stream-json`) reporta contadores de tokens comerciales como `null`. No se inventan porcentajes de ahorro facturado; se mide el tamaño del contexto de handoff (bytes y tokens estimados `bytes/4`) y el número de llamadas a inferencia en las etapas rutinarias.

## Mediciones reproducibles

- Ejecución sobre el worktree de #364: `pack_bytes = 554` (~139 tokens estimados), `commercial_llm_calls = 0`.
- Benchmark con transcript sintético representativo de 500 líneas de lectura (~104 KiB): reducción de contexto de entrada >95 % frente al pack estructurado (estimación de tamaño, no facturación).
- Etapas con 0 llamadas comerciales demostradas: empaquetado de handoff, espera de MCA, transmisión y consulta de estado EVA.

## Criterios y pruebas

- [x] `python3 -m unittest discover -s tests/agent_notifications -p 'test_handoff_pack.py' -v` → 3/3 OK.
- [x] Revisión independiente del diff (Mecanismo B) pendiente.
- [ ] Telemetría de tokens facturados por proveedor: bloqueada por falta de contadores en el harness del CLI; requiere exportador de uso del proveedor si se quiere ahorro facturado exacto.
