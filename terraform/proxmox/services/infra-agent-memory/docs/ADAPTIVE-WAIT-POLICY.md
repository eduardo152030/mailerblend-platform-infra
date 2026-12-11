# Política interina de espera determinista para agentes locales

**Versión:** `1.0.0-interim` · **Fecha:** 2026-12-10 (Europe/Madrid)
**Estado:** `APPROVED` — uso diario controlado para KIMI_MOONSHOT_AI supervisando MCA (PR #383 integrado en `59419e20`; activación gobernada por el PO el 2026-12-11)
**Plan:** [AGENT-ADAPTIVE-WAIT-INTERIM-PLAN](../../../docs/roadmap/planes/AGENT-ADAPTIVE-WAIT-INTERIM-PLAN.md)

## 1. Objetivo y principio de latencia cero

Eliminar el polling comercial `sleep + tail` de KIMI_MOONSHOT_AI, Codex y futuros supervisores
comerciales mientras MCA (u otro agente local) ejecuta tareas de ingeniería.

- El presupuesto de espera es una **ventana máxima de observación**, nunca un tiempo mínimo.
- La finalización del proceso se detecta por eventos (`pidfd_open` + `select.poll` en Linux) o,
  como fallback, con un chequeo ligero cada **5 s** (`completion_poll_seconds`).
- El diagnóstico (ventana acotada del log) se ejecuta cada **30 s** (`diagnostic_interval_seconds`),
  separado del chequeo de finalización. Ningún chequeo local invoca un modelo.
- La lentitud no es un fallo: esta versión interina **no implementa `STALLED`**, no mata procesos
  y no activa fallback comercial.

## 2. Arquitectura y ubicación

| Componente | Autoridad | Ubicación |
|---|---|---|
| Política canónica y schema | Git (`wait-policy.yaml`, `wait-policy.schema.json`) | `services/infra-agent-memory/` |
| Launcher | `run_id`, PID + `proc_start_ticks`, log nuevo, exit status atómico | `bin/launch-mca-run.sh` → `bin/launch-agent-run` |
| Monitor local | Espera read-only, reloj monotónico, JSON único | `bin/wait-mca.sh` → `bin/wait-agent` |
| Resolvedor | Precedencia canónica > LKG verificado > defaults | `bin/wait-policy-lib` |
| AI-Memory | Resumen compacto e idempotente por ejecución | `bin/wait-memory-report` → `bin/memory-adapter` |

**Desviación de ubicación respecto a la propuesta inicial:** se eligió
`services/infra-agent-memory/` en lugar de `scripts/knowledge-platform/` porque esta última se
reserva a la plataforma editorial Outline/Draw.io/PlantUML (Fase VI), mientras que la espera
determista es transversal a todo agente de ingeniería. Se mantiene una única implementación.

## 3. Instalación e invocación local

No requiere instalar servicios ni modificar `llama-server`. Requiere Python 3.10+ con `yaml` y
`jsonschema` (ya presentes en la estación de trabajo) y Linux con `/proc`.

```bash
cd terraform/proxmox/services/infra-agent-memory

# 1. Lanzar una tarea MCA en segundo plano desacoplado (o --dry-run-command para pruebas).
LAUNCH_JSON=$(bin/launch-mca-run.sh --task-id mi-tarea --workdir "$PWD" \
  --project platform-infra --prompt "Implementa el cambio acotado")
RUN_DIR=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["run_dir"])' <<< "$LAUNCH_JSON")

# 2a. Espera determinista en primer plano (tope de 295 s para kimi-code-cli).
bin/wait-mca.sh mi-tarea --run-dir "$RUN_DIR" --runtime kimi-code-cli > /tmp/wait-result.json

# 2b. Alternativa sin despertares intermedios: en Kimi CLI, invocar con la herramienta Bash
#     run_in_background=true y disable_timeout=true, añadiendo --background (usa 2700 s de política).
#     Al llegar la notificación task.completed, comprobar que state == "EXITED" antes de darla por terminada.
bin/wait-mca.sh mi-tarea --run-dir "$RUN_DIR" --runtime kimi-code-cli --background > /tmp/wait-result.json

# 3. Registrar resumen compacto en AI-Memory (tolerante a indisponibilidad).
bin/wait-memory-report --run-dir "$RUN_DIR" --result-file /tmp/wait-result.json \
  --workspace mailerblend --project platform-infra
```

El launcher crea `$XDG_RUNTIME_DIR/infra-agent-memory/runs/<task_id>/<run_id>/` (o
`~/.local/state/infra-agent-memory/runs/...`) con modo `0700`, log nuevo `0600`, `policy.json`
congelado y `TASK.json` con `pid` y `proc_start_ticks`. El worker escribe `<run_id>.exit` de
forma atómica solo cuando el proceso hijo ha terminado realmente.

## 4. Precedencia y validación de configuración

1. **Política canónica del repositorio** (`wait-policy.yaml`): si existe y es válida, se usa.
   Si está presente pero es inválida, tiene claves desconocidas, rangos fuera de límite, regex
   incorrecta o permisos inseguros, **falla cerrada** (`USAGE`, exit 2); nunca se sustituye en
   silencio. Si está `APPROVED`, actualiza el snapshot local last-known-good (`0600`).
2. **Last-known-good local verificado**: solo cuando la canónica está *ausente*, se carga
   `<state_dir>/wait-policy.last-good.json` si su `policy_hash` coincide y pasa el schema.
3. **Defaults explícitos del repositorio** (`REPO_DEFAULTS`): cuando ambas están ausentes.

Los `overrides` por `agent`, `project` o `category` son explícitos, requieren `audit_reason` y
solo pueden ajustar parámetros numéricos de espera/ventana/repetición. Jamás pueden habilitar
terminación de procesos ni fallback comercial (`const: false` en el schema).

Cada ejecución congela su política en `policy.json`; cambiar la política canónica a mitad de una
ejecución no altera la espera en curso, y una manipulación del snapshot se rechaza por hash.

## 5. Contrato de salida y códigos de retorno

`stdout` emite **exactamente una línea JSON** válida; `stderr` solo contiene diagnósticos
estáticos. Nunca se incluyen comandos, prompts ni extractos del log.

| Exit | `state` | Significado interino |
|---:|---|---|
| 0 | `EXITED` | Exit status válido recibido (`agent_exit_code` real; admite `-signum` si el proceso murió por señal, según `Popen.returncode`). **No implica éxito de ingeniería** (`task_outcome` sigue en `NONE`). |
| 2 | `USAGE` | Argumentos, configuración, ruta o snapshot de política inválidos/no autorizados. |
| 3 | `REPETITION_OBSERVED` | Umbral de repetición alcanzado **solo si** `escalate_on_repetition=true` (desactivado por defecto). Sustituye al nombre `LOOPING` para no afirmar un bucle real. |
| 4 | `IDLE` | Ausencia de actividad en el log **solo si** `escalate_on_idle=true` (desactivado por defecto). Nunca equivale a `STALLED`. |
| 5 | `STILL_RUNNING` | Presupuesto máximo de observación (2700 s por defecto) agotado o monitor interrumpido. **`process_state: "RUNNING"` y `task_outcome: "NONE"`**: el agente sigue vivo y la tarea NO ha terminado. La notificación `task.completed` del CLI sobre el monitor no equivale a finalización de la tarea salvo que `state == "EXITED"`. |
| 6 | `INVALID_EXIT` | Exit file vacío, malformado, fuera de rango o anterior al inicio de la ejecución. |
| 7 | `MONITOR_ERROR` | Telemetría ausente/ilegible, symlink rechazado o exit status ausente tras finalizar el proceso. |

Campos principales: `schema_version`, `task_id`, `run_id`, `state`, `process_state`,
`activity_assessment`, `task_outcome`, `telemetry_status`, `policy_version`, `policy_hash`,
`policy_source`, `policy_status`, `elapsed_seconds`, `agent_exit_code`, `reason_code` y
`observations` (`monitor_checks`, `diagnostic_checks`, `idle_seconds`, `repeats`, `action_hash`,
`completion_detection_latency_ms`), `effective_policy` (presupuesto y umbrales realmente aplicados
tras tope de runtime o modo `--background`) y `cli_overrides`. `activity_assessment` solo es
`ACTIVE` si se observó escritura del log durante la espera; si no hay evidencia suficiente es
`UNKNOWN` (nunca se asume `ACTIVE` por defecto).

## 6. Política del supervisor y compatibilidad de wake-up

El supervisor asigna la tarea una sola vez. Durante la espera ordinaria no razona, no ejecuta
`sleep + tail`, no lee transcripts completos y no envía informes de estado rutinarios. Solo
reanuda razonamiento ante un resultado terminal, un error verificado del monitor, una decisión
de autorización necesaria o la imposibilidad de continuar la espera bloqueante.

| Runtime | Capacidad verificada (solo lectura) | Estrategia de espera soportada | Límite / restricción |
|---|---|---|---|
| **Kimi Code CLI 2.9.0** (comercial KIMI_MOONSHOT_AI) | `Bash` foreground: defecto 60 s, **máx 300 s**. Al agotarse pasa a background sin matar. En background admite `disable_timeout=true`. `WaitFor` es **experimental desactivado** (`KIMI_CODE_EXPERIMENTAL_WAIT_FOR`), limitado a **1–90 s** por llamada y solo espera *slots* desacoplados de la propia sesión del CLI. Soporta `-p` y `-S`/`-c`. | (a) Primer plano: `wait-mca.sh ... --runtime kimi-code-cli` (hasta 295 s; cada reinvocación vuelve a llamar al modelo comercial). (b) **Sin despertares intermedios:** ejecutar `wait-mca.sh ... --runtime kimi-code-cli --background` con `Bash(run_in_background=true, disable_timeout=true)`; el flag `--background` usa los 2700 s completos de la política y el CLI entrega **una única notificación `task.completed`** al finalizar. | En modo background sigue requiriendo **1 turno de inferencia al completar** (no cero) y que el CLI supervisor siga vivo (si se cierra, la tarea queda `lost`, aunque MCA sobrevive). Si el presupuesto de 2700 s vence con `STILL_RUNNING`, `process_state` sigue en `RUNNING`. `WaitFor` no elimina inferencias (~20 turnos en 30 min). |
| **MCA** (`mac-coding-agent` 2.9.0 sobre Qwen4 local) | `Bash` con las mismas cotas del framework, pero `[tools] enabled` en `agent-home/config.toml` solo habilita `Read, Write, Edit, Bash, Glob, Grep` (`WaitFor` deshabilitado). Proveedor fijo `http://192.168.1.61:8080/v1`. | Como ejecutor, se lanza mediante `launch-mca-run.sh` en sesión de proceso propia. | Nunca cambia a proveedor comercial; su inferencia es local. |
| **Cline (VS Code)** | `run_commands` con `timeout` configurable en el comando. | Llamada bloqueante local acotada por perfil `cline` (`120 s` por defecto). | El timeout de la herramienta no termina al agente lanzado por `launch-mca-run.sh`. |
| **Codex CLI** | **No ejecutado** por prohibición expresa de la misión. | Pendiente de verificación de `--help` cuando el PO lo autorice. | Sin capacidades asumidas ni relanzamiento automático. |

## 7. Revisión de seguridad

- **W01/W04/W05 (proceso y FS):** el agente se lanza con `start_new_session=True`; un timeout o
  señal sobre el monitor nunca termina al agente. El monitor rechaza symlinks en cualquier
  componente del `run_dir`, logs o exit files (`O_NOFOLLOW` + `lstat`), exige `0700` en el
  directorio y propiedad del UID actual, y vincula el PID con `proc_start_ticks` para evitar
  reutilización de PID. Las variables `MCA_LOG`, `MCA_EXIT` y `MCA_ACTIVITY_FILES` se rechazan.
- **W06/W11 (configuración):** validación JSON Schema Draft-07 estricta, límites enteros,
  `additionalProperties: false`, regex acotada y overrides auditados. Configuración presente pero
  inválida falla cerrada (`USAGE`, exit 2).
- **W07/W08 (salida y telemetría):** exactamente una línea JSON por ejecución; los secretos
  canary en logs no aparecen en stdout/stderr. Log ausente → `MONITOR_ERROR` (`UNAVAILABLE`),
  nunca `IDLE`.
- **W09/W10 (reloj y recursos):** `time.monotonic()` para espera e inactividad; lecturas con
  `os.pread` acotadas a `log_window_bytes` (64 KiB por defecto). Despertar inmediato ante
  `SIGTERM`/`SIGINT` mediante `socketpair` no bloqueante y sin bucle activo durante la gracia de salida.
- **Limitaciones explícitas de detección de repetición/bucles:** (1) solo inspecciona los últimos
  64 KiB y 200 líneas cada 30 s (descartando la primera línea parcial del corte); (2) cuenta
  ocurrencias **totales, no consecutivas**, de líneas idénticas `^[$] `, por lo que comandos
  legítimos repetidos o alternados pueden alcanzar el umbral 4 sin ser un bucle real; (3) depende
  del formato `$ <comando>` de MCA; (4) `action_hash` es SHA-256 sin sal (reversible por diccionario
  para comandos cortos comunes); (5) el escalado está desactivado por defecto y **nunca** se declara
  `STALLED`.
- **Garantías residuales AI-Memory (#329/#330):** los eventos se escriben como páginas
  `_events/<uuid>.md` con `create_only: true` y firma HMAC-SHA256 con la clave del agente. Como
  documenta `docs/adr/EVENT-LEDGER.md`, esto **no** proporciona append-only ni atribución
  verificada por servidor; un escritor autorizado del proyecto podría sobrescribir páginas. No
  se reclama cumplimiento de T06-P ni L3 Managed Continuity.

## 8. Contrato de configuración para el futuro Agent Memory Center

El futuro dashboard podrá gestionar esta política sin cambios de código fuente respetando:

| Concepto | Contrato |
|---|---|
| Perfiles de agente | `profiles.<agent>` (`agent`, `runtime`, `supervisor_runtimes`). |
| Estrategia | `fixed` en la versión interina; `adaptive`/`historical` quedan reservadas a una fase posterior. |
| Campos soportados | Los definidos en `wait-policy.schema.json` (intervalos, presupuesto, umbral idle, ventana de log, repetición, escalados desactivados). |
| Alcance y precedencia | Canónica Git > LKG verificado (si ausente) > defaults; overrides explícitos con `match` y `audit_reason`. |
| Política efectiva e identidad | `policy_version`, `policy_hash` (SHA-256 del JSON canónico) y `policy_source` en cada ejecución. |
| Estado de aprobación | `PROPOSED` → `APPROVED` → `REJECTED`. Git sigue siendo autoritativo. |
| Flujo de cambio autorizado | Propuesta en rama/worktree → validación de schema → tests sintéticos → revisión independiente → aprobación PO → merge → actualización LKG. |
| Validación y errores | Respuestas `INVALID_CONFIG`, `INVALID_PATTERN`, `OVERSIZED_CONFIG`, `UNSAFE_PERMISSIONS`, `UNAUTHORIZED_CONFIG`. |
| Auditoría | Registro del diff Git, autor, revisor, `policy_hash` anterior/nuevo y `audit_reason` de cada override. |
| Rollback | Revertir el commit de política en Git (o restaurar la revisión anterior); los snapshots LKG solo se actualizan con versiones `APPROVED` válidas. |
| Tareas en ejecución | Cada ejecución usa su `policy.json` congelado: un cambio de política nunca altera ni mata tareas ya lanzadas. |

No se implementa frontend, backend ni endpoints nuevos en esta misión.

## 8.1. Evidencia A/B sintética reproducible

Ejecutado con `python3 tests/ab_wait_replay.py` (artefacto completo en
[`docs/evidence/phase7-wait/ab-replay-latest.json`](evidence/phase7-wait/ab-replay-latest.json)):

| Métrica (3 tareas sintéticas: 2 s, 8 s, 32 s; incluye llamada de lanzamiento en ambos brazos) | Control `sleep 28` | Espera determinista |
|---|---:|---:|
| Invocaciones de herramienta del supervisor | 8 (3 lanzamientos + 5 sondeos) | 6 (3 lanzamientos + 3 esperas) |
| Reinvocaciones del supervisor | 2 | 0 |
| Latencia máxima de detección de finalización | N/A (hasta 28 s) | 30 ms |
| Salidas prematuras / falsos `IDLE` / falsos bucles | 0 / 0 / 0 | 0 / 0 / 0 |
| Precisión del resultado | 100 % | 100 % |
| Peticiones de inferencia comercial / tokens input/output/cached | `null` (no expuestos) | `null` (no expuestos) |

En el replay determinista de planificación para tareas largas (300 s / 900 s / 1800 s), el
control realiza 11 / 32 / 64 sondeos frente a 2 / 4 / 7 esperas bloqueantes con tope de 295 s
de Kimi CLI (y 1 llamada con `pidfd` si el runtime permite espera indefinida). No se fabrica
ningún porcentaje de ahorro de tokens comerciales sin un A/B real autorizado.

### Aceptación A/B real acotada (KIMI_MOONSHOT_AI + MCA)

Ejecutada el 2026-12-10 en `/tmp/phase7-real-ab` (evidencia sanitizada en
[`docs/evidence/phase7-wait/real-agent-ab-latest.json`](evidence/phase7-wait/real-agent-ab-latest.json))
con KIMI_MOONSHOT_AI (`kimi -p --output-format stream-json`) supervisando tareas de 35 s:

- **Llamadas de espera:** el control (`sleep 12` + `ls`) requirió **3 llamadas de sondeo** frente a
  **1 llamada bloqueante** de `wait-mca.sh` en tratamiento (detección en **28 ms**).
- **Turnos totales del supervisor:** permanecieron en **6 vs 6** (5 tool calls en ambos brazos): en
  tratamiento, Kimi realizó 2 llamadas extra de verificación porque un `done.flag` relativo se
  escribió en el cwd de lanzamiento y no en `run_dir`. Por tanto, **no se reduce el número total de
  turnos en tareas cortas**; el beneficio crece con la duración (un sondeo de 28 s en una tarea de
  900 s implicaría ~32 turnos frente a 4 tramos de 295 s o 1 espera en background).
- **MCA real (`prime.py` + `test_prime.py`):** MCA escribió ambos archivos y pasó 6 tests
  unitarios (`OK`); `wait-mca.sh` devolvió `EXITED` con `agent_exit_code=0` en ~38 s. Kimi llamó
  primero a `wait-mca.sh` sin ruta absoluta (`command not found`, exit 127) y reintentó con la
  ruta completa (2 llamadas al monitor; 7 turnos totales).
- **Ahorro de tokens comerciales:** **NO medido**. `stream-json` de Kimi CLI 2.9.0 expone turnos y
  tool calls, pero no contadores de tokens; se reportan como `null` (no fabricados).

## 9. Integración con AI-Memory

`bin/wait-memory-report` emite **un único evento** `agent.wait.completed` por ejecución mediante
`memory-adapter` (`emit_event`), con `event_id` determinista (`uuid5` de `run_id`) para
idempotencia y spool local en caso de fallo de red. Nunca emite eventos por chequeo del monitor.

Vincula la evidencia al scope autorizado de `TASK.json` (`workspace`, `project`) rechazando
overrides de scope conflictivos (exit 2), y distingue `executor_agent`, `supervisor_agent` y
`reporting_agent` (identidad autenticada). La clave idempotente `uuid5` incluye la fase de ciclo
de vida (`interim` vs `terminal`) y el estado: un `STILL_RUNNING` intermedio **nunca** impide
registrar el resumen terminal definitivo del mismo `run_id`, y los reintentos terminales siguen
siendo idempotentes. Valida esquema del resultado (objeto JSON ≤64 KiB, estado conocido,
`elapsed_seconds` acotado) y contadores enteros no negativos. Solo invoca
`memory.record_context_usage` si se aportan contadores reales de tokens; en caso contrario los
campos quedan en `null`. La indisponibilidad de AI-Memory nunca bloquea la ejecución local.

## 10. Reversión y decisiones de activación solicitadas al PO

**Reversión:** al no haber cambios en producción ni en `llama-server`, basta con no activar la
regla propuesta. Si se hubiera adoptado localmente, desactivar el uso de `launch-mca-run.sh` /
`wait-mca.sh` y revertir el commit de la rama restaura el comportamiento previo; los directorios
sintéticos de prueba se crean bajo `/tmp` y se eliminan solos.

**Activación gobernada (2026-12-11):** el Product Owner aprobó la integración del PR #383
(merge SHA `59419e20f7c662f2ce8b821358207d6d9c306e97`) y la activación de la Regla 20 y de esta
política (`status: APPROVED`) para uso diario controlado de KIMI_MOONSHOT_AI supervisando MCA,
priorizando la espera nativa en background (`run_in_background=true`, `disable_timeout=true` +
`--background`). El ahorro de tokens comerciales sigue sin medirse; #364 permanece abierto y la
auditoría futura de Codex queda registrada en #361. La detección confirmada de bucles/`STALLED` y
la certificación de Codex siguen pendientes, y la terminación automática de procesos y el fallback
comercial permanecen desactivados.
