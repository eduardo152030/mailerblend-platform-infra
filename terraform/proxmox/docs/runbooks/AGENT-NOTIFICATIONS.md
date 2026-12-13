# AI Agent Notifications · EVA Telegram

- **Issue/plan:** [#314](https://github.com/eduardo152030/mailerblend-platform-infra/issues/314) · [plan y gates](../roadmap/planes/AI-AGENT-TELEGRAM-NOTIFICATIONS.md)
- **Estado:** `MERGED` en `0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5`; 42 pruebas y 18/18 QA. [Despliegue productivo y gates](AGENT-NOTIFICATIONS-PRODUCTION.md).
- **Regla obligatoria:** [17-agent-task-notifications](../../.clinerules/17-agent-task-notifications.md).

## Política permanente: MCA como agente ejecutor por defecto

Cuando el propietario pida notificaciones, informes de cierre, resúmenes operativos o resultados programados por Telegram, **MCA es el agente ejecutor por defecto**: prepara el contenido con inferencia local Qwen4, lo envía por EVA con `--agent mac-ai` y verifica el recibo `DELIVERED`.

**Separación de roles:** se distingue siempre al agente que ejecutó la tarea de ingeniería del agente que entrega la notificación. Los agentes comerciales (Kimi/Codex) aportan evidencia estructurada cuando aplica y **no deben enviar notificaciones rutinarias si MCA puede hacerlo**. Toda excepción debe justificarse y registrarse en el plan o issue.

**Procedimiento de aprovisionamiento de la clave `mac-ai`:**
1. La clave individual ya existe en CT622 desde #333 (`AGENT_NOTIFICATIONS_AGENT_KEYS`).
2. Instalación en cliente WSL: `~/.config/agent-notify/config.env` (permisos `0600`, con `AGENT_NOTIFY_AGENT=mac-ai` recomendado) y `config.mac-ai.env` equivalente; backup de la clave legacy `cline` como `config.cline-legacy.bak` (también `0600`).
3. Uso del CLI: `agent-notify --agent mac-ai ...` siempre con identidad dedicada.
4. Verificación: usar `--wait` o consultar con `--status-id UUID`. Solo `DELIVERED` confirma entrega.
5. Idempotencia: usar `--idempotency-key` y `--occurrence-id` estables para reintentos sin duplicados.
6. Solución HTTP 401: verificar que `config.env` (o `config.mac-ai.env`) tiene la clave `mac-ai` instalada (no la legacy `cline`). El archivo debe ser `0600` y contener `AGENT_NOTIFY_URL` y `AGENT_NOTIFY_TOKEN` válidos.

**Alertas automáticas de monitorización:** siguen siendo independientes de esta política; no se modifican por la activación de MCA como notificador.

## Arquitectura y secretos

`agent-notify` llama a n8n `…/webhook/agent-notifications/v1`. El workflow añade Header Auth y reenvía la clave individual a EVA. EVA valida ambas, persiste PostgreSQL y devuelve `202 QUEUED`. El worker resuelve el propietario por `AGENT_NOTIFICATIONS_OWNER_USERNAME` y usa el token ya custodiado por EVA.

Los agentes nunca configuran `TELEGRAM_BOT_TOKEN`, `AGENT_NOTIFICATIONS_GATEWAY_TOKEN`, `chat_id` ni una URL Telegram. No se añaden puertos/DNS productivos: se reutiliza HTTPS de EVA y n8n, con autenticación extremo a extremo. La red y firewall productivos no cambian en esta fase.

## Instalación común y credenciales por agente

Requiere Python 3.10+; sin paquetes adicionales.

```bash
install -m 0755 services/infra-pulpo/agent-notifications/agent-notify ~/.local/bin/agent-notify
```

Desde #412, `agent-notify --agent <id>` resuelve automáticamente la credencial
individual en `~/.config/agent-notify/config.<id>.env` (o
`$AGENT_NOTIFY_CONFIG_DIR/config.<id>.env`), con formato:

```dotenv
AGENT_NOTIFY_URL=https://infra-pulpo.mailerblend.com/webhook/agent-notifications/v1
AGENT_NOTIFY_TOKEN=<clave-individual-del-agente>
AGENT_NOTIFY_AGENT=<id>
```

Orden de precedencia: `--url` > variable de entorno `AGENT_NOTIFY_URL` >
`config.<id>.env`. Para el token: `AGENT_NOTIFY_TOKEN` (entorno) >
`config.<id>.env`. Como compatibilidad, `config.env` solo se usa para
`mac-ai` o cuando declara `AGENT_NOTIFY_AGENT=<id>` coincidente; **nunca**
presta la clave de `mac-ai` a `codex` u otro agente. Si falta el archivo del
agente, el CLI falla cerrado con código 2 antes de llamar a la red. Las
variables de entorno exportadas explícitamente siguen teniendo prioridad
(necesario para QA/CI). No ejecutes `source config.env` en shells compartidos
donde trabajan varios agentes.

WSL/Linux usan el mismo path; macOS puede usar `~/bin` o `/usr/local/bin`. Codex, Cline/Kimi, OpenCode y Mac AI ejecutan el mismo binario. Scripts y otros workflows pueden consumir HTTPS con claves propias. Revocar individualmente una clave comprometida.

### Alta o recuperación de un agente en EVA (CT622)

Requiere autorización específica del propietario (regla 06/08). La operación se
ejecuta mediante el script versionado `scripts/rollout-eva-agent-key.sh`, que a
su vez usa `services/infra-eva-assistant-bot/agent-notifications/provision-agent-key.py`.
Nunca edites `.env` ni lances `docker compose` manualmente en producción:

- **Bloqueo y atomicidad:** `flock` exclusivo (`0600`) cubre todo el ciclo
  lectura-modificación-escritura; conserva claves ajenas, crea backup `0600`,
  escribe de forma atómica y nunca imprime claves en el resumen JSON.
- **Pre-flight y alcance:** exige `EVA_BACKEND_IMAGE=eva-backend:sha-<40hex>`,
  recrea únicamente `eva-api` y `eva-agent-notifications` con `--no-deps
  --pull never`, espera `healthy` y verifica que `eva-postgres` y `focalboard`
  conservan exactamente los mismos IDs de contenedor.
- **Rollback automático:** si el health check o la verificación de contenedores
  ajenos falla tras `--apply`, restaura el `.env.bak.<ts>` creado y recrea esos
  dos servicios. Responsable: el operador que invoca con `--authorized-by <ref>`.
- **Cliente staged:** con `--install-client-config`, escribe primero en un
  archivo temporal `0600` dentro de un directorio `0700`, valida exit status y
  `AGENT_NOTIFY_AGENT`, y solo entonces lo renombra a `config.<agente>.env`;
  un fallo de red nunca deja vacía ni corrompe una credencial existente.

Pasos desde la raíz del repo (con el acceso de operador autorizado hacia `pve`):

```bash
# 1. Dry-run (solo lectura, sin cambios)
terraform/proxmox/scripts/rollout-eva-agent-key.sh --check --agent codex

# 2. Aplicar en CT622 e instalar la credencial en WSL (con referencia PO)
terraform/proxmox/scripts/rollout-eva-agent-key.sh --execute --agent codex \
  --authorized-by issue-412-po-20261212 \
  --install-client-config ~/.config/agent-notify

# 3. Recuperación explícita y quirúrgica del agente a un backup concreto
#    (restaura solo la clave del agente bajo lock; conserva claves añadidas después)
terraform/proxmox/scripts/rollout-eva-agent-key.sh --rollback --agent codex \
  --backup /opt/infra-eva-assistant-bot/.env.bak.YYYYMMDD-HHMMSS \
  --authorized-by issue-412-po-20261212
```

Verificación final: comprueba que el `key_sha256_16` del resumen coincide con
la huella del token en `~/.config/agent-notify/config.codex.env` y envía una
prueba autorizada con prefijo `[TEST]` (usa `--occurrence-id` propio si ya
existe otro `CUSTOM_MESSAGE` para el mismo `task_id`):

```bash
agent-notify --agent codex --project <proyecto> --task-id <issue> \
  --event CUSTOM_MESSAGE --title "[TEST] Alta EVA" \
  --occurrence-id test-<issue>-<agente>-v1 --wait
```

Solo `DELIVERED` confirma el alta. `codex` ya figura en `agent-identities.json`;
para un agente nuevo con etiqueta propia, añade su entrada al registry y
despliega la imagen pinned correspondiente (sin entrada, EVA renderiza su ID
crudo autenticado sin inventar atribuciones).

## Uso

```bash
agent-notify --agent kimi --project linkedin-stealth-sourcing \
  --task-id issue-314 --event TASK_COMPLETED --title "E2E QA completed" \
  --status PASS --summary "Acceptance tests passed" --pr-url "https://github.com/..." --wait

agent-notify --agent codex --project sistenovo --task-id issue-99 \
  --event TASK_FAILED --title "QA failed" --status FAIL \
  --full-result-file ./test-output.txt --wait

agent-notify --agent codex --project sistenovo --task-id issue-100 \
  --event TASK_COMPLETED --title "Complete report" --report-file ./final-report.md --wait

agent-notify --agent codex --status-id 11111111-1111-4111-8111-111111111111
```

Otros campos: `--environment`, `--severity`, tiempos, `--duration`, `--issue-url`, `--evidence`, `--notification-id`, `--occurrence-id` e `--idempotency-key`. La clave automática es determinista del contenido; si cambia el contenido durante un retry, conservar explícitamente la clave original. `task_id + event + occurrence_id` forman la identidad estable de ocurrencia, independiente del agente: usar el mismo `occurrence_id` al reanudar/handoff y uno distinto para cada evento periódico.

## Identidad de agente y display names (issue #333)

Telegram muestra la identidad lógica autenticada del emisor, no el editor, CLI
o modelo de inferencia. Contrato: `kimi` → `Agent: KIMI_MOONSHOT_AI`,
`mac-ai` → `Agent: MCA`, `codex` → `Agent: Codex` (exactamente un colon). La
resolución ocurre en EVA, en tiempo de entrega:

- Registry central versionado: `services/infra-eva-assistant-bot/compose/api/agent_notifications/agent-identities.json`
  (ID estable == clave de `AGENT_NOTIFICATIONS_AGENT_KEYS`, `display_name`,
  metadatos opcionales `provider`/`model`/`runtime`/`status`/`aliases`).
- Override de despliegue opcional: `AGENT_NOTIFICATIONS_IDENTITY_REGISTRY=<ruta JSON>`.
  Alta de un agente nuevo = entrada del registry + clave individual; sin cambios
  de código de rendering. Cambiar provider/modelo no altera el display.
- El display nunca se acepta del caller: el contrato rechaza campos ajenos
  (p. ej. `display_name`) con 422, la clave individual autentica al agente y
  EVA exige header == payload (403 en mismatch; 401 sin clave válida).
- Legacy: `cline` se muestra como `cline (legacy, unattributed)`; es ambigua
  entre Kimi cloud y MCA y no se atribuye automáticamente. La migración a
  claves dedicadas `kimi`/`mac-ai` la ejecuta el propietario.
- Histórico: la DB conserva el ID crudo autenticado; el rendering se resuelve
  contra el registry versionado en Git, así que los registros antiguos siguen
  siendo auditables y reproducibles.

### Validación y política del registry

- El registry se valida en la carga del worker con fail-closed
  (`RegistryError` y el worker no arranca): IDs y display con formato seguro,
  campos permitidos, y **rechazo de display names duplicados entre agentes
  activos** (insensible a mayúsculas). Dos agentes activos nunca comparten
  etiqueta; entradas `legacy` quedan exentas (conservan identidad histórica
  explícita, no identifican emisores nuevos). IDs autenticados sin registrar
  renderizan su ID crudo y jamás adoptan el display de otro agente.
- Override de despliegue (`AGENT_NOTIFICATIONS_IDENTITY_REGISTRY`): validar
  antes de activar montando el JSON en un contenedor de la imagen candidata y
  ejecutando `python -c "from agent_notifications.identity import IdentityRegistry; IdentityRegistry.load()"`;
  un registry inválido detiene el worker (falla cerrada, no silenciosa).
  Producción usa el registry incluido en la imagen pinned por SHA; el override
  es solo para ensayos coordinados.

### Migración de clientes a identidades dedicadas (issue #333)

Emisores actuales bajo la clave compartida legacy `cline` deben migrar a
claves dedicadas; hasta entonces sus eventos se muestran como
`cline (legacy, unattributed)`. Procedimiento por cliente (autorización del
propietario previa; gates de producción):

1. Provisionar en EVA una clave individual para el agente
   (`AGENT_NOTIFICATIONS_AGENT_KEYS`, canal privado) ya sea `kimi` (Kimi cloud,
   incluido vía Cline) o `mac-ai` (MCA: Kimi Code CLI / VS Code Chat local).
2. Instalar en el cliente el `config.env` privado (0600) con
   `AGENT_NOTIFY_URL` y `AGENT_NOTIFY_TOKEN` de esa identidad; invocar siempre
   con `--agent <id-dedicado>`.
3. Prueba de corte: enviar un `CUSTOM_MESSAGE` de ensayo y verificar en
   Telegram el display contractual (`Agent: KIMI_MOONSHOT_AI` / `Agent: MCA`).
4. Conmutar el cliente y observar una ventana; registrar el corte en CT640.
5. Rollback por cliente: restaurar el `config.env` anterior; el display vuelve
   al estado previo sin reescribir historial. Cuando el último emisor migre,
   el propietario revoca la clave `cline` (fuera de este PR).

Codex ya emite con identidad dedicada (`codex`). Ningún paso requiere cambios
de código de rendering.

## Estados y evidencia

- `QUEUED`/`PROCESSING`/`RETRYING`: aceptado/en curso, **no entregado**.
- `DELIVERED`: todos los fragmentos/documentos confirmados, con IDs.
- `FAILED`: rechazo definitivo o reintentos agotados.
- `DELIVERY_UNKNOWN`: timeout/desconexión/interrupción tras iniciar Telegram. Reconciliar; no reenviar ciegamente.

`--wait` sale 0 solo con `DELIVERED`. Un 202 no prueba recepción humana. Registrar notification ID, estado e IDs de entrega, sin contenido sensible.

## Límites y retención

- 30 solicitudes/minuto/agente; 429 con `Retry-After`.
- Fragmentos <=4096 caracteres; informes `.md`/`.txt` hasta 2 MB con `sendDocument`.
- Timeout 20 s/60 s; pacing productivo 1,1 s.
- 429/5xx: hasta cinco fallos consecutivos con backoff y `retry_after`; otros 4xx: FAILED.
- Contenido terminal purgado a 30 días; metadatos/intentos eliminados a 90. Pendientes nunca se purgan.
- Redacción previa a persistencia de tokens, contraseñas, claves privadas y query secrets. No garantiza detectar cualquier dato sensible: revisar antes de enviar.

## Auditoría

Usar status API por agente. Para auditoría autorizada, SELECT en `agent_notifications.requests` y `agent_notifications.attempts`: agente, proyecto, tarea, timestamps, payload retenido/redactado, estado, intentos, IDs y errores. No registrar credenciales; permanecen en `.env` privado.

## QA CT637

`agent-notifications-qa` posee PostgreSQL, n8n, red, volúmenes, mock y resultados propios. Puertos loopback 18120 (n8n), 18121 (mock), 18122 (API).

```bash
export AGENT_QA_ENV=/opt/agent-notifications-qa/private/qa.env
bash lifecycle.sh build --commit FULL_CANDIDATE_SHA
# Registrar en qa.env el AGENT_QA_API_IMAGE emitido y secretos sintéticos.
bash lifecycle.sh up
bash lifecycle.sh test
bash lifecycle.sh status
```

El E2E activa solo el workflow QA y usa fixtures sintéticas. `stop` conserva datos; `down` exige acknowledgment y conserva volúmenes. Prohibidos `prune`, `down -v`, modificar otros Compose o reutilizar sus secretos. `reset` sí permite borrar exclusivamente los volúmenes sintéticos propios con `AGENT_QA_ALLOW_RESET=agent-notifications-qa-synthetic`.

Tras 11/11 hermético y con autorización del propietario para mensajes externos, la fase real exige un `real.env` privado 0600 y `AGENT_QA_ALLOW_REAL_TELEGRAM=owner-authorized-TEST`: `real-up`, `real-test`, `real-down`. Comprueba cola vacía, solo envía títulos `[TEST]` al propietario central, restaura mock/chat sintético y elimina el archivo real. Evidencia de esta ronda: 6/6 DELIVERED, IDs 4420–4429.

### Aceptación monitoring y agentes

`monitoring-up` deriva la configuración real de scrape/reglas y ejecuta promtool con un Prometheus temporal del mismo proyecto, no otro stack permanente. `monitoring-all` prueba target UP/inválido DOWN, 401, worker/API/PostgreSQL down, recuperación, backlog, FAILED, UNKNOWN y documento lento. `agent-acceptance-up` expone n8n QA solo en `192.168.1.74:18120` con autenticación extremo a extremo para agentes autorizados; `agent-acceptance-down` restaura loopback. El mock permanece loopback y toda evidencia es sintética.


## Recuperación

1. **Fallo antes de enviar:** restaurar por lifecycle; lease expira y vuelve a RETRYING.
2. **Interrupción tras iniciar Telegram:** DELIVERY_UNKNOWN. Revisar attempts/Telegram; reclasificar o reintentar solo con acción autorizada tras descartar entrega.
3. **429/5xx:** worker aplica backoff; no crear otra notification.
4. **Rollback:** desactivar workflow/perfil worker, preservar DB y revertir imagen API a previa verificada. No eliminar tablas.
5. **Restauración DB:** seguir procedimiento EVA y validar aislado; no restaurar sobre producción por esta funcionalidad.

## Operación `review-01`

- **Recovery/fencing:** cada claim usa `lease_token` UUID. `begin_attempt` y finalizaciones solo escriben si el lease sigue vigente. Cada cinco segundos se recuperan leases expirados. Un lease antiguo lanza `LeaseLost` y no sobrescribe al nuevo.
- **Heartbeat:** tarea async independiente del delivery loop, cada 5 s y stale a 15 s. Un documento de 20 s mantiene readiness saludable; worker detenido deja heartbeat obsoleto.
- **Errores ambiguos:** 5xx solo reintenta con sobre Telegram válido (`ok:false`, código y descripción). Vacío/HTML/inválido y 200 inválido quedan `DELIVERY_UNKNOWN`; nunca se promete exactly-once.
- **Rate limit:** advisory lock transaccional por agente cubre recheck, COUNT e INSERT bajo concurrencia real.
- **Body:** 2.200.000 bytes por stream EVA; n8n limita 3 MiB. Un cuerpo malformado puede recibir 400/422 o cierre de parser. El límite n8n puede devolver 500 genérico/reset, siempre sin persistencia.
- **Readiness:** `/health` valida DB, esquema y heartbeat; `/metrics` expone gauges ready, queue depth/age, FAILED, UNKNOWN y heartbeat age. Bearer `AGENT_NOTIFICATIONS_MONITORING_TOKEN` dedicado; gateway no es aceptado. Credencial inválida 401; PostgreSQL/readiness 503.
- **n8n:** status real en `options.responseCode` y `Retry-After`; transporte sin API devuelve 503. Runtime con `execution_entity=0` verifica no persistencia del request original.
- **Imágenes:** al activar se exige `EVA_BACKEND_IMAGE=eva-backend:sha-<SHA-40>` generado por `prepare-image.sh` en worktree limpio; `latest` es rechazado por el worker cuando `AGENT_NOTIFICATIONS_REQUIRE_PINNED_IMAGE=true`.
- **Informes:** `AUTO` usa documento para >12.000 caracteres; `TEXT` fuerza fragmentación; `DOCUMENT` fuerza documento. `--delivery-format` permite elección explícita.

### Monitorización existente

Al activar producción, añadir `services/infra-prom/config/scrapes/agent-notifications.yml` al scrape existente, instalar **solo** la credencial monitoring en `/etc/prometheus/secrets/eva-agent-notifications-monitoring` con mínimo privilegio y registrar `config/rules/agent-notifications.yml`. Validar `promtool check config/rules` antes de recargar. No se instala scrape sin secretos ni se crea otro stack. Alertas: scrape-down explícita, ready/backlog y gauges FAILED/UNKNOWN actuales (`>0`, no `increase()` sobre gauges).

### Intención persistente en planes

`infra-pulpo/agent-notifications/intent.py` mantiene un bloque JSON delimitado `AGENT_NOTIFICATIONS_INTENT_BEGIN/END` dentro del plan Markdown. `work_status` y `notification_status` son independientes: completar trabajo no cancela su notificación obligatoria. Antes del primer intento se persiste PENDING con notification_id y occurrence_key; después se guarda recibo. Reanudar/handoff consulta entregas y no crea otra ocurrencia. DELIVERY_UNKNOWN exige reconciliación explícita. `compact_plan`, `handoff_intent`, `record_delivery` y `complete_intent` detienen timers al terminar; no es otro sistema de tareas.

### Handoff compacto determinista (#364)

`infra-pulpo/agent-notifications/handoff-pack.py` genera un paquete JSON acotado (<16 KiB) con SHAs base/head, rama, commits, `diff --stat`, estado del árbol y eventos de notificación pendientes desde `intent.py`, sin llamadas a inferencia comercial:

```bash
python3 services/infra-pulpo/agent-notifications/handoff-pack.py \
  --repo . --base origin/main --plan docs/roadmap/planes/<PLAN>.md --out /tmp/handoff.json
```

El campo `metrics` registra `commercial_llm_calls: 0`, `pack_bytes` y `estimated_tokens_bytes_div_4` (proxy determinista de tamaño, no facturación). La CLI de Kimi (`stream-json`) no expone contadores de tokens comerciales (reporta `null`), por lo que no se declaran porcentajes de ahorro facturado; la verificación de entrega con `agent-notify --status-id` también es 100% determinista.

### Recuperación `review-01`

- Si un worker antiguo pierde lease, no reintentar ni sobrescribir manualmente: revisar quién posee el nuevo lease y los IDs de Telegram. La pérdida tras envío puede seguir siendo ambigua y exige reconciliación.
- Para `DELIVERY_UNKNOWN` de 5xx inválido/200 inválido/timeout, no reclasificar como fallo Telegram definitivo sin evidencia. Revisar attempts y recepción antes de reenviar.
- Readiness 503 por heartbeat: primero comprobar DB/esquema y actividad del worker; no activar scrape/workflow para ocultar la causa.
- Despliegue n8n existente requiere backup previo, paginación completa y `PUT`; activar solo con aprobación y versión verificada.



## Producción: gates pendientes

Requiere revisión independiente reforzada, aceptación exacta del SHA y autorización de despliegue. Aplicar migración aditiva con backup/rollback, instalar secretos privados, construir imagen trazada, importar workflow inactivo con `deploy-workflow.py`, verificar auth/TLS/health/outbox y activar por separado. Pruebas reales solo con prefijo `TEST` y destinatario central. No se ejecutó producción en la implementación inicial.
