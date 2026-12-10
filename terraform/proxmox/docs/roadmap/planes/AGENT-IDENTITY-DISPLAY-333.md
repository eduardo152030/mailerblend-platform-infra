# AGENT-IDENTITY-DISPLAY-333 — Identidades lógicas autenticadas en notificaciones EVA Telegram

- **Issue:** [#333](https://github.com/eduardo152030/mailerblend-platform-infra/issues/333) (P1, bug)
- **Estado:** IN PROGRESS (implementación autorizada por el PO en el encargo; integración sujeta a revisión independiente)
- **Rama:** `fix/eva-agent-identity-display`
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-333-agent-identity` (fuera del checkout principal)
- **Base:** `origin/main` @ `858fa04bce09922b2ef06909320609288dc8ce38`
- **Implementa:** Kimi (KIMI_MOONSHOT_AI). Auditoría retrospectiva independiente: Codex (cuota pendiente, sin ejecución). Cross-review: MCA (coordinación vía CT640).
- **PR #358:** preservado; ningún cambio en sus worktrees.

## Alcance

Mostrar en las notificaciones Telegram la identidad lógica autenticada del agente
(`Agent: KIMI_MOONSHOT_AI`, `Agent: MCA`, `Agent: Codex`) mediante un registro
central versionado y configurable de identidades, con IDs estables y display
names configurables. Cambiar provider/modelo o añadir un agente no exige cambiar
código de rendering.

## Fuera de alcance

- Credenciales del host PVE, servidor de inferencia Mac, AI-Memory (PR #358).
- Despliegue productivo (requiere autorización y revisión independiente previas).
- Alta/revocación de claves de agentes (solo se documenta la política de
  migración para que el propietario la ejecute).

## Contexto técnico (trazado del flujo)

1. `agent-notify` (CLI, `services/infra-pulpo/agent-notifications/agent-notify`)
   envía `--agent <id>` como header `X-Agent-Name` y campo `agent` del JSON, con
   `Authorization: Bearer <clave individual>`.
2. n8n (`AI Agent Notifications - EVA Telegram.json`) añade Header Auth de
   gateway y reenvía a EVA `POST /internal/agent-notifications/v1/notifications`.
3. EVA (`services/infra-eva-assistant-bot/compose/api/agent_notifications/`)
   autentica gateway + clave por agente (`security.authenticate`,
   `AGENT_NOTIFICATIONS_AGENT_KEYS`), exige header == payload
   (`routes.create_notification`), valida contrato (`contract.normalize`,
   campos desconocidos rechazados) y encola.
4. Worker (`worker.py`) renderiza (`render.render`) con `Agent: {payload['agent']}`
   y entrega por Telegram (fragmentos `sendMessage` / documento `sendDocument`).
5. Persistencia en `agent_notifications.requests` (payload JSONB con `agent` crudo).

La identidad autenticada ya existe: es el `agent` cuya clave individual validó.
El defecto es de presentación: se renderiza el ID crudo (`kimi`, `mac-ai`,
`codex`, legacy `cline`) en lugar del display name lógico.

## Diseño

### Registry de identidades (nuevo)

- `agent_notifications/identity.py` + `agent_notifications/agent-identities.json`
  (registry versionado por defecto, empaquetado con la API).
- Entradas: `id` estable (== clave de `AGENT_NOTIFICATIONS_AGENT_KEYS`),
  `display_name`, metadatos opcionales (`provider`, `model`, `runtime`,
  `status`, `aliases`).
- Override central opcional vía `AGENT_NOTIFICATIONS_IDENTITY_REGISTRY` (ruta a
  JSON gestionado por el despliegue). Añadir un cuarto agente = entrada de
  configuración + su clave; sin cambios de código de rendering.
- Resolución determinista: ID conocido → `display_name`; legacy `cline` →
  `cline (legacy, unattributed)` (sin atribución falsa); ID desconocido → ID crudo.

### Rendering

- `render.render(payload, include_full=True, registry=None)` resuelve el display
  name del registry; línea `Agent: <display>` (un solo colon).
- Worker carga el registry una vez en `run()` y lo pasa al render; caption del
  documento: `EVA full report · <display> · <notification_id>`.
- El contrato no acepta campos de display del caller (ya rechazados como campos
  desconocidos); refuerzo con tests de inyección.

### Seguridad / anti-spoofing

- El display name jamás procede del payload; solo del registry indexado por el
  `agent` autenticado (clave individual validada + header==payload).
- Sin clave válida → 401; header != payload → 403 (controles existentes).
- Metadatos provider/modelo informativos; no afectan a la identidad.

## Criterios de aceptación verificables

- [x] Tres identidades autenticadas (kimi, mac-ai, codex) renderizan exactamente
      `Agent: KIMI_MOONSHOT_AI`, `Agent: MCA`, `Agent: Codex` (payloads reales
      verificados contra mock Telegram).
- [x] Cambio de provider/modelo en el registry no altera el display name; un
      cuarto agente se añade solo por configuración.
- [x] Inyección de `display_name`/suplantación rechazada; legacy `cline`
      determinista sin atribución falsa.
- [x] Mensaje, fragmentos `[Part n/N]` y documento/caption coherentes; suite
      existente (42 tests) en verde.
- [x] QA aislado CT637 con mock Telegram en verde; fixtures sintéticas para Codex.
- [x] Migración/rollback y preservación de evidencia histórica documentados.
- [x] Rule 17, runbook y ejemplos de configuración actualizados.
- [ ] PR, diff diferencial (regla 10), registro CT640 y notificación PO vía EVA.

## Pruebas

- `python3 -m unittest discover -s tests/agent_notifications` (existentes +
  nuevas `test_identity.py`).
- CT637: rebuild de la imagen QA del SHA, `up`, e2e extendido (mock Telegram).
- Sin despliegue productivo; sin correo real.

## Migración y rollback

- Migración: despliegue de la nueva imagen con registry por defecto; los IDs
  autenticados existentes (`kimi`, `mac-ai`, `codex`) resuelven a los display
  contractuales. Los registros históricos conservan `agent` crudo en DB
  (auditable); el rendering se resuelve en tiempo de entrega con el registry
  versionado en Git.
- Alias legacy: `cline` se muestra como legacy no atribuido. La emisión real
  bajo identidades dedicadas (kimi/mac-ai) exige alta de claves por el
  propietario (fuera de este PR).
- Rollback: imagen anterior pinned por SHA, sin cambios de esquema DB (solo
  código); reversión completa sin migraciones de datos.

## Registro de ejecución

- 2026-12-10: baseline `858fa04b`; worktree creado; flujo trazado; diseño
  registrado. Pendiente: implementación, tests, QA CT637, MCA cross-review,
  PR, notificación PO.
- 2026-12-10 (cierre implementación): registry + rendering + tests (56/56
  locales) en `ccee816c`; docs en `40171013`; QA CT637 en `e3217e58`,
  `e616d26b`, `346910dc` (endurecimiento de reejecución: ventana de rate
  limit, fixture CLI único, `--occurrence-id` por run, diagnóstico stdout).
- QA CT637 final (SHA `346910dcf669137bffb88edf03b11048949a52e9`, mock
  Telegram, fixtures sintéticas): **19/19 PASS**. Caso «authenticated
  identity display names (#333)»: `kimi→KIMI_MOONSHOT_AI`, `mac-ai→MCA`,
  `codex→Codex`, `cline→cline (legacy, unattributed)`, caption de documento
  coherente, spoof 422, impersonación 401, mismatch 403. Codex verificado con
  fixture autenticada sintética (sin ejecución de Codex). Proyectos LSS de
  CT637 no interferidos.
- Revisión independiente ChatGPT (comentario del propietario sobre
  `1dce638a`): enfoque sólido; 5 condiciones previas a aceptación. Remediación
  en `76c0be7e40089bcc382dd2c58d1cf8f4902d697e`: QA re-ejecutado sobre el HEAD
  exacto final (19/19 PASS, imagen `qa-76c0be7e4008`); CI GitHub PASS;
  rechazo de display names duplicados entre agentes activos (+2 tests);
  tests de determinismo/continuación de fragmentación (+3 tests); plan de
  migración por cliente (Kimi cloud/Cline y MCA a claves dedicadas);
  validación de override fail-closed documentada; procedimiento de drenaje de
  entregas en vuelo en el runbook de producción. PR registrado para auditoría
  retrospectiva Codex (comentario en PR e issue).
- Lección operativa: la suite e2e asumía ejecución en frío; en reejecuciones
  en caliente colisionan la ventana de rate limit por agente y la dedup por
  ocurrencia. Ejecutar una sola instancia y nunca dejar procesos huérfanos.
- Pendiente: MCA cross-review (solicitada con materiales completos: página
  CT640 `workstreams/issue-333/mca-review-request.md` + handoff
  `01a25ee1-ef3f-7cd2-a0c6-af4151989b37`; MCA es asíncrono en el Mac),
  auditoría retrospectiva Codex (cuota pendiente), revisión independiente
  reforzada y autorización del propietario antes de cualquier despliegue
  productivo. Sin merge ni despliegue.
