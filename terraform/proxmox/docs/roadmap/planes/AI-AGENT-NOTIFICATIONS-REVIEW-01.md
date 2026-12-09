# Review 01 · AI Agent Notifications · matriz de resolución

- **Issue/PR:** #314 / #315
- **Baseline revisado:** `b42ecba99033beacfd54ac2516c40c51e7c5cf2e`
- **Ronda:** `review-01`
- **Estado:** todos los hallazgos confirmados y corregidos en rama; revisión independiente pendiente
- **Restricciones:** sin merge, producción ni nuevas entregas reales Telegram

## Hallazgos P1

| Finding | Confirmación y root cause | Corrección y referencias | Regresiones/evidencia | Estado |
|---|---|---|---|---|
| **P1-01 Worker recovery** | `recover_interrupted()` solo se llamaba al arranque y no existía fencing: un lease antiguo podía sobrescribir estado. | Recuperación periódica y heartbeat en `worker.py:25,44,232`; `lease_token` UUID por claim en `worker.py:63`; guards en `begin_attempt`, `finish_success/failure` (`worker.py:80,104,135`). Migración añade `lease_token` y `worker_state`. | QA `periodic recovery, concurrent fencing and ambiguous 5xx`: recuperación sin reinicio, dos actores concurrentes, stale worker rechazado y estados ambiguos. **PASS**. | **RESOLVED** |
| **P1-02 Rate limiting concurrency** | COUNT+INSERT permitía superar el límite con transacciones simultáneas. | `pg_advisory_xact_lock(hashtext(agent))` cubre recheck, COUNT e INSERT en `repository.py:47-83`; conflictos PK se devuelven 409. | 45 transacciones PostgreSQL reales/16 hilos: exactamente 30×202 y 15×429. n8n devolvió 429 + `Retry-After:60`. **PASS**. | **RESOLVED** |
| **P1-03 Ambiguous responses** | Todo 5xx se reintentaba como si Telegram no hubiera aceptado. | `_response_result` exige sobre válido (`ok:false`, código y descripción) para retry 5xx; vacío/HTML/inválido y 200 inválido son `unknown_result`, sin retry (`telegram_client.py:50-88`). | Unitarias 502/503/504 inválidos, sobre 502 válido, 200 inválido. QA 503 inválido→UNKNOWN, 503 válido→2 intentos. **PASS**. No se afirma exactly-once. | **RESOLVED** |
| **P1-04 Request body limits** | Se confiaba en Content-Length y no había límite efectivo de stream. | `routes.py:30-60`: validación de header y lectura incremental con tope 2.200.000 bytes. n8n `N8N_PAYLOAD_SIZE_MAX=3` MiB (`infra-pulpo/compose/docker-compose.yml:40` y QA). | Oversized/chunked directos 422; malformed 422 o cierre parser; Content-Length inválido 400; n8n corta por límite (500 genérico o reset) sin fila persistida. **PASS**. | **RESOLVED** |
| **P1-05 Secret redaction** | Cobertura limitada a pocos formatos; faltaban JSON, cookies, AWS/cloud, conexiones y metadatos. | `contract.py:27-73` añade JSON, headers/cookies, AWS/Google signed URLs, connection strings y tokens comunes; nombres de informe se redactan/sanitizan (`contract.py:165-180`). | Unitarias con credenciales exclusivamente sintéticas. QA n8n confirma `execution_entity=0`, settings `none/false` efectivos y secreto original ausente en EVA/mock. **PASS**. No se afirma detección total ni ausencia en memoria transitoria. | **RESOLVED** |
| **P1-06 Operational readiness/monitoring** | Health solo comprobaba configuración, no operación real. | `operations.py:8-60`: DB+esquema, heartbeat, queue depth/age, FAILED/UNKNOWN; `/health` y `/metrics` (`routes.py:115-143`). Worker heartbeat periódico. Scrape y alertas en `infra-prom/config/{scrapes,rules}/agent-notifications.yml`. | Readiness fresco 200, heartbeat envejecido 503 y recuperación; métricas Prometheus presentes. **PASS**. Activación productiva del scrape queda gate documentada, sin stack nuevo. | **RESOLVED** |
| **P1-07 n8n HTTP status propagation** | ResponseCode/Headers no se propagaban; n8n exige `options` y `fullResponse`. | HTTP Request `fullResponse=true`, `onError=continueRegularOutput`; normalización 503; Respond `options.responseCode` y Retry-After en workflow JSON:33-54,89-110. | n8n E2E: 202, 200, 401, 409, 422 y 429+Retry-After. Parada aislada API: webhook y CLI reciben 503; API restaurada. **PASS**. | **RESOLVED** |
| **P1-08 Persistent intent** | La regla era documental y no había prueba de recuperación efectiva. | Bloque JSON gestionado en planes existentes, `infra-pulpo/agent-notifications/intent.py:20-110`: load/write, compaction, handoff, entregas, periodicidad/parada. No hay nuevo task manager. | 5 tests deterministas cubren restart, compaction, handoff, completion-only, failed/blocked, entrega y periodic stop. **PASS**. Son pruebas del artefacto de plan, no una conversación humana simulada. | **RESOLVED** |

## Hallazgos P2

| Finding | Confirmación y root cause | Corrección y referencias | Regresiones/evidencia | Estado |
|---|---|---|---|---|
| **P2-01 Strict contract** | `event`/`severity` no eran hashables seguros, UUID libre y PK podía producir 500. | Tipos estrictos y UUID en `contract.py:104-139`; `ON CONFLICT DO NOTHING` + recheck PK/agente/key en `repository.py:47-99`. | n8n 422 para lista/tipos/UUID inválido; misma UUID con otra key devuelve 409, nunca 500. **PASS**. | **RESOLVED** |
| **P2-02 Lossless fragmentation** | `rstrip/lstrip` eliminaba espacios e indentación relevantes. | `render.py:50-81`: cortes sin trim, separadores incluidos y `unsplit_message` para auditoría de reconstrucción. | Unicode, emojis, código, saltos, texto sin separadores y marcador `[Part]`; reconstrucción exacta en todas las muestras. **PASS**. | **RESOLVED** |
| **P2-03 Long report usability** | Un informe extenso podía generar decenas/cientos de mensajes. | `delivery_format=AUTO/TEXT/DOCUMENT` en `contract.py:184-192`, schema y CLI. AUTO >12.000 caracteres crea `eva-full-result.txt`; TEXT conserva fragmentación explícita. | TEXT largo sigue fragmentado; AUTO produce un resumen + un documento. **PASS**. La elección explícita del usuario prevalece. | **RESOLVED** |
| **P2-04 Reproducible deployment** | `latest` no garantizaba código/imagen/SHA; faltaban paginación y método real n8n. | `EVA_BACKEND_IMAGE` compartido por API/workers, `prepare-image.sh`, guard `security.py:65-71` que exige `eva-backend:sha-<40-SHA>` cuando se activa. Deploy n8n usa `PUT`, cursor y backup 0600. | Mock API con dos páginas, update existente, PUT (no PATCH), backup y deactivate seguro. Pin acepta SHA-40 y rechaza latest. **PASS**. | **RESOLVED** |

## Evidencia común

- **29 pruebas unitarias/artefactos PASS** en la validación local de esta ronda.
- **16/16 casos herméticos CT637 PASS** desde build/reset limpio; outbox final sin pendientes.
- **503 extremo a extremo PASS** para webhook y CLI, con API restaurada.
- **29 pruebas locales** y QA cubren los 12 hallazgos; no hay hallazgos marcados Not applicable.
- Recepción humana previa confirmada por PO para `5fd858be-4a5c-4c01-94ec-fc684ce0d2ee` y `bec9c4d4-afbe-46be-9a87-089a3cb4b387` (documento + cuatro fragmentos).
- Evidencia final se publica como `2026-12-08-agent-notifications-review-01-qa.json` y `2026-12-08-agent-notifications-review-01-503.json` vinculada al SHA definitivo.

## Gates restantes

Revisión independiente del nuevo SHA, CI final, publicación Outline con identidad autorizada disponible y cualquier merge/despliegue productivo. **READY_FOR_INDEPENDENT_RE_REVIEW** una vez completado el empaquetado final; no implica aprobación ni producción.
