# AI Agent Notifications — EVA Telegram · Implementation Plan

- **Issue:** [#314](https://github.com/eduardo152030/mailerblend-platform-infra/issues/314)
- **Estado:** `MERGED` como `0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5`; árbol idéntico al aprobado. `READY_FOR_PRODUCTION_DEPLOYMENT` con owner/API key/autorización pendientes; producción no modificada.
- **PR:** [#315](https://github.com/eduardo152030/mailerblend-platform-infra/pull/315) · **MERGED** `0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5`
- **Despliegue:** [plan productivo y gates](../runbooks/AGENT-NOTIFICATIONS-PRODUCTION.md)
- **Ronda/base:** `review-02` · `a875a277653a3f95abbd69caecfd4018fff640f0`
- **Rama:** `feat/agent-eva-telegram-notifications`
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-agent-notifications`
- **Fecha/riesgo:** 2026-12-07 · Europe/Madrid · alto (auth, secretos y comunicaciones)

## 1. Discovery verificado

- CT622 EVA presta API, PostgreSQL y cliente Telegram. El envío del 2026-12-07 21:18:47 CET obtuvo `message_id=4419` y recepción humana confirmada.
- CT619 `infra-pulpo` ejecuta n8n 2.8.3/PostgreSQL 16; `http://192.168.1.119:15678/healthz` responde OK. Existe `EVA - Telegram Human Reminders`, inactivo; se auditará sin activarlo.
- El historial n8n se poda. Los outbox CRM aportan el patrón transaccional, `SKIP LOCKED` y backoff, pero no se comparten tablas ni destinatarios.
- Muestra CT637: 18 GiB libres y ~4,9 GiB RAM disponible. Se preservan sus cuatro proyectos. `agent-notifications-qa` tendrá red, volúmenes, bases, n8n y secretos sintéticos propios.
- Outline/Draw.io/PlantUML son la plataforma oficial. TLS de Outline verifica; no había token de publicación en el entorno inicial.

## 2. Arquitectura decidida

1. Workflow n8n `AI Agent Notifications - EVA Telegram`: entrada de envío/consulta, reenvía auth de agente y añade credencial gateway privada.
2. Rutas internas EVA: validan gateway + clave individual. El contrato no acepta `chat_id`; EVA resuelve solo el propietario configurado.
3. Outbox durable en PostgreSQL EVA: solicitudes, entregas e intentos; `(agent,idempotency_key)` y `(project,occurrence_key)` únicos para deduplicar también handoffs; hash de contenido.
4. Worker separado basado en la imagen EVA, sin puerto: leases, recuperación, pacing, reintentos, fragmentos, documentos y retención. Perfil desactivado por defecto.
5. Sin nuevos DNS/puertos productivos ni cambios CT109. CLI Python estándar para Linux/macOS/WSL; nunca recibe token Telegram.
6. Regla 17 opt-in: intención/periodicidad persisten en plan/issue, son criterio de aceptación y terminan con la tarea.

## 3. Componentes

**Reutilizados:** cliente Telegram EVA (ampliado para documentos/mock QA), FastAPI/SQLAlchemy/PostgreSQL/red EVA, n8n y Header Auth, patrón outbox CRM, workflows QA inmutables y plataforma documental.

**Nuevos:** esquema `agent_notifications`, modelos/contrato/rutas/worker/CLI, workflow y desplegador n8n, Compose/lifecycle/mock QA, regla `.clinerules/17-agent-task-notifications.md`, runbook/recuperación y diagrama.

## 4. Contrato, seguridad y retención

- Los diez eventos y metadatos solicitados, más `environment`; campos no aplicables opcionales.
- Bearer individual + agente + gateway; comparación constante, límites por agente y cuerpo máximo.
- Redacción antes de persistir; URLs validadas; secretos fuera de logs/evidencias.
- Fragmentos <=4096 caracteres. `--report-file` envía completo `.md`/`.txt` y declara redacciones.
- Backoff/`Retry-After`, timeouts. Resultado de red ambiguo = `DELIVERY_UNKNOWN`, sin reenvío ciego.
- Contenido 30 días; metadatos/entregas 90 días; limpieza automática y recuperación documentada.

## 5. Ejecución

- [x] Issue, worktree, base y discovery inicial.
- [x] Plan, ADR y arquitectura inicial.
- [x] Persistencia, API, worker, Telegram y CLI.
- [x] Workflow n8n y despliegue declarativo inactivo por defecto.
- [x] Regla compartida, runbook, recuperación y uso multiagente.
- [x] 14 unitarias/contrato/seguridad y PostgreSQL real.
- [x] Commit candidato, QA hermético aislado CT637 y matriz E2E: 11/11 PASS limpio.
- [x] Seis pruebas TEST reales al destinatario central: DELIVERED, IDs 4420–4429.
- [ ] PlantUML/evidencias/PR listos; Outline y revisión independiente pendientes.
- [ ] Integración/producción: **BLOCKED**, gates posteriores.

## 6. Aceptación y gates

QA cubre completed/failed/blocked/PR, informe, >4096, 429/5xx, timeout ambiguo, duplicados, payload conflictivo, auth/rate limit, persistencia/recovery, documento, consulta, redacción, retención y no impacto. Toda entrega real usa prefijo `TEST` y destinatario central.

El encargo autoriza implementación y QA aislado solicitado. Antes del despliegue se fijan SHA, recursos, baseline y lifecycle. Sin firewall/DNS/recursos ajenos. Producción exige PR revisado, SHA aceptado, backup/migración/rollback, secretos privados, workflow inicialmente inactivo y activación separada.

Rollback QA: detener solo `agent-notifications-qa` y limpiar exclusivamente recursos propios por lifecycle. Rollback productivo propuesto: desactivar workflow/worker conservando outbox; revertir imagen API verificada; no borrar tablas.

## 7. Review 01 · correcciones independientes

Se reprodujeron los doce hallazgos P1/P2. La [matriz de resolución](AI-AGENT-NOTIFICATIONS-REVIEW-01.md) documenta root cause, archivos/líneas, pruebas y estado RESOLVED para todos.

Cambios: recovery periódico + fencing UUID, advisory lock transaccional, 5xx ambiguos conservadores, streaming limitado, redacción ampliada, readiness/métricas, propagación n8n completa, intención persistente en planes, UUID/PK controlados, fragmentación lossless, informes AUTO/TEXT/DOCUMENT y pin de imagen/despliegue n8n reproducible.

Validación `review-01`: 29 pruebas unitarias/artefactos, 16/16 herméticas limpias y 503 extremo a extremo PASS. No se repitieron mensajes reales. El propietario confirmó recepción humana del documento y cuatro fragmentos previos. Siguiente paso: paquete final, CI y nueva revisión independiente; Outline continúa pendiente de credencial autorizada de escritura. Merge y producción permanecen BLOCKED.
