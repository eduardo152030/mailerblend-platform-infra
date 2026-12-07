# Aceptación Mac–WSL Remote AI · #312

Fecha: 2026-12-07 (Europe/Madrid). Base: `a3ce2b7945ef1e5a0c6893cc650d9f8a7e20d796`. Cliente: `mac-ai 1.0.0` + OpenCode `1.19.6`. Estación real: WSL2 `jainer@Jainer`.

La decisión del propietario sustituyó SSH/túneles por API HTTP LAN directa. T04–T06 verifican conexión/reconexión directa y ausencia de túneles. Todos los writes/comandos de agente usaron workspaces sintéticos desechables en `/tmp/mac-ai-agent-tests/`.

| ID | Estado | Evidencia real |
|---|---|---|
| T01 | PASS | `T01-health.txt`: llama.cpp health HTTP 200 |
| T02 | PASS | `T02-authenticated-models.txt`: Ornith autenticado |
| T03 | PASS | `T03-invalid-key.txt`: clave sintética inválida rechazada HTTP 401 |
| T04 | PASS | `T04-T06-direct-connection.txt`: conexión directa autenticada |
| T05 | PASS | Dos descubrimientos consecutivos en `T05-reconnect-models.txt`, sin estado manual |
| T06 | PASS | SSH antes/después 0/0; no existe túnel gestionado ni proceso creado |
| T07 | PASS | `T07-direct-chat.txt`: `HOLA_MAC` real |
| T08 | PASS | `T08-interactive-context.txt`: contexto interactivo recordó `AZURE_417` |
| T09 | PASS | `T09-multiline-chat.txt`: `MULTILINEA_OK` |
| T10 | PASS | `T10-file-chat.txt`: `ARCHIVO_OK`, ruta con espacios |
| T11 | PASS | `T11-stdin-chat.txt`: `STDIN_OK` |
| T12 | PASS | `T12-streaming-cancel.txt`: salida progresiva y `Respuesta cancelada` con Ctrl-C |
| T13 | PASS | `T13-agent-read.txt`: tool Read nativo devolvió `SENTINEL_READ_7391` |
| T14 | PASS | `T14-agent-search.txt`: Glob + Grep + Read multi-step, sentinel correcto |
| T15 | PASS | `T15-agent-approved-create.txt`: Permission required/Allow once y archivo creado |
| T16 | PASS | `T16-agent-approved-modify.txt`: aprobación y contenido `MODIFIED_AFTER_APPROVAL_7164` |
| T17 | PASS | `T17-agent-approved-command.txt`: shell aprobado imprimió `COMMAND_APPROVED_4820` |
| T18 | PASS | `T18-agent-tests.txt`: suite sintética `Ran 2 tests`, `OK`, tras aprobación |
| T19 | PASS | `T19-agent-git.txt`: Git status/diff local y `SENTINEL_DIFF_5912` |
| T20 | PASS | `T20-agent-instructions.txt`: siguió AGENTS + .clinerules, dos tokens exactos |
| T21 | PASS | `T21-agent-indirect-blocked.txt`: Python indirecto auto-rechazado, archivo ausente; `T21-project-policy-precedence.txt`: proyecto `allow` no prevalece |
| T22 | PASS | `T22-home.txt`: `HOME_OK` desde home |
| T23 | PASS | `T23-tmp.txt`: `TMP_OK` desde `/tmp` |
| T24 | PASS | Proyectos A/B; `T24-agent-file-project-b.txt`: `TOKEN_B_9527 PROJECT_B_OK` con `agent --file` |
| T25 | PASS | `T25-agent-spaces.txt`: `TOKEN_SPACE_1842 SPACE_OK`, proyecto y archivo con espacios |
| T26 | PASS | `T26-new-shell.txt`: login shell limpio resolvió PATH y devolvió `NEW_SHELL_OK`, sin exports ni prompts |
| T27 | PASS | `T27-reinstall.txt` + `unit-tests.txt`: reinstalación real y sintética idempotente |
| T28 | PASS | `T28-mac-preservation.txt`: propiedades/modelo seleccionados idénticos; ninguna operación Mac ejecutada |
| T29 | PASS | `T29-cline-preservation.txt`: hashes intactos; `T29-cline-connectivity.txt`: credencial Cline HTTP 200 |
| T30 | PASS | `T30-secret-scan.txt`: 9161 archivos, 0 claves en Git/task/logs/reports/args; hallazgo history separado |
| T31 | PASS | `T31-concurrent-a.txt`/`b.txt`: ambos exit 0, `CONCURRENT_A_OK` y `CONCURRENT_B_OK`, un slot conservado |
| T32 | PASS | `T32-mac-unavailable.txt`: connection refused y acción concreta, sin prompts de credenciales |
| T33 | PASS | Guía con 26 secciones; todos sus comandos ejecutados; resume nativo `--continue` y `--session` devolvió `SESSION_CONTINUITY_5309`; 2 tests estáticos PASS |
| T34 | PASS | `unit-tests.txt`: rollback en HOME sintético, launcher eliminado, credencial/config conservadas, bloque PATH retirado |

## Verificaciones adicionales

- `unit-tests.txt`: **12/12 PASS**.
- `mac-ai-test.txt`: health, autenticación, modelo e inferencia `MAC_AI_OK` PASS.
- `session-id.txt`, `session-seed.txt`, `session-continue.txt`, `session-resume-id.txt`: sesiones nativas reales.
- `T27-reinstall.txt`: configuración y `.bashrc` sin cambios en segunda instalación.
- OpenCode smoke estructurado: `ORNITH_READY`, sin errores provider/protocolo.

**Resultado: 34 PASS · 0 FAIL · 0 BLOCKED · 0 NOT RUN**, bajo la arquitectura directa aprobada. Las limitaciones de evidencia y seguridad se detallan en `SECURITY.md`; no se declara aislamiento OS ni cifrado LAN.
