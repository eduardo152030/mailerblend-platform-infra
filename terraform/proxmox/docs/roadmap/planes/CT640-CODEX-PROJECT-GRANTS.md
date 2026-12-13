# CT640 — Acceso de Codex a `linkedin-sourcing` y aprovisionamiento declarativo de grants

**Estado:** DONE (pendiente revisión independiente e integración del PR)
**Fecha:** 2026-12-13 (Europe/Madrid)
**Rama:** `ops/ct640-codex-project-grants`
**PR:** [#417](https://github.com/eduardo152030/mailerblend-platform-infra/pull/417)
**Worktree:** `/home/jainer/work/mailerblend-platform-infra-ct640-codex-grants`
**Base SHA (inicio de ronda `implementation`):** `26c6332bb9fe7fbb1232c6735809518dbb9d66e0` (`origin/main`)
**Referencias:** [#329](https://github.com/eduardo152030/mailerblend-platform-infra/issues/329), [#332](https://github.com/eduardo152030/mailerblend-platform-infra/issues/332), [#173](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173)
**Notificaciones Telegram:** no solicitadas (opt-in desactivado por defecto).

## 1. Alcance

1. **Incidencia observada:** CT640 (`ai-memory` v3.7.4) rechaza las consultas de Codex a `mailerblend/linkedin-sourcing` (`not authorized for linkedin-sourcing`). El proyecto es `restricted` y solo tiene grants `write` para `agent-kimi` y `agent-mca`; `setup-auth.sh` únicamente gestionaba `mailerblend/platform-infra`.
2. **Corrección autorizada por el PO:** conceder a `agent-codex` nivel `write` (incluye lectura) sobre `mailerblend/linkedin-sourcing`, verificar en vivo lectura y escritura con la clave dedicada `agent-codex.key` y confirmar que los demás proyectos/aislamiento no se degradan.
3. **Generalización reutilizable (cualquier IA):** incorporar un manifiesto declarativo (`services/infra-agent-memory/project-grants.json`), un CLI/script idempotente (`bin/memory-grants` + `apply-project-grants.sh`) y pruebas unitarias para conceder/verificar accesos de Codex o de cualquier agente futuro (por ejemplo OpenCode/Gemini) sin editar lógica imperativa ni usar credenciales de root en clientes.
4. **Documentación:** actualizar `project-onboarding.md`, `project-catalog.md`, `onboarding-matrix.md`, `docs/runbooks/AGENT-MEMORY-CLIENT.md` y `CURRENT-STATUS.md` con el procedimiento paso a paso y los resultados.

### Exclusiones

- No se modifican credenciales del host PVE (`root@pam`, tokens, ACLs) ni se toca ningún otro CT.
- No se revocan ni degradan grants existentes de otros agentes o proyectos sintéticos (`tradeintuit/journal`, `synth-*`, `agent-memory-test`).
- No se distribuyen nuevas claves ni se cambian las claves existentes de Codex/Kimi/MCA.
- Sin despliegues de aplicaciones ni cambios en CT620/CT637.

## 2. Criterios de aceptación verificables

- [x] El manifiesto declarativo valida identificadores (`workspace`, `project`, `agent`) y niveles (`read`/`write`) rechazando entradas inseguras.
- [x] `bin/memory-grants --check` detecta el drift inicial de `agent-codex` en `mailerblend/linkedin-sourcing` (exit 1) y tras `--apply` informa convergencia (exit 0).
- [x] Una segunda ejecución de `--apply` no genera ningún cambio (idempotencia).
- [x] `bin/memory --agent codex --workspace mailerblend --project linkedin-sourcing status` y `search` funcionan (exit 0).
- [x] Codex escribe una página de certificación en `linkedin-sourcing` y la lee con `last_modified_by.username == "agent-codex"`.
- [x] Pruebas unitarias `tests/test_project_grants.py` PASS (12/12) y regresión `test_memory_wrapper.py` PASS (21/21; 33/33 en conjunto).
- [x] Documentación del procedimiento reutilizable actualizada y enlazada; ficha canónica Outline CT640 (`93ebe37f-bc12-4e63-ae13-817918ef77de`) actualizada a rev. 24; diff `git diff --check` limpio y sin secretos.

## 3. Pruebas requeridas

```bash
python3 -m unittest services/infra-agent-memory/tests/test_project_grants.py
services/infra-agent-memory/bin/memory-grants --check
services/infra-agent-memory/bin/memory-grants --apply
services/infra-agent-memory/bin/memory-grants --apply   # idempotencia
services/infra-agent-memory/bin/memory --agent codex --workspace mailerblend --project linkedin-sourcing status
```

## 4. Decisiones técnicas

- **Convergencia aditiva segura:** el script crea usuarios/proyectos restringidos que falten y eleva/ajusta grants declarados en el manifiesto, pero **nunca** revoca grants no listados salvo petición explícita; así evita romper proyectos sintéticos o concedidos manualmente.
- **Ejecución remota por SSH estricto:** `UserKnownHostsFile=$HOME/.ssh/known_hosts`, `StrictHostKeyChecking=yes`, `BatchMode=yes` (sin desactivar verificación de host).
- **Sin secretos en logs:** el token root de CT640 solo se lee en el servidor para invocar el CLI nativo dentro del contenedor; nunca se imprime ni se copia a WSL.

## 5. Registro de ejecución (2026-12-13, Europe/Madrid)

- **Diagnóstico previo (solo lectura):** `ai-memory project grants --workspace mailerblend --project linkedin-sourcing --json` devolvía únicamente `agent-kimi: write` y `agent-mca: write`; `memory --agent codex --workspace mailerblend --project linkedin-sourcing status` fallaba con `not authorized for linkedin-sourcing`, mientras que `platform-infra` devolvía exit 0.
- **Coordinación (Regla 21):** `workstream-coord scope-check` → `ALLOW: No scope conflicts detected.` (modo advisory).
- **Drift detectado por la herramienta:** `apply-project-grants.sh --check` → `+ user grant --user agent-codex --workspace mailerblend --project linkedin-sourcing --level write`, exit 1.
- **Aplicación autorizada por el PO:** `apply-project-grants.sh --apply --project mailerblend/linkedin-sourcing --agent codex` → `OK: converged`. Segunda ejecución sin acciones pendientes (`OK: converged`, idempotente). `--check` global posterior → `OK: converged (17 grant(s) verified, 0 pending actions)`.
- **Propagación MCP:** el primer `status` inmediato tras el grant devolvió `not authorized` durante unos segundos por la caché de permisos del servidor; a continuación devolvió exit 0 (3 páginas en `linkedin-sourcing`). Documentado en runbook y onboarding.
- **Certificación de escritura/lectura como Codex:** `scratch/codex-linkedin-sourcing-cert-20261213.md` (`page_id` `01a26fc0-e855-7743-b925-e83da9afe90a`), leída con `author: agent-codex (codex agent)` y recuperada por `search`.
- **Aislamiento negativo:** `memory --agent codex --workspace agent-memory-test --project isolated status` → `not authorized` (exit 1); `agent-kimi` sigue operativo en `linkedin-sourcing`.
- **Pruebas:** `python3 -m unittest services/infra-agent-memory/tests/test_memory_wrapper.py services/infra-agent-memory/tests/test_project_grants.py` → `Ran 33 tests ... OK`. Nota: `test_scope_mcp_entry.py` requiere `PYTHONPATH=services/infra-agent-memory/tests` (fallo de importación preexistente en `origin/main`, no introducido por este cambio).
- **Seguridad:** sin acceso ni cambios en credenciales del host PVE (Regla 18), sin reinicios de Docker/CT, sin revocación de grants ajenos y sin exposición de tokens en logs o diff.
- **Documentación:** `project-onboarding.md`, `project-catalog.md`, `onboarding-matrix.md`, `AGENT-MEMORY-CLIENT.md`, `CURRENT-STATUS.md` y ficha Outline CT640 rev. 24.
