# AGENT-ADAPTIVE-WAIT-INTERIM-PLAN — Política interina de espera local para agentes de ingeniería

**Fecha:** 2026-12-10 · **Cierre:** 2026-12-11 (Europe/Madrid)
**Estado:** DONE / APPROVED — integrado en `origin/main` (PR #383 merge `59419e20`) y activado en uso diario controlado (PR #384 merge `0fbecbf2`)
**Rama:** `feat/agent-adaptive-wait-interim` · **PR:** [#383](https://github.com/eduardo152030/mailerblend-platform-infra/pull/383) · **Activación:** [#384](https://github.com/eduardo152030/mailerblend-platform-infra/pull/384)
**Worktree:** `/home/jainer/work/mailerblend-platform-infra-agent-adaptive-wait`
**Base:** `origin/main` @ `d46bdff5c431301e5784ed029c7137fdd87202a2`
**Ejecutor:** MCA (`qwen4-35b-a3b-ud-iq4_xs` vía Cline/VS Code en WSL, proveedor local `192.168.1.61:8080`)
**Supervisor / revisor independiente:** KIMI_MOONSHOT_AI (`APPROVED` en rondas 2, 3 y activación)

## 1. Alcance

Implementar la versión interina y reutilizable de la política de espera determinista local
para agentes de ingeniería (inicialmente MCA), eliminando el polling comercial `sleep + tail`
sin ralentizar la detección de finalización ni activar cambios en producción.

### Incluido

- Auditoría de reutilización del repositorio, AI-Memory (CT640), launcher MCA y CLIs instalados.
- Política canónica versionada y esquema JSON estricto en Git.
- Resolvedor determinista con precedencia documentada, validación estricta, overrides explícitos
  auditables, fallback last-known-good verificado por hash y snapshot congelado por ejecución.
- Monitor local determinista con detección de finalización dirigida por eventos (`pidfd_open`)
  o sondeo ligero configurable (5 s por defecto), reloj monotónico, lecturas acotadas de log,
  aislamiento por `run_id`, validación estricta de rutas/permisos y salida JSON única.
- Wrapper compatible `wait-mca.sh` y launcher local `launch-mca-run.sh` con directorio privado
  por ejecución y escritura atómica del exit status real.
- Integración compacta con AI-Memory reutilizando `memory-adapter` (sin segundo ledger ni eventos
  por cada chequeo; sin tokens inventados; tolerante a indisponibilidad de CT640).
- Tests sintéticos completos (cortos, medios, largos, seguridad, configuración, reloj, latencia).
- Medición A/B reproducible con replay sintético y separación entre llamadas de herramienta,
  reinvocaciones de supervisor, peticiones de inferencia y tokens (null cuando no se midan).
- Contrato de configuración para el futuro Agent Memory Center (dashboard no implementado).
- Regla de gobernanza propuesta (`PROPOSED`), documentación operativa y procedimiento de reversión.

### Excluido (no autorizado)

- Activación o despliegue en producción, push, PR, issues nuevos o merge sin permiso PO adicional.
- Monitor adaptativo/histórico completo, detección `STALLED`, recuperación automática, leases,
  terminación de procesos, fallback comercial automático, dashboard frontend/backend.
- Modificación de `llama-server`, servidor de inferencia Mac, credenciales PVE/host o contenedores.
- Ejecución de Codex, interrupción de agentes reales o interferencia con la Fase VI en curso.
- Cierre de #329/#330/#311/#309 ni afirmaciones de T06-P o L3 Managed Continuity.

## 2. Decisión de ubicación (desviación de diseño autorizada §6)

La propuesta suministrada (`Solicitud_Ejecucion_Politica_Espera_Adaptativa.md` §3.2, §9, §12)
ubicaba los artefactos en `scripts/knowledge-platform/`.

**Decisión:** ubicarlos en `services/infra-agent-memory/`:

```text
services/infra-agent-memory/wait-policy.yaml
services/infra-agent-memory/wait-policy.schema.json
services/infra-agent-memory/bin/wait-agent
services/infra-agent-memory/bin/wait-mca.sh
services/infra-agent-memory/bin/launch-mca-run.sh
services/infra-agent-memory/bin/wait-memory-report
services/infra-agent-memory/tests/test_wait_policy.py
services/infra-agent-memory/tests/test-wait-mca.sh
services/infra-agent-memory/docs/ADAPTIVE-WAIT-POLICY.md
```

**Evidencia:**
- `scripts/knowledge-platform/` contiene exclusivamente despliegue, backup, publicación y pruebas
  E2E de la plataforma editorial Outline/Draw.io/PlantUML (CT633–635, Fase VI).
- La espera determinista aplica a cualquier tarea de ingeniería de MCA y futuros agentes locales,
  no solo a flujos del Content Agent.
- `services/infra-agent-memory/` ya centraliza `bin/`, `clients/`, `hooks/`, `tests/` y `docs/`
  para capacidades transversales de agentes y ya depende de Python 3.

Se mantiene una única implementación canónica y un único launcher reutilizable.


## 3. Reconciliación arquitectónica y correcciones W01–W12

| Requisito | Resolución en la versión interina |
|---|---|
| W01 Espera bloqueante | En Kimi Code CLI 2.9.0 (verificado en `main.mjs`), Bash foreground tiene timeout por defecto 60 s y **máximo 300 s** (al agotarse pasa a background sin matar por defecto). El presupuesto de 2700 s se acota por perfil de runtime (`min(policy, runtime_cap)`). El agente se lanza en sesión de proceso independiente (`start_new_session=True`), por lo que un timeout de la herramienta del supervisor nunca lo termina. |
| Latencia cero | `pidfd_open(pid)` + `select.poll()` despierta al monitor en milisegundos cuando el proceso hijo termina, sin esperar al intervalo de chequeo ni al presupuesto máximo. Fallback a chequeo ligero cada 5 s (`completion_poll_seconds`). Diagnóstico pesado separado cada 30 s (`diagnostic_interval_seconds`). |
| W02 Inactividad | `IDLE` solo indica ausencia de cambios en el log; por defecto `escalate_on_idle=false`, por lo que se registra como observación y la espera continúa sin despertar al supervisor comercial. Nunca equivale a `STALLED`. |
| W03 Repetición | Se detecta solo en la ventana acotada de líneas de acción (`^[$] `). Por defecto `escalate_on_repetition=false`: se registra `REPETITION_OBSERVED` en `observations` sin cortar la espera. Exit 3 queda reservado para cuando una política explícita active la escalada (estado `REPETITION_OBSERVED`, compatible con el código 3 de `LOOPING`). |
| W04 Identidad de ejecución | `run_id` único (`<utc>-<uuid12>`) por intento. `TASK.json` vincula `task_id`, `run_id`, `pid`, `proc_start_ticks` (campo 22 de `/proc/<pid>/stat`), actor y hash de política. Exit status en `<run_id>.exit`. Se rechaza metadata stale o con PID reutilizado. |
| W05 Seguridad FS | Directorio privado `0700` propiedad del UID actual, rechazo de symlinks en cualquier componente (`lstat`/`O_NOFOLLOW`), contención estricta dentro de `run_dir`, ficheros regulares no escribibles por grupo/otros. Variables `MCA_LOG`/`MCA_EXIT` arbitrarias quedan prohibidas como bypass. |
| W06 Configuración | Resolvedor real conectado al monitor. Orden: (1) política canónica de Git válida y aprobada; (2) snapshot local last-known-good verificado por hash cuando la canónica está *ausente*; (3) defaults explícitos del repositorio cuando ambas están ausentes. Configuración *inválida* o no autorizada falla cerrada (`USAGE`, exit 2), nunca se sustituye silenciosamente. Overrides por agente/proyecto/categoría validados con motivo de auditoría obligatorio. |
| W07 Salida JSON | Exactamente una línea JSON válida en stdout para todos los caminos de salida. Serialización con `json.dumps`, parseo estricto de exit codes (`^[0-9]{1,3}$`, rango 0–255 salvo convención documentada), stderr solo con mensajes estáticos. |
| W08 Telemetría ausente | Log inexistente o ilegible → `MONITOR_ERROR` (exit 7), `telemetry_status: UNAVAILABLE`, `process_state: UNKNOWN`. Nunca se interpreta como `IDLE`. |
| W09 Reloj | Todos los umbrales de espera e inactividad usan `time.monotonic()`. Timestamps de evidencia en UTC ISO-8601. Cambios de hora del sistema no alteran los umbrales. |
| W10 Consumo | Lecturas incrementales con `os.pread` limitadas a `log_window_bytes` (64 KiB por defecto) cada 30 s; sin escaneo completo del transcript. |
| W11 Errores de monitor | Configuración inválida, regex inválida, rutas inseguras, permisos inseguros o exit file malformado producen JSON de error específico y exit code documentado. |
| W12 Medición comercial | El contrato distingue `local_monitor_checks`, `supervisor_tool_invocations`, `supervisor_reinvocations`, `commercial_inference_requests` y tokens input/output/cached (estos últimos `null` cuando el runtime no los expone). |


### Conflictos de gobernanza documentados

1. **Regla 03/06 vs §19 de la misión:** la regla 06 contempla push y PR al cierre de tareas con
   cambios; la misión §19 prohíbe push/PR/issues sin autorización PO separada. Se aplica la
   restricción más estricta de la misión: commits y diff local en el worktree dedicado, entrega
   como `READY_FOR_INDEPENDENT_REVIEW` y solicitud de autorización para publicar.
2. **Solicitud §4 vs §6 de la misión:** la solicitud limitaba rutas a `scripts/knowledge-platform/`;
   la misión §6 autoriza explícitamente reevaluar la ubicación y registrar la desviación.
3. **Estado de la regla:** se entregó en estado `PROPOSED` hasta la revisión independiente; tras la
   aprobación expresa del Product Owner del 2026-12-11 (PR #384), la Regla 20 y la política pasaron
   a `APPROVED` para uso diario controlado.

## 4. Criterios de aceptación verificables

- [x] `bash -n` pasa para `bin/wait-mca.sh`, `bin/launch-mca-run.sh` y `tests/test-wait-mca.sh`.
- [x] `wait-policy.yaml` valida contra `wait-policy.schema.json`; claves desconocidas, valores
      fuera de rango, regex inválidas o overrides sin motivo se rechazan.
- [x] Un proceso que termina en <1 s devuelve `EXITED` en ≤5 s (medido: 24–36 ms con `pidfd`),
      con `completion_detection_latency_ms` medido por separado del tiempo de ejecución del agente.
- [x] Ejecuciones cortas (0.2 s), medias (6–8 s) y largas (12–32 s) completan sin esperas mínimas
      artificiales ni llamadas comerciales de supervisión durante la espera.
- [x] Un exit code distinto de cero se propaga en `agent_exit_code` sin declarar éxito de ingeniería.
- [x] Todos los casos de prueba obligatorios y de aceptación dirigida (31 tests Python + 11 casos
      Bash) pasan usando únicamente procesos y ficheros sintéticos.
- [x] La suite de regresión completa de AI-Memory (`python3 -m unittest discover -s tests`)
      pasa: **151/151 OK**, sin fallos de baseline ajenos.
- [x] La medición A/B sintética (control 8 llamadas totales / 2 reinvocaciones vs tratamiento 6
      llamadas / 0 reinvocaciones, incluyendo lanzamientos; 30 ms latencia máxima) y la aceptación
      A/B real (3 → 1 llamadas de espera; 6 vs 6 turnos totales; tokens no medidos) se archivan en
      `docs/evidence/phase7-wait/`. La espera en background de 305 s con 0 sondeos queda en
      `kimi-background-wake-latest.json`.
- [x] Ningún artefacto versionado contiene secretos, logs reales ni canarios sin redactar.

## 5. Pruebas requeridas

1. `python3 -m unittest tests/test_wait_policy.py -v` (unitarios y de integración con procesos sintéticos).
2. `bash tests/test-wait-mca.sh` (contrato Bash, `bash -n`, casos de compatibilidad).
3. `python3 -m unittest discover -s tests -v` (regresión completa de `infra-agent-memory`).
4. `python3 services/infra-agent-memory/tests/ab_wait_replay.py` (replay A/B secuencial).
5. `git diff --check` y revisión de secretos en el diff.

## 6. Cierre y siguiente paso

Implementación, pruebas, aceptación A/B real (>300 s en background sin sondeos), revisión
independiente de KIMI_MOONSHOT_AI e integración completados el 2026-12-11:

- **PR #383:** merge `59419e20f7c662f2ce8b821358207d6d9c306e97` (HEAD `70a8361b`).
- **PR #384 (activación):** merge `0fbecbf22f37120bd8a4fffb4f72d6b2b6cc1b38` (HEAD `13c0e6dc`).
- **Política efectiva:** `status: APPROVED`, `policy_hash` `933cbb5d56b0f14585dab7d22d53637553b51058c5534194368aacd535c1ad0a`.
- **Documentación publicada:** ficha AI-Memory en Outline (`93ebe37f-bc12-4e63-ae13-817918ef77de`, rev 17).
- **Pendientes:** ahorro de tokens comerciales sin medir (#364 abierto; evidencia de 45 min solo
  cuando surja de forma natural), auditoría futura de Codex (#361), detección confirmada de
  bucles/`STALLED` y certificación de Codex.
