# EVA Agent Notifications · primer informe productivo

**Fecha:** 2026-12-08 · Europe/Madrid
**Estado:** PRODUCTION_DEPLOYED — pendiente confirmación humana de recepción
**Issue:** #314 · **PRs:** #315 y #317

## Integración y revisión

- PR #315: APPROVED_FOR_MERGE y squash merge `0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5`.
- PR #317: merge documental `d9a662b56e72e856017ee0efff010d1d9c9b5c21`.
- Árbol funcional aprobado/main: `38af3efb8fc20c118cb45e50aec616f655de442f` (idéntico).
- Validación previa: **42 pruebas locales PASS**, **18/18 QA hermético PASS**, **CI 2/2 PASS**.

## Backup y recuperación

- Backup privado: `/mnt/storage/agent-notifications/20261208T102844Z`.
- Dump EVA y n8n, configuraciones, Prometheus e imagen rollback preservados.
- `pg_restore --list` PASS para ambos dumps.
- Restauración aislada CT637 PASS: EVA 3 usuarios y n8n 11 workflows recuperados; bases temporales eliminadas.
- Copia externa cifrada verificada: `production-backup-20261208.tar.gpg`.
- SHA256 copia cifrada: `d679f4d6a12b1507756560ac5ca22ef3fcab06089a5147bb4d4bde27f3f59f47`.
- Imagen rollback EVA preservada: `sha256:aa054e4001f73fc2b3a62ea1e347b3701e2e9f01afeeae9d5678e095df058fdb`.

## CT622 · EVA y PostgreSQL

- Imagen productiva: `eva-backend:sha-0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5`.
- Image ID: `sha256:2e1b5c822e270bd09ded5cd96ab04502eff8599f62cacf69aeba08945e3a56fd`.
- Migración aditiva `016-agent-notifications.sql` aplicada; esquema e índices presentes.
- API pública `/health`: HTTP 200; contenedor healthy.
- Readiness de agentes: PostgreSQL=true, schema=true, worker_heartbeat=true.
- Worker `eva-agent-notifications` activo con la imagen aprobada.
- Outbox inicial: 0 pendientes, 0 FAILED, 0 DELIVERY_UNKNOWN.
- Scheduler y sync existentes permanecen activos; datos de usuarios conservados.
- Destinatario propietario verificado desde la configuración original de EVA: `Blazer1x`; chat_id no copiado ni expuesto.

## CT619 · n8n

- n8n health: HTTP 200.
- Credencial Header Auth dedicada `EVA Agent Notifications Gateway` creada mediante CLI oficial.
- Workflow `AI Agent Notifications - EVA Telegram` importado y publicado mediante CLI oficial.
- Workflow ID: `N9OljCbcROqlr1Ra`; **active=true**.
- Webhook productivo registrado; solicitud sin autenticación devuelve 401.
- No se modificaron workflows ajenos. La automatización API futura requiere todavía una N8N_API_KEY owner; el despliegue actual utilizó mecanismos CLI oficiales y no depende de esa clave en runtime.

## CT610 · Prometheus

- Scrape y cinco reglas instalados en el Prometheus existente.
- `promtool check config`: PASS, 20 archivos de reglas válidos.
- `promtool check rules agent-notifications.yml`: PASS, 5 reglas.
- Target `up{job="eva-agent-notifications"}` = **1**.
- Credencial metrics-only instalada con privilegio mínimo; credencial inválida devuelve 401.
- Alertmanager y volumen Prometheus conservados.

## WSL · agentes y seguridad

- CLI `agent-notify` instalada desde el commit de merge.
- Configuraciones privadas Cline/Kimi y secretos de despliegue con modo 0600.
- No se provisionaron credenciales Codex/OpenCode; seguimiento en issue #316.
- Intención de esta aceptación persistida antes del POST; PENDING y notification_id registrados.
- Este informe se envía una única vez mediante `cline → n8n → EVA outbox/worker → Telegram` como documento Markdown completo.
- Outline permanece pendiente de identidad Content Agent autorizada; no bloquea este despliegue.

## Evidencias Git

- `2026-12-08-agent-notifications-merge.json`
- `2026-12-08-agent-notifications-production-preflight.json`
- `AI-AGENT-NOTIFICATIONS-FINAL-ACCEPTANCE.md`
- `AGENT-NOTIFICATIONS-PRODUCTION.md`

## Siguiente gate

El PO debe confirmar recepción del documento y aceptación productiva. Issue #314 permanece abierto hasta `OWNER_ACCEPTANCE_PASS`; después podrá cerrarse como DONE. Issue #316 continúa independiente para Codex/OpenCode y handoff real.
