# Final targeted acceptance · AI Agent Notifications

- **Issue/PR:** #314 / #315
- **SHA revisado:** `368354c8fdd177bbe7b37cc2504476c1c7a79162`
- **SHA funcional:** `456f8d766b6d7b433a74bf16f003ea5e11704265`
- **QA package:** `59e6798c49e85cd082513f88eec9403b8ac7cfeb` (desde funcional solo cambia `e2e.py`)
- **Estado:** `READY_FOR_MERGE_REVIEW`
- **Restricciones:** sin ampliar arquitectura, producción ni Telegram real.

## 1. Multiple authorized notification events

**Reproducido:** PR_CREATED entregado marcaba global DELIVERED y suprimía TASK_COMPLETED; los tres eventos de resultado eran notificables simultáneamente.

**Corrección:** `derive_notification_status()` agrega obligaciones aplicables por evento. `RESULT_EVENTS` selecciona exactamente un resultado según `work_status`; DELIVERED global ya no veta otras ocurrencias. UNKNOWN sigue teniendo prioridad de reconciliación.

**Regresiones:**
- PR_CREATED DELIVERED + trabajo COMPLETED ⇒ TASK_COMPLETED permanece PENDING, se entrega una vez y entonces global DELIVERED.
- COMPLETED/FAILED/BLOCKED ⇒ solo TASK_COMPLETED/TASK_FAILED/TASK_BLOCKED correspondiente es SEND; los otros dos SKIP.
- Periodicidad y UNKNOWN conservan sus contratos previos.

## 2. Occurrence identity and handoff recovery

**Corrección:** sin task_id, contrato deriva occurrence identity desde notification_id; CUSTOM_MESSAGE independientes no colisionan y un replay conserva identidad. Planes sin task_id derivan uno estable del path, evitando `default-task` compartido. `idempotency_key` mantiene unicidad por agente y conflicto 409.

**Regresiones:**
- Dos CUSTOM_MESSAGE del mismo proyecto: dos 202/DELIVERED; replay: 200 duplicate sin Telegram extra.
- Dos planes independientes: task_id y occurrence_key distintos.
- Handoff codex→kimi: recupera recibo original PENDING/QUEUED sin duplicar; intruso recibe 401 en `/notifications` y `/status`, sin notification.
- Interrupción tras PENDING y antes del POST: mismo notification_id recuperado tras handoff, una entrega y un recibo.
- DELIVERY_UNKNOWN: `RECONCILE`, `pending_notification=None`, sin reenvío ciego; UNKNOWN periódico no avanza ocurrencia.

## Evidencia y cierre

- **42 pruebas locales PASS** (5 nuevas regresiones focalizadas).
- **18/18 casos herméticos CT637 PASS**, incluido `occurrence identity and authorized handoff recovery`.
- Evidencia: `2026-12-08-agent-notifications-final-targeted-qa.json`.
- Aceptación posterior Codex/OpenCode: **issue #316**, no bloquea merge inicial Cline.
- Outline sigue bloqueado: falta credencial Content Agent autorizada con escritura; no se usó identidad humana ni de otro agente.
- Merge y producción permanecen gates separados. No se enviaron mensajes Telegram reales.
