# EVA — Aprovisionamiento multi-agente de claves y restauración de Codex (#412)

- **Issue:** [#412](https://github.com/eduardo152030/mailerblend-platform-infra/issues/412) (P1, bug)
- **Relacionados:** #333 (registry de identidades), #376 (MCA por defecto), #314 (workflow EVA Telegram)
- **Rama:** `fix/issue-412-eva-agent-key-provisioning`
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-issue-412`
- **Base / SHA inicial (`review_base`):** `57eeef646ff1cf465d0ee6ad8bf0e03d223f478d`
- **Ejecutor:** KIMI_MOONSHOT_AI (`kimi`)
- **Revisor independiente:** Codex (sesión separada, mecanismo B de la regla 06)
- **Autorización PO (2026-12-12, chat):** preparar PR + ejecutar aprovisionamiento en CT622 + prueba `TEST` con `--agent codex`; pedir a Codex revisión y confirmación de acceso para cerrar #412.

## Diagnóstico (solo lectura, sin exponer secretos)

1. En CT622 (`eva-api` y `eva-agent-notifications`, imagen `eva-backend:sha-292c117ac4c506be380a519715155e46077ce241`), `AGENT_NOTIFICATIONS_AGENT_KEYS` contiene únicamente `['cline', 'kimi', 'mac-ai']`. El registry `agent-identities.json` ya incluye `codex` → `Codex`, pero falta la clave Bearer individual: por eso EVA devuelve HTTP 401 `agent is not authorized`.
2. En WSL, `~/.config/agent-notify/config.env` contiene la clave de `mac-ai` (instalada en #376) y no existe `config.codex.env`. El CLI `agent-notify` solo leía variables de entorno, de modo que hacer `source` de `config.env` y pasar `--agent codex` enviaba la clave de MCA y fallaba con 401.

## Alcance

- `services/infra-pulpo/agent-notifications/agent-notify`: carga automática de `~/.config/agent-notify/config.<agente>.env` (validando `AGENT_NOTIFY_AGENT` e IDs seguros), con fallback compatible a `config.env` solo para `mac-ai` o vinculación explícita.
- `services/infra-eva-assistant-bot/agent-notifications/provision-agent-key.py`: aprovisionamiento idempotente de claves individuales en CT622 (dry-run por defecto, `--apply`, `--rotate`, `--secrets-file`, `--emit-client-config` y `--write-client-config`), backup y escritura atómica `0600`, sin secretos en logs.
- Tests herméticos en `tests/agent_notifications/test_agent_onboarding.py`.
- Actualización de `.clinerules/17-agent-task-notifications.md` y `docs/runbooks/AGENT-NOTIFICATIONS.md`.

## Exclusiones

- No se revocan claves existentes (`cline`, `kimi`, `mac-ai`) ni se modifican alertas de monitorización.
- No se cambia la imagen Docker ni el registry (no requerido para `codex`).
- No se toca PostgreSQL, Focalboard, DNS, firewall ni credenciales del host PVE (regla 18).

## Criterios de aceptación verificables

- [ ] Suite `tests/agent_notifications` verde (61 previos + nuevos de onboarding).
- [ ] Dry-run en CT622 sin cambios; `--apply` registra `codex` conservando intactas las claves de `cline`, `kimi` y `mac-ai`.
- [ ] `~/.config/agent-notify/config.codex.env` instalado en WSL con modo `0600` y huella coincidente; `config.env` de MCA intacto.
- [ ] `agent-notify --agent codex` (sin `source` manual) obtiene `DELIVERED` en una prueba `[TEST]` autorizada con `Agent: Codex`.
- [ ] Revisión técnica independiente de Codex sobre el diff exacto y confirmación de acceso; cierre de #412 tras confirmación.

## Reversión

1. En CT622, restaurar `/opt/infra-eva-assistant-bot/.env.bak.<timestamp>` generado por el script y recrear únicamente `eva-api` y `eva-agent-notifications` con `--no-deps --pull never`.
2. En WSL, eliminar `~/.config/agent-notify/config.codex.env` y revertir `~/.local/bin/agent-notify` al binario previo si fuera necesario; el historial de notificaciones no se reescribe.

## Resultado de ejecución

_Pendiente de actualizar tras la ejecución en CT622 y la revisión de Codex._
