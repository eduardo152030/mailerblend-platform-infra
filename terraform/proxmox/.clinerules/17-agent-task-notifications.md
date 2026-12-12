# 17 — Notificaciones de tareas de agentes mediante EVA/Telegram

## Regla principal

Las notificaciones Telegram son **opt-in** y usan el workflow central `AI Agent Notifications - EVA Telegram` y la interfaz `agent-notify`. Ningún agente necesita ni puede solicitar el token del bot o el `chat_id`. Esta regla no autoriza despliegues ni comunicaciones externas fuera del alcance aprobado.

## Política permanente: MCA como agente ejecutor por defecto

Cuando el propietario pida notificaciones, informes de cierre, resúmenes operativos o resultados programados por Telegram, **MCA es el agente ejecutor por defecto**: prepara el contenido con inferencia local Qwen4, lo envía por EVA con `--agent mac-ai` y verifica el recibo `DELIVERED`.

**Separación de roles:** se distingue siempre al agente que ejecutó la tarea de ingeniería del agente que entrega la notificación. Los agentes comerciales (Kimi/Codex) aportan evidencia estructurada cuando aplica y **no deben enviar notificaciones rutinarias si MCA puede hacerlo**. Toda excepción debe justificarse y registrarse en el plan o issue.

**Procedimiento de aprovisionamiento de la clave `mac-ai`:**
1. La clave individual ya existe en CT622 desde #333 (`AGENT_NOTIFICATIONS_AGENT_KEYS`).
2. Instalación en cliente WSL: copiar a `~/.config/agent-notify/config.env` (permisos `0600`) con backup de la clave legacy `cline` como `config.cline-legacy.bak` (también `0600`).
3. Uso del CLI: `agent-notify --agent mac-ai ...` siempre con identidad dedicada.
4. Verificación: usar `--wait` o consultar con `--status-id UUID`. Solo `DELIVERED` confirma entrega.
5. Idempotencia: usar `--idempotency-key` y `--occurrence-id` estables para reintentos sin duplicados.
6. Solución HTTP 401: verificar que `config.env` tiene la clave `mac-ai` instalada (no la legacy `cline`). El archivo debe ser `0600` y contener `AGENT_NOTIFY_URL` y `AGENT_NOTIFY_TOKEN` válidos.

**Alertas automáticas de monitorización:** siguen siendo independientes de esta política; no se modifican por la activación de MCA como notificador.

## Aprovisionamiento multi-agente y resolución de credenciales (#412)

Cada agente usa exclusivamente su clave individual en
`~/.config/agent-notify/config.<agente>.env` (permisos `0600`, con
`AGENT_NOTIFY_URL`, `AGENT_NOTIFY_TOKEN` y `AGENT_NOTIFY_AGENT=<agente>`).
`agent-notify --agent <agente>` carga ese archivo automáticamente si las
variables de entorno no están definidas; nunca usa la clave de `mac-ai`
(`config.env`) para autenticar a `codex` ni a otro agente. No hagas `source`
de un `config.env` compartido en shells multi-agente.

Para dar de alta o recuperar la clave de cualquier agente (`codex`, `kimi`,
`opencode`, `wsl`, `automation`, etc.), con autorización específica del
propietario, usa el script idempotente
`services/infra-eva-assistant-bot/agent-notifications/provision-agent-key.py`
(dry-run por defecto; `--apply` crea backup `0600` y actualiza
`AGENT_NOTIFICATIONS_AGENT_KEYS` sin sobrescribir claves ajenas) y sigue el
procedimiento completo del [runbook](../docs/runbooks/AGENT-NOTIFICATIONS.md#alta-o-recuperación-de-un-agente-en-eva-ct622).

## Contrato obligatorio para agentes

1. Las notificaciones están desactivadas por defecto en tareas ordinarias. No enviar inicio, progreso, cierre, PR o pruebas sin petición explícita del propietario.
2. Ante una petición explícita, registrar en el plan o issue: eventos solicitados, nivel de detalle (`summary` o `full_result`), periodicidad y criterio de parada. Ejemplo:

   ```yaml
   telegram_notifications:
     requested: true
     events: [TASK_COMPLETED, TASK_FAILED, TASK_BLOCKED]
     detail: summary
     periodic: false
     acceptance_required: true
   ```

3. La intención debe sobrevivir a compactación, cambio de contexto, interrupción o reanudación. Al retomar, leer el plan/issue antes de declarar el trabajo completo.
4. «Avísame al terminar» forma parte de los criterios de aceptación. Si la entrega falla, registrar el bloqueo; no marcar ese criterio como DONE.
5. Informar el resultado real: PASS/FAIL/BLOCKED, pruebas, desviaciones y riesgos. No ocultar fallos para producir una notificación favorable.
6. No declarar éxito por recibir HTTP 202/`QUEUED`. Confirmar `DELIVERED` mediante `agent-notify --status-id ...` o `--wait`; conservar `message_id` como evidencia cuando exista.
7. «Resultado completo» exige `--full-result`, `--full-result-file` o `--report-file`; no sustituirlo por un resumen. Las redacciones de seguridad deben declararse.
8. Excluir contraseñas, tokens, cookies, claves privadas, URLs firmadas, datos personales y secretos. La redacción del servicio es defensa adicional, no permiso para enviarlos.
9. Una notificación no sustituye commits, PR, revisión, issues, documentación, evidencias, despliegues o aceptación.
10. No repetir eventos no solicitados ni usar idempotency keys nuevas para eludir deduplicación.
11. Actualizaciones horarias/periódicas solo si se solicitaron. Usar una ejecución real con timeout y registros, detenerla al finalizar/fallar/bloquear definitivamente la tarea; nunca dejar timers huérfanos.
12. No simular trabajo en segundo plano. Cada evento debe corresponder a una ejecución verificable, con task ID y evidencia. Las herramientas no interactivas no prometen callbacks futuros.

## Uso común

```bash
agent-notify --agent kimi --project linkedin-stealth-sourcing \
  --task-id issue-314 --event TASK_COMPLETED --title "QA completed" \
  --status PASS --summary "Acceptance tests passed" --pr-url "https://github.com/..." --wait

agent-notify --agent codex --project sistenovo --task-id issue-314 \
  --event TASK_COMPLETED --title "Full report" --report-file ./final-report.md --wait

agent-notify --agent codex --status-id NOTIFICATION_UUID
```

Configurar `AGENT_NOTIFY_URL` y `AGENT_NOTIFY_TOKEN` mediante el almacén privado aprobado. Los nombres de agente admitidos son los aprovisionados centralmente (por ejemplo `kimi`/`cline`, `codex`, `opencode`, `mac-ai`, `wsl`, `automation` y `n8n`). Consultar el [runbook](../docs/runbooks/AGENT-NOTIFICATIONS.md) para instalación, estados, recuperación y límites.

## Identidad lógica mostrada en Telegram

El texto renderizado muestra la **identidad lógica autenticada** del emisor, no
su editor, CLI, harness o modelo de inferencia (issue #333). Contrato de
display: `kimi` → `Agent: KIMI_MOONSHOT_AI` (incluido cuando Cline invoca a Kimi
cloud), `mac-ai` → `Agent: MCA` (incluido Kimi Code CLI / VS Code Chat con el
modelo local, sea cual sea el provider/modelo actual), `codex` → `Agent: Codex`.
El display se resuelve en EVA desde un **registry central versionado**
(`agent-identities.json`, override por despliegue vía
`AGENT_NOTIFICATIONS_IDENTITY_REGISTRY`) indexado por el ID de agente cuya clave
individual validó; el caller nunca puede aportar ni inyectar un display name y
el contrato rechaza esos campos. La identidad legacy `cline` se muestra como
`cline (legacy, unattributed)`: ambigua entre Kimi cloud y MCA, nunca atribuida
automáticamente. Añadir un agente o cambiar provider/modelo es solo
configuración del registry + clave; no requiere cambios en el código de
rendering ni reescribe registros históricos (la DB conserva el ID crudo).

Para persistencia operativa de la intención se utiliza el bloque JSON gestionado en el plan Markdown (`AGENT_NOTIFICATIONS_INTENT_BEGIN/END`) y las funciones de `services/infra-pulpo/agent-notifications/intent.py`: `write_intent`, `load_intent`, `compact_plan`, `handoff_intent`, `record_delivery`, `mark_periodic_sent` y `complete_intent`. No se crea otro gestor de tareas; los tests de regresión demuestran recuperación tras reinicio/compactación/handoff y parada periódica.

## Periodicidad y retención de intención

Una petición periódica se registra con `interval`, `started_at`, `expires_at`/condición de parada y PID o ejecución observable cuando corresponda. La parada final es obligatoria y se verifica. La retención de notificaciones y la recuperación operativa pertenecen al runbook; no se usa el historial de chat como almacenamiento de tareas.

## Seguridad y aceptación

El destinatario está fijado centralmente. El contrato rechaza `chat_id`, `recipient` o `destination`. No activar workflows, aprovisionar claves ni realizar pruebas reales sin el alcance correspondiente. Las pruebas externas deben identificarse como `TEST` y dirigirse únicamente al propietario autorizado.
