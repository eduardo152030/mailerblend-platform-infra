# Codex CLI 0.177.4 y modelo de referencia `gpt-6.3-astra`

**Estado:** DONE (pendiente revisión e integración del PR)
**Fecha:** 2026-12-13 (Europe/Madrid)
**Rama:** `ops/codex-cli-01774-astra63`
**PR:** [#418](https://github.com/eduardo152030/mailerblend-platform-infra/pull/418)
**Worktree:** `/home/jainer/work/mailerblend-platform-infra-codex-cli-01774`
**Base SHA (ronda `implementation`):** `5b24276f0955396468dd69c64fbfe8391e48d310` (`origin/main`, incluye PR #417)
**Decisión:** D-090 en `docs/roadmap/DECISIONS.md`
**Notificaciones Telegram:** no solicitadas.

## 1. Alcance

- **Petición del PO (2026-12-13):** «asegúrate que siempre usemos el code `gpt-6.3-astra` vía CLI `0.177.4`» en un worktree nuevo.
- **Runtime local (WSL):** actualizar `@openai/codex` global de `0.166.0` a `0.177.4` en el entorno nvm (`node/v22.23.1`) y confirmar `model = "gpt-6.3-astra"` en `~/.codex/config.toml` sin alterar otros ajustes del propietario.
- **Convención versionada:** dejar documentado el requisito (`codex-cli >= 0.177.4`, modelo `gpt-6.3-astra` sin sobrescritura `-m` salvo aprobación del PO) y un verificador ejecutable (`scripts/check-codex-runtime.py`) con pruebas unitarias.

### Exclusiones

- No se modifican credenciales de Codex (`~/.codex/auth.json`), ni otros agentes, ni producción.
- No se cambia la configuración MCP de `infra-agent-memory` ni las claves de `~/.config/infra-agent-memory/`.

## 2. Criterios de aceptación verificables

- [x] `codex --version` en PATH devuelve `codex-cli 0.177.4` (antes `0.166.0`).
- [x] `~/.codex/config.toml` mantiene `model = "gpt-6.3-astra"`.
- [x] `codex exec --ephemeral --sandbox read-only` sin `-m` responde correctamente usando `gpt-6.3-astra` (prueba `CODEX_ASTRA_OK`).
- [x] `python3 scripts/check-codex-runtime.py` valida versión y modelo (exit 0) y falla (exit 1) ante versiones antiguas o modelos distintos.
- [x] Pruebas unitarias `tests/agent_memory/test_check_codex_runtime.py` PASS y `git diff --check` limpio.

## 3. Pruebas requeridas

```bash
python3 scripts/check-codex-runtime.py
python3 -m unittest tests/agent_memory/test_check_codex_runtime.py
```

## 4. Registro de ejecución

- `npm install -g @openai/codex@0.177.4` → `changed 2 packages in 4s`; `codex --version` → `codex-cli 0.177.4`.
- `~/.codex/config.toml` ya contenía `model = "gpt-6.3-astra"`; se verificó sin editarlo.
- Prueba en vivo sin `-m`: `codex exec --ephemeral --sandbox read-only` → `CODEX_ASTRA_OK`.
- Incidencia resuelta respecto a PR #417: en `0.166.0`, ChatGPT rechazaba `gpt-6.3-astra`; con `0.177.4` funciona tanto vía `npx` como con la instalación global.
