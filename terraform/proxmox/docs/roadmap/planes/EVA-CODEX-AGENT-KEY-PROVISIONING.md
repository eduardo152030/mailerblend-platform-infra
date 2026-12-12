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

- [x] Suite `tests/agent_notifications` verde (76 tests: 61 previos + 15 de onboarding/concurrencia/regresiones).
- [x] Dry-run en CT622 sin cambios; `--apply` registra `codex` conservando intactas las claves de `cline`, `kimi` y `mac-ai`.
- [x] `~/.config/agent-notify/config.codex.env` instalado en WSL con modo `0600` y huella coincidente (`933fa0364f5be66a`); `config.env` de MCA intacto (vinculado explícitamente con `AGENT_NOTIFY_AGENT=mac-ai`).
- [x] `agent-notify --agent codex` (sin `source` manual) obtiene `DELIVERED` en una prueba `[TEST]` autorizada con `Agent: Codex`.
- [x] Confirmación de acceso por parte de Codex con su propia credencial (`DELIVERED`).
- [ ] Revisión independiente Codex `APPROVED` sobre el SHA final de `review-01` (la ronda inicial `dab3dfa0` obtuvo `CHANGES_REQUESTED` con acceso en vivo confirmado).

## Reversión

- **Disparador:** fallo del health check de `eva-api` (no `healthy` en 30 s), deriva en los IDs de `eva-postgres`/`focalboard`, o rechazo de autenticación en la prueba `[TEST]`.
- **Responsable:** el operador autorizado que ejecuta `--execute` con `--authorized-by <ref>` (en esta ronda, KIMI_MOONSHOT_AI bajo autorización PO 2026-12-12).
- **Medio:**
  1. Automático en `scripts/rollout-eva-agent-key.sh` ante fallo de health/contenedores: restaura quirúrgicamente la clave del agente desde `/opt/infra-eva-assistant-bot/.env.bak.20261212-164121` bajo `flock` y recrea únicamente `eva-api` y `eva-agent-notifications` con `--no-deps --pull never`.
  2. Manual explícito: `scripts/rollout-eva-agent-key.sh --rollback --agent codex --backup /opt/infra-eva-assistant-bot/.env.bak.20261212-164121 --authorized-by <ref>`.
  3. En WSL, restaurar `~/.local/bin/agent-notify.bak.20261212-164147` y `~/.config/agent-notify/config.env.bak.20261212-164147`; eliminar `config.codex.env`. El historial de notificaciones no se reescribe.

## Resultado de ejecución (2026-12-12, Europe/Madrid)

- **CT622:** dry-run `would_create` → `--apply` `created` (`key_sha256_16=933fa0364f5be66a`), backup `/opt/infra-eva-assistant-bot/.env.bak.20261212-164121` y `.agent-notifications.secrets.bak.20261212-164121`. Recreados solo `eva-api` (healthy) y `eva-agent-notifications` sobre `eva-backend:sha-292c117ac4c506be380a519715155e46077ce241`; claves activas `['cline', 'codex', 'kimi', 'mac-ai']`.
- **WSL:** `~/.config/agent-notify/config.codex.env` (`0600`) y `~/.local/bin/agent-notify` actualizado (backup previo `0600`/`0755`).
- **Recibos reales `[TEST]`:**
  - Kimi (verificación inicial): `d5dd6710-83b7-46c5-b5ec-571e71ad33a8` → `DELIVERED`, Telegram `4530`.
  - Codex (confirmación independiente): `4bfbc3ef-8ad4-4100-be60-00b3e81a96ad` → `DELIVERED`, Telegram `4531` (tras 409 de ocurrencia por reutilizar `task_id` sin `--occurrence-id`).
- **Revisión Codex `dab3dfa0` (mecanismo B):** acceso confirmado; veredicto `CHANGES_REQUESTED` con 2 HIGH (carrera read-modify-write; procedimiento SSH imperativo en runbook) y 4 MEDIUM + 1 LOW.
- **Ronda `review-01`:** se añade bloqueo `flock` exclusivo `0600`, script versionado `scripts/rollout-eva-agent-key.sh` (pre-flight, recreate acotado, health check, rollback automático y transferencia staged con huella), resincronización de secrets-file en reintentos, rechazo de colisiones `.`/`_` en nombres de variable, chequeo previo de `--write-client-config`, bypass de archivo cuando QA/CI aporta URL+token por entorno y orden de guardado de env en tests. `--check` verificado en vivo (`status: existing`).
- **Ronda `review-02` (tras 2ª revisión Codex en `79ce3880`):** propagación estricta de fallos en `verify_untouched` (`set -e` remoto + `diff` sin enmascarar), rollback quirúrgico `--restore-backup` bajo el mismo `flock` (no pisa claves añadidas posteriormente y reconcilia `.secrets`), `mktemp` con limpieza `trap` inmediata, validación de huella/URL/agente antes de `os.replace` sin `assert`, token emitido desde la misma transacción bloqueada, y `--check` sin creación de archivos de lock en dry-run.
- **Ronda `review-03` (tras 3ª revisión Codex en `d6a75377`):** el resumen JSON viaja por el canal SSH (`stdout` en server-only/rollback, `stderr` con `--emit-client-config`) eliminando la ruta local `--summary-file`; `recreate_and_wait` propaga con `|| return 1` un fallo de `compose up`; `--restore-backup` admite backups iniciales sin `AGENT_NOTIFICATIONS_AGENT_KEYS`; `--check` valida el parseo del secrets-file en dry-run. Se añaden tests con `ssh` simulado para ambos modos y fallo de Compose (80 tests OK).
