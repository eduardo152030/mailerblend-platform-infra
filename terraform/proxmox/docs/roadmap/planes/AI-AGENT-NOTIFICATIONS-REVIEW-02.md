# Review 02 · AI Agent Notifications · matriz de resolución

- **Issue/PR:** #314 / #315
- **Baseline revisado:** `a875a277653a3f95abbd69caecfd4018fff640f0`
- **QA funcional R02:** `2ba5f900c935e757eecef311470d0f81b861f4e4`
- **QA package/arnés:** `858db076640bc4b01bfc32d5d85b1c5967b874e5` (desde functional solo cambia `monitoring/acceptance.py`)
- **Ronda:** `review-02`, cuatro hallazgos P1; sin rediseño, merge, producción ni Telegram real.
- **Estado:** `READY_FOR_FINAL_INDEPENDENT_REVIEW` con la limitación explícita de runtimes Codex/OpenCode en R02-03.

## Hallazgos

| Finding | Root cause | Corrección | Validación | Estado |
|---|---|---|---|---|
| **P1-R02-01 Prometheus auth mismatch** | Scrape usaba Bearer, health/metrics exigían gateway header. | `AGENT_NOTIFICATIONS_MONITORING_TOKEN` dedicado; `authenticate_monitoring()` exige Bearer y no acepta gateway. Scrape usa `eva-agent-notifications-monitoring`. | promtool config/rules válidos; scrape autenticado 200/target UP; bearer inválido 401/target inválido DOWN; archivos solo legibles por Prometheus, sin secretos en evidencia. | **RESOLVED** |
| **P1-R02-02 Operational monitoring correctness** | Heartbeat acoplado al delivery; sin scrape-down; `increase()` sobre gauges; excepciones DB podían escapar readiness. | Heartbeat async cada 5 s independiente de I/O; stale 15 s. Alerta `EvaAgentNotificationsScrapeDown`; FAILED/UNKNOWN como gauges actuales `>0`; SQLAlchemyError→503. | Worker, API y PostgreSQL detenidos y recuperados; backlog, FAILED y UNKNOWN firing/recovery; documento de 20 s con worker saludable. | **RESOLVED** |
| **P1-R02-03 Real agent integration acceptance** | Intent/unit tests no demostraban experiencia de agente real. | Identidad `cline` autorizada en QA; ejecución real Cline con prompt natural, sin comando en la solicitud, descubrimiento por AGENTS/Rule 17/runbook. | Cline real: tarea pequeña, completion-only, PENDING/recibo, compactación/reanudación sin duplicado, progreso periódico y parada; 3 llamadas mock. Codex intentó ejecutarse pero usage limit bloqueó; OpenCode no instalado. No se afirma compatibilidad real de esos runtimes ni handoff cross-runtime. | **CLINE PASS; CROSS-RUNTIME LIMITED** |
| **P1-R02-04 Durable obligation and dedup** | `should_notify()` ignoraba entregas; completion ocultaba obligación; idempotency por agente permitía duplicado en handoff. | `work_status` separado de `notification_status`; PENDING antes del intento, notification_id/recibo persistentes; UNKNOWN requiere reconciliación y no avanza periodicidad; occurrence identities periódicas. `occurrence_key` único por proyecto/tarea/evento/ocurrencia, independiente de agente. | 6 regresiones nuevas de intent; E2E codex→kimi secuencial y concurrente devuelve recibo original (202+200) y cero llamadas extra; contenido distinto 409. Cline real reanudación sin duplicado. | **RESOLVED** |

## Evidencia

- `2026-12-08-agent-notifications-review-02-qa.json`: 17/17 casos herméticos, 37 pruebas locales.
- `2026-12-08-agent-notifications-review-02-monitoring.json`: promtool, targets y alertas firing/recovery.
- `2026-12-08-agent-notifications-review-02-agents.json`: ejecución real Cline y limitaciones Codex/OpenCode, sin confundir tests simulados con agentes reales.
- `2026-12-08-agent-notifications-review-02-503.json`: webhook y CLI 503 con API restaurada.

## Gates restantes

1. Revisión independiente final y aceptación del SHA.
2. Para cerrar la limitación R02-03 cross-runtime, disponibilidad real de Codex u OpenCode autorizado; repetir solo la transferencia natural con mock si el revisor la exige.
3. Outline requiere credencial **Content Agent** autorizada con escritura en la colección de runbooks/arquitectura. No hay variable/credencial disponible; no se usó sesión humana ni credencial de otro agente.
4. Merge y producción siguen separados: backup, migración aditiva, secretos gateway/monitoring/agentes, imagen SHA-40, workflow inactivo, scrape/reglas y activación controlada.
