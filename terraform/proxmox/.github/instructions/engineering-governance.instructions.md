---
applyTo: "**"
description: "Complete engineering governance rules for terraform/proxmox workspace - all 17 mandatory rules from .clinerules/ with full inline content"
---

# Engineering Governance — Complete Rules Reference

This file contains the COMPLETE CONTENTS of all governance source files from `.clinerules/`. All mandatory controls, thresholds, exceptions, source references and authorization gates are available directly in this native agent context.

**Source**: `/home/jainer/work/mailerblend-platform-infra/terraform/proxmox/.clinerules/`  
**Rules included**: 18 (01-18) + 2 workflow files  
**Revision**: Current as of session creation  

---

## Rule 01 — Reglas de acción directa y control de bucles


PRIORIDAD ALTA: Estas reglas controlan la ejecución, los reintentos,
la verificación y la detención de tareas. Toda tarea empieza con
la [regla 03](03-git-workflow.md). Los límites de reintentos respetan
las validaciones distintas que exige el plan, el issue o el runbook.

## 1. Ejecución directa

- Actúa de forma directa y decisiva.
- Antes de cada herramienta, expresa como máximo una frase breve indicando
  la siguiente acción.
- No narres deliberaciones internas, dudas hipotéticas ni alternativas
  que todavía no vas a ejecutar.
- No vuelvas a planificar una tarea salvo que aparezca información nueva
  que cambie materialmente el enfoque.
- Evita reescrituras completas Usa replace_in_file para cambios parciales. No reescribas archivos completos a menos de que sea necesario,  Sé conciso y entrega el cierre breve que requiera la tarea.

## 2. Uso de herramientas y verificación

- Confía en los resultados exitosos de las herramientas.
- Después de una edición exitosa, realiza como máximo una verificación
  dirigida por comprobación necesaria: `git diff`, una prueba concreta o una
  lectura del fragmento afectado.
- No releas un archivo únicamente para confirmar algo que una herramienta
  ya confirmó correctamente.
- No leas el mismo archivo más de dos veces en una tarea, salvo que:
  - el archivo haya cambiado;
  - la lectura anterior fuera parcial;
  - exista una contradicción concreta que deba resolverse.
- No repitas una llamada con los mismos argumentos después de un fallo.

## 3. Política anti-bucles

- Realiza como máximo dos verificaciones del mismo criterio sobre el mismo
  estado: la inicial y una segunda solo si falta un dato concreto o hay una
  contradicción. Si el resultado ya es concluyente, regístralo y avanza.
- Cuenta como la misma verificación releer el mismo plan con otros filtros,
  repetir la consulta del mismo SHA o estado Git, o comprobar el mismo dato
  con otra herramienta. Alternar comprobaciones o compactar/reanudar el
  contexto conserva el recuento y la evidencia disponible.
- Tras la segunda comprobación, si el criterio sigue sin resolverse, indica
  qué evidencia falta y detén el paso dependiente. Si ya completaste los
  pasos autorizados, entrega el resumen final y termina el turno.
- Las verificaciones de criterios distintos y las de un estado que cambió
  materialmente (por ejemplo, controles antes y después de un cambio
  autorizado) se cuentan por separado. Los reintentos por errores de
  ejecución siguen el límite indicado abajo.

- Máximo tres intentos para el mismo error o bloqueo:
  un intento inicial y dos reintentos.
- Antes de cada reintento, identifica brevemente la causa probable.
- Cada reintento debe cambiar la estrategia, comando, ruta, herramienta
  o hipótesis.
- No realices un cuarto intento sobre el mismo bloqueo.
- Para procesos en segundo plano, consulta su estado como máximo dos veces.
  No hagas polling repetitivo.
  Para suites de tests/builds, la salida final del comando es
  autoritativa — ver `.clinerules/04-test-command-loop-prevention.md`.

## 4. Detención y reporte

Tras tres intentos fallidos, termina el turno y responde:

[FALLO DETECTADO]
Objetivo y bloqueo actual.

[INTENTOS REALIZADOS]

1. Enfoque y resultado.
2. Enfoque y resultado.
3. Enfoque y resultado.

[ACCIÓN REQUERIDA DEL USUARIO]
Información, permiso o acción concreta necesaria para continuar.

## 5. Registro de decisiones

- No registres cadenas internas de pensamiento.
- Registra únicamente decisiones técnicas, evidencia observada,
  acción ejecutada y resultado.
- No registres lecturas, listados ni acciones triviales.
- Escribe una sola entrada al terminar una decisión arquitectónica,
  un análisis de causa raíz o un cambio real de estrategia.
- Máximo cinco líneas por entrada.

Ubicación:

- Con task o Issue: `reasoning-content/MM-DD-YYYY_hh-mm-ss_Thinking_task_[NUMERO].md`
- Sin task o Issue: `reasoning-content/MM-DD-YYYY_hh-mm-ss_Thinking_task_DRAFT.md`

Formato:

## [Fecha y hora] — [Tarea]

- Decisión:
- Evidencia:
- Acción:
- Resultado: Éxito | Fallo | Pendiente

## 6. Principio IAC-only (Infrastructure-as-Code)

Este repositorio gestiona 17 contenedores LXC en Proxmox mediante Terraform.
**Nunca ejecutes comandos interactivos en producción.**

- **Prohibido**: `pct shell`, `ssh <service>`, `docker exec`, `vim`/`nano`
  en cualquier CT de producción.
- **Obligatorio**: todos los cambios deben ser declarativos (Terraform) o
  mediante scripts versionados en `scripts/`.
- **Excepción**: diagnóstico de lectura (`pct exec`, `ssh -o StrictHostKeyChecking=yes`)
  está permitido siempre que no modifique nada.
- **Ejemplo correcto**: para cambiar la configuración de un CT, edita el
  bloque correspondiente en `terraform/` y ejecuta
  `terraform apply -parallelism=1 -target=proxmox_virtual_environment_container.svc["<service>"]`.
- **Ejemplo incorrecto**: `ssh CT621 "systemctl restart nginx"`.
- Verifica idempotencia: una segunda aplicación sin cambios no debe recrear
  ni recargar servicios innecesariamente.
- No desactives verificación SSH/TLS ni modifiques la configuración SSH del
  propietario para eludir un bloqueo.

---

## Rule 02 — Evitar bucles de lecturas con `read_files`


## Regla principal

**Al trabajar en este repositorio, evitar `read_files` y `read_file`.**
Para inspeccionar archivos, usar `run_commands` con `sed`, `rg`, `cat` o
`git diff` y leer solo lo necesario.

## Problema

Las sesiones anteriores entraron en bucles de llamadas idénticas a
`read_files` que impedían avanzar en la tarea. La tarea avanzó al cambiar
a `run_commands` con `cat` para leer el inventario.

La causa raíz del fallo de `read_files` sigue sin confirmarse (posible
problema de permisos, ruta relativa vs absoluta o límite de tamaño).

## Comportamiento obligatorio

### Antes de leer

- Usar `run_commands` con `cat <ruta>`, `sed -n 'N,Mp' <ruta>`,
  `rg 'patrón' <ruta>` o `git diff` para inspeccionar archivos.
- Reservar `read_files` para los casos de la sección Excepciones.

### Si la lectura funciona

- Usar el resultado inmediatamente para pasar al siguiente paso.
- No releer el mismo archivo salvo que haya cambiado.

### Si la lectura falla

- Revisar el mensaje de error.
- Cambiar la ruta, el rango de líneas o el método de lectura.
- Máximo tres intentos con estrategias diferentes.
- Si el bloqueo persiste, mostrar el error y detenerse.

## Comandos recomendados

| Necesidad | Comando |
|---|---|
| Leer archivo completo | `cat <ruta>` |
| Leer líneas N–M | `sed -n 'N,Mp' <ruta>` |
| Buscar patrón | `rg 'patrón' <ruta>` |
| Ver diff | `git diff <ruta>` |
| Listar directorio | `ls -la <ruta>` |
| Contar líneas | `wc -l <ruta>` |

## Excepciones

`read_files` está permitido cuando:
- El usuario lo solicita explícitamente.
- Se necesita leer múltiples archivos pequeños de forma concurrente
  y se conoce que las rutas son absolutas y accesibles.

---

## Rule 03 — Flujo Git por tarea


Aplica esta regla al recibir cada tarea, incluidas las tareas pequeñas,
documentales, de solo planificación y las que disparan un workflow específico.
La trazabilidad une **plan o issue → worktree dedicado y rama propia → PR**.
Si el encargo limita una acción, registra el estado real y el siguiente paso
en el plan o issue. Para tareas con cambios, el cierre normal incluye commit, push y PR.
La aprobación, la integración y las operaciones en producción son pasos
separados.

## 1. Identificar la tarea y abrir o retomar su worktree

Empieza con estas comprobaciones de lectura:

```bash
git rev-parse --show-toplevel
git rev-parse --show-prefix
git worktree list
git status --short --branch
```

Antes de interpretar las reglas del repositorio o evaluar la elegibilidad de
un PR, ejecuta `git fetch origin main`. Si las reglas del checkout difieren de
`origin/main`, utiliza la versión de `origin/main` para la evaluación y
registra la diferencia. Esta actualización de referencias no modifica el
checkout ni autoriza sincronizarlo; evita aplicar una gobernanza local obsoleta.

El worktree dedicado es obligatorio para cualquier escritura, generación de
artefactos, staging o commit. El checkout principal solo se usa para
consultas de lectura, operaciones GitHub sin edición local, merges remotos que
no requieran reconciliación y sincronización segura de `main`. Nunca edites ni
hagas commits directamente en `main`. Si un PR requiere resolver conflictos,
utiliza su worktree existente o crea uno para esa rama; esa intervención forma
parte de la implementación de integración.

1. Identifica el plan o issue existente. Si falta, define la ruta del plan
   breve según la [regla 05](05-implementation-plans.md).
2. Para una tarea nueva, ejecuta `git fetch origin main` y crea la rama y el
   worktree desde `origin/main` actualizado, salvo que exista otra base acordada.
   El worktree se crea fuera del checkout actual. Desde la raíz Git:

   ```bash
   git worktree add -b ops/ct618-swap ../mailerblend-platform-infra-ct618-swap origin/main
   ```

3. Para una tarea en curso, reutiliza su worktree y rama. Revisa el estado
   local, la referencia de seguimiento y el PR existente antes de actuar:

   ```bash
   gh pr list --head <rama> --state all --json number,state,url
   ```

   Distingue una lista vacía de un fallo de consulta.
   Un PR integrado cierra esa rama de trabajo. Si queda trabajo con otro alcance,
   abre una tarea con rama y worktree nuevos desde la base actualizada.
   Conserva las ramas anteriores para trazabilidad y cualquier trabajo pendiente.
   La limpieza de ramas y la reescritura de historia requieren un encargo
   específico.
4. **Antes de escribir, mover, borrar, preparar artefactos, hacer staging o
   ejecutar un paso del workflow que cambie el entorno**, comprueba la ruta con
   `git rev-parse --show-toplevel` y la rama con `git branch --show-current`.
   Si no coinciden con la tarea, corrige el directorio de trabajo primero.
   En Proxmox, continúa desde `terraform/proxmox/` dentro del worktree dedicado.
   Copia allí los archivos de entrada que el usuario dejó en otro checkout y
   conserva el origen. Si existe una dependencia de otra rama, regístrala y
   acuerda la base antes de incorporarla. Identifica el PR previo y el orden
   de integración en el plan o issue y en el PR dependiente. Tras integrarse
   el PR previo, actualiza la base acordada y vuelve a validar el diff y el PR
   dependiente antes de entregarlo. Si avanza la base de cualquier PR que
   estés gestionando, vuelve a consultar su estado antes de declararlo listo.

## 2. Registrar alcance, evidencia y estado

Antes de implementar, usa un plan versionado o un issue que identifique la tarea
y contenga el alcance, los criterios y verificaciones, la rama, la ubicación
relativa del worktree, la referencia base y el siguiente paso. Un plan breve
basta para tareas pequeñas. Si el issue ya contiene estos datos, úsalo como
referencia principal. Registra las ampliaciones antes de ejecutarlas. Captura el SHA de inicio
de cada ronda antes de editar, según la [regla 10](10-review-diff-artifact.md).

En un encargo de solo planificación, el cambio del PR es el plan y, cuando
corresponda, el seguimiento asociado. Marca el plan como propuesto hasta
que el propietario apruebe su ejecución.

## 3. Validar, publicar y enlazar

Aplica el [cierre de la regla 06](06-task-commit-closeout.md) desde el
worktree dedicado. Peticiones breves como «haz commit», «haz push» o
«crea el PR» activan el cierre completo de la tarea. Un límite explícito,
como «solo commit local», deja la publicación pendiente.

El cierre de una tarea con cambios exige un PR abierto y listo para revisión
cuya rama de origen corresponda al worktree y cuyo último commit sea el que
se acaba de verificar. Reutiliza el PR abierto de la tarea. Enlaza el plan
o issue en el PR y registra la URL del PR en la referencia de la tarea. Si
el enlace se incorpora en un commit posterior, publícalo y comprueba de
nuevo el SHA del PR.

El primer dato del mensaje de cierre es el **enlace al PR**. Si falta el
PR, la publicación falla o queda un conflicto, comunica **entrega pendiente**
con el motivo y el siguiente paso. Las consultas de solo lectura se
reportan como diagnóstico. Un encargo de solo planificación que modifica
un documento versionado sí sigue el cierre con PR.

## 4. Revisar e integrar

Consulta el estado con:

```bash
gh pr view <número-o-rama> --json state,reviewDecision,isDraft,mergeStateStatus,headRefOid,url
gh pr checks <número-o-rama> --required
```

- **Abierto o en borrador**. Reúne revisión independiente, verificaciones y
  autorización de integración según la [regla 06](06-task-commit-closeout.md).
- **Cambios solicitados o revisión bloqueada**. Atiende los hallazgos y
  vuelve a revisar el SHA resultante antes de integrar.
- **Elegible**. El propietario o su agente autorizado integra el SHA
  revisado sujeto a todos los controles de GitHub aplicables.
- **Integrado**. Registra el cierre con el PR y el commit de integración. Si se solicita actualizar `main`, inspecciona primero su estado, preserva
  cambios ajenos y verifica el resultado contra `origin/main`.

Conserva el worktree mientras haya cambios pendientes o trabajo por retomar.
Comprueba su estado y el de la rama antes de retirarlo.

---

## Rule 04 — Test/command loop prevention — output is authoritative, not PIDs


Concrete failure mode this rule exists to prevent: Cline ran a test suite,
the captured output showed a complete successful summary, yet the agent kept
executing `sleep N; pgrep -f <test-runner> ...; grep ... test.log` cycles
because `pgrep` still matched a residual worker — until the identical-call
loop protection aborted the task.

This rule extends the general anti-loop policy in
`.clinerules/01-reasoning.md` §3 (max attempts, no repeated identical
calls, background-process status checked at most twice) with
test-specific rules. It applies to any test/build/lint command in this repo:
Python unittest (`python -m pytest`, `python3 -m unittest`), `python3 scripts/*.py`,
`promtool`, `tftest`, `make test-*`, not just Vitest.

## 1. Never poll indefinitely

MUST NOT repeatedly execute the same or substantially equivalent
command to determine whether a test run has finished. Combinations of
`sleep`, `pgrep`, `ps`, `grep ...test.log`, `tail` must never become an
unbounded polling loop.

## 2. Maximum polling attempts

If polling is genuinely necessary:

- Maximum 2 follow-up polling attempts.
- Never issue the same `run_commands` invocation more than twice.
- After the second inconclusive attempt, STOP polling and inspect the
  existing test output/log instead.
- Do not increase `sleep` and retry indefinitely.

## 3. Test output is authoritative (Python unittest/pytest)

When the captured output contains a complete successful summary such as:

    OK (N tests passed)
    or
    Ran N tests in Xs
    OK

with no failed test files/tests, the suite IS successfully completed.
Do NOT keep waiting merely because `pgrep -f python` still returns a
PID. The final test summary always takes precedence over
residual-process detection.

## 4. Detect completion from the log

When a test was launched with output redirected/tee'd to a log, inspect
that log — do not repeatedly check the process. If the log contains a
final summary showing all files/tests passed, report the suite as
complete and continue the task. Do not require the parent shell or
every child process to disappear before proceeding.

## 5. Bound long-running test commands

Whenever practical, run test commands with an explicit timeout
appropriate for the suite (e.g. `timeout <reasonable-duration>
<test-command>` or another bounded mechanism) instead of custom
indefinite polling. The timeout must be generous enough for the known
suite and must not be used to hide real slow-test problems.

## 6. Residual processes are a separate concern from test results

If all tests passed but a process remains:

1. Mark the test result as successful — first, always.
2. Determine whether the remaining PID belongs to the command Cline
   launched (correlate with the actual PID/process tree, not a name
   match).
3. If cleanup is needed, terminate only the known stale process tree.
4. Never convert a successful test run into a polling loop.
5. NEVER use broad destructive commands (e.g. killing every Python
   process). Note: leftover `python3` workers from test scripts are a known,
   expected phenomenon on this machine.

## 7. `pgrep -f` false positives

Never treat `pgrep -f python` or `pgrep -f pytest` alone as proof the suite
is still running. It may match child workers, stale processes, wrapper
commands, another test instance, or any command line containing the
string "python". If process inspection is required, correlate the PID
with the process Cline actually started.

## 8. Each command must provide materially new information

Before issuing another status-check command, ask: "Will this command
provide materially new information compared with the previous call?"
If not, do not execute it. A repeated `RUNNING` plus an unchanged,
already-complete test summary is NOT new information.

## 9. Loop escape condition

If about to run the same status command for a third time: STOP. Do not
call it. Instead: inspect the last output, determine success/failure
from the available evidence, report any ambiguity, and continue with
the next task step when the suite is demonstrably complete.

## 10. Successful suite — required internal response

On seeing e.g. `OK (N tests passed)` / `Ran N tests in Xs OK`, respond
internally:

    The test suite has completed successfully: N tests passed.
    A residual Python PID does not invalidate the completed test result.
    Stop polling and continue with the next task step.

and MUST NOT execute another `sleep + pgrep + grep` cycle.

## 11. Never trust a stale/shared test log

A successful test summary is authoritative ONLY when the log/output
is known to belong to the current test invocation.

- Prefer a unique log file per run, e.g. `/tmp/test-<unique-id>.log`.
- Or truncate/create the log immediately before starting the command
  (`> /tmp/test.log` in the same invocation that launches the test).
- Never infer that the current suite passed solely from a successful
  summary left in a log by a previous run.
- If in doubt about log provenance (shared filename, unknown mtime,
  not truncated by this run), re-run the suite with a fresh unique log
  — do not poll the ambiguous log.

## 12. Prefer the actual exit status when available

If Cline launched the test in the foreground and receives its exit
code, the exit code governs:

- exit code 0 + successful summary = PASS. Continue immediately — no
  polling, no pgrep.
- non-zero exit code = inspect and report the failure, even if some
  tests passed.
- timeout exit codes (e.g. 124 from GNU `timeout`) = treat as
  timeout/inconclusive, NOT success — unless the current-run output
  contains a definitive completed result (per §3, with §11 provenance)
  and the remaining process is proven residual (per §6/§7).

For background execution, correlate the test with the PID/process
Cline actually launched rather than relying on `pgrep -f`.

## Worked example

Command output:

    RUNNING
    OK (42 tests passed)

Correct decision: `TESTS COMPLETE — STOP POLLING — CONTINUE TASK`.
The `RUNNING` line comes from a `pgrep -f python` match, which per §7
is not evidence the suite is running; the summary per §3 is
authoritative (assuming §11 log provenance holds — e.g. the log was
truncated or uniquely created for this run).

---

## Rule 05 — Implementation plans: ubicación y naming en repositorio de infraestructura


## Regla principal

Cada vez que una tarea requiera crear un **implementation plan** (plan de
implementación aprobado o propuesto, sea generado por el agente o por el
usuario), ese plan DEBE vivir en:

```text
docs/roadmap/planes/
```

Nunca en la raíz del repo, nunca en `reasoning-content/`, nunca suelto junto
al código (`terraform/`, `scripts/`, `tests/`), nunca como archivo
temporal "que luego se mueve".

Los planes de ejecución, propuestas, contratos y preparaciones de
despliegue se almacenan en `docs/roadmap/planes/` junto al roadmap, el estado actual y las decisiones. El estado de la
infraestructura se registra en el roadmap y CURRENT-STATUS.md.

## Naming obligatorio

El nombre del archivo debe identificar la feature/dominio/CT sin necesidad
de abrirlo. Formato `UPPER-KEBAB-CASE` con sufijo descriptivo:

```text
docs/roadmap/planes/CLINE-LXC-SSH-PLAN.md
docs/roadmap/planes/CT618-SWAP-INCREASE.md
docs/roadmap/planes/PHASE7-D091-CHATTERBOX-CHUNKING-IMPL.md
```

Prohibidos los nombres genéricos:

```text
implementation_plan.md            ❌ (¿de qué?)
plan.md                           ❌
new_plan.md                       ❌
temp.md                           ❌
```

Reglas de naming:

1. Incluir el CT o servicio (`CT624-`, `CRM-`, `JOURNAL-`, `PHASE6-`)
cuando el nombre no sea obvio por sí solo.
2. Incluir la versión (`-V1`, `-V2`) solo cuando existan o existieron
versiones anteriores del mismo plan.
3. Usar sufijos descriptivos: `EXECUTION.md`, `PROPOSAL.md`, `PLAN.md`,
`RECOVERY.md`, `CONTRACT.md`, `PREPARATION.md`.
4. Mantener coherencia dentro de un mismo tipo de documento.

## Un plan por feature (evitar duplicados y conflictos de nombre)

- Antes de crear un plan nuevo, comprobar si ya existe uno para la misma
  feature/CT en `docs/roadmap/planes/` (y en decisiones relacionadas).
- Un plan aprobado es un **documento vivo**: se edita en el mismo archivo,
  actualizando su contenido, no se crea un archivo paralelo.
- Solo si un plan sufre un rediseño total se crea `*-V2-*.md`, dejando
  escrito en el nuevo (y en el viejo) cuál reemplaza a cuál.

## No se borran como efecto lateral

Los planes —incluso ya implementados— son el design rationale de record.
No se eliminan, mueven ni renombran como efecto lateral de tareas de
limpieza, refactors o triage. Solo se tocan si la tarea lo pide
explícitamente o con confirmación del usuario.

## Relación con otros documentos

- `docs/roadmap/ROADMAP.md` — visión general de fases.
- `docs/roadmap/CURRENT-STATUS.md` — estado actualizado del rollout.
- `docs/roadmap/DECISIONS.md` — decisiones técnicas aprobadas.
- `docs/runbooks/` — procedimientos operativos (documentación de proceso,
  no planes de implementación).
- `docs/plans/` — no existe en este repo; no crearlo.

## Worktree y plan de la tarea

Antes de guardar un plan, abre o retoma el worktree y la rama de la tarea
según `03-git-workflow.md`. Crea el plan en ese worktree, en la ruta que
define esta regla, y registra en él la rama, el worktree y la base de la
tarea. Un issue con el alcance y las comprobaciones puede sustituir al
plan versionado según la [regla 03](03-git-workflow.md).

Al retomar la tarea, reutiliza el mismo plan. Antes de cerrarla, actualízalo
con lo ejecutado, las validaciones y los pendientes. Para el cierre y los
commits locales, aplica `06-task-commit-closeout.md`.

## Contenido mínimo del plan aprobado

Un plan aprobado debe incluir, como mínimo:

- **Alcance.** Qué se va a cambiar y qué se excluye.
- **Criterios de aceptación verificables.** Cada criterio debe ser
  comprobable con una prueba o verificación concreta.
- **Pruebas requeridas.** Qué pruebas se ejecutarán y qué resultado se
  considera aceptable.
- **Ruta y versión del plan.** La ruta relativa al repositorio y la versión
  del documento que se aprobó.

Enlaza en el PR el issue o la ruta y revisión del plan. Registra la URL
del PR en la referencia de la tarea. El plan
puede actualizarse con resultados y evidencias después de la implementación.

## Desviaciones

Si durante la implementación cambia el alcance o un criterio de aceptación,
registra la desviación en el plan y obtén aprobación antes de darla por
válida. Sin aprobación explícita, la desviación no se considera válida.

## Tareas de solo planificación

Si el encargo es solo planificar, la entrega sigue siendo el documento del
plan y la implementación queda pendiente. El plan debe marcarse como
"propuesto" hasta que el usuario lo apruebe.

---

## Rule 06 — Cierre de tarea: commits, PR y revisión


## Implementación

1. Confirma el worktree y la rama con la [regla 03](03-git-workflow.md).
2. Compara el alcance del plan o issue con el diff contra la base. Verifica
   los criterios y registra resultados, desviaciones aprobadas y pendientes
   en la referencia de la tarea.
3. Prepara solo los archivos de la tarea. Revisa `git diff --cached` y ejecuta
   `git diff --cached --check`. Comprueba también el diff completo contra la
   base para detectar cambios ajenos introducidos por la historia de la rama.
4. Crea commits descriptivos con los archivos concretos. Si el alcance
   tiene un límite explícito, registra el paso pendiente.
5. Publica la rama del worktree con `git push -u origin HEAD`. Si ya tiene
   un PR abierto, actualízalo. Si falta, créalo indicando explícitamente
   base y rama con `gh pr create --base <base> --head <rama>`. Incluye
   el enlace al plan o issue, el resumen, las pruebas y las desviaciones
   aprobadas. Registra la URL del PR en la referencia de la tarea.
6. Genera y comprueba el [diff diferencial](10-review-diff-artifact.md)
   después del último commit de la ronda. Verifica el resultado final
   después del último push:

   ```bash
   git status --short --branch
   git log -1 --format=%H
   gh pr view <rama> --json url,state,isDraft,headRefName,headRefOid,baseRefName,mergeable,mergeStateStatus
   gh pr checks <rama>
   ```

   Confirma que el PR está abierto y listo para revisión, que corresponde
   a la rama y base esperadas, que `headRefOid` coincide con `HEAD` y que
   GitHub indica `MERGEABLE`. Si GitHub todavía calcula la integrabilidad,
   indica que está pendiente. Revisa el estado local y cualquier cambio
   propio que falte subir. Reporta los checks como aprobados, pendientes,
   fallidos o ausentes según GitHub. Registra la ausencia de checks como
   tal. Usa las etiquetas del repositorio que correspondan a la tarea. Reutiliza
   la evidencia válida del mismo estado según la [regla 01](01-reasoning.md)
   y pasa al mensaje final cuando el cierre esté resuelto.
7. Empieza el mensaje final con **PR: [#número](URL)**. A continuación
   indica rama, ruta del worktree, plan o issue, SHA, estado de los checks
   y datos del artefacto diferencial.
   Si falta el PR o el diff, el SHA no coincide o existe un bloqueo de entrega,
   indica **entrega pendiente** con la causa. Si la integración está
   autorizada, aplica el procedimiento siguiente. Conserva el PR sin
   integrar mientras falten requisitos.

## Revisión independiente e integración

### Mecanismos

- **A · Revisión nativa.** Una identidad GitHub autorizada e independiente
  de la implementación inspecciona el cambio y registra su revisión por
  el mecanismo nativo. Vincula el informe y el SHA examinados al PR.
- **B · Revisión técnica asistida por IA.** Una sesión separada que no haya
  implementado el cambio inspecciona directamente el diff completo, el
  issue, el historial y las pruebas. La sesión produce su propio informe.
  Regístralo como comentario de revisión técnica IA en el PR. Su veredicto
  es evidencia técnica y carece del carácter de un APPROVE nativo humano.

Una sesión no es independiente respecto de un PR cuando ha creado o
modificado commits de su rama, resuelto conflictos, actualizado su base,
regenerado contenido versionado o aplicado remediaciones. La resolución de
conflictos forma parte de la implementación de integración, aunque sea
documental o conservadora. La misma sesión puede validar el resultado y
publicar una autorrevisión, pero debe marcar la revisión independiente como
BLOCKED y solicitar una sesión separada para el SHA resultante.

Una actualización mecánica sin conflictos ni decisiones del agente puede
registrarse como operación de integración. Cualquier conflicto, cambio manual
o contenido regenerado invalida la independencia para ese SHA. No se puede
reclamar independencia basándose únicamente en que la intervención fue
pequeña, documental, mecánica o sin hallazgos.

Si falta una sesión realmente independiente, el PR queda BLOCKED para
integración. Una aceptación exacta del propietario no sustituye la revisión
independiente ni convierte una autorrevisión en revisión independiente.

Utiliza la [plantilla de informe](../docs/runbooks/INDEPENDENT-REVIEW-TEMPLATE.md)
en ambos mecanismos. El veredicto se vincula al SHA exacto y registra
la base examinada. Cualquier cambio de contenido invalida el resultado
anterior. Si cambia la base, vuelve a comprobar el diff y solicita nueva
revisión cuando cambie el contenido revisado o su contexto de validación.
Hallazgos CRITICAL o HIGH abiertos impiden integrar. Los demás requieren
resolución o aceptación explícita registrada con seguimiento.

### Riesgo y controles

| Riesgo | Ejemplos | Controles adicionales |
|---|---|---|
| Bajo | Documentación, diagramas, notas no ejecutables, seguimiento | Alcance, enlaces, evidencias, secretos y calidad documental. |
| Estándar | Código, tests, CI/CD, configuración no productiva y laboratorios sintéticos | Pruebas automatizadas relevantes, seguridad y reversión. |
| Alto | Identidad, autorización, secretos, migraciones, Terraform productivo, firewall, DNS, proxy, backups productivos, operaciones destructivas o cambios de gobernanza | Revisión reforzada, evaluación de riesgo, criterios verificables y reversión aprobada. |

Aplica el nivel más alto pertinente. Cambios documentales que alteran
controles se evalúan por el efecto de la política. Se mantienen los
controles específicos de proyectos, servicios e IaC.

Para riesgo alto, el informe debe verificar el impacto y los límites de
autorización, revisar los escenarios de fallo y abuso relevantes, enlazar
evidencia de los criterios de aceptación y comprobar que la reversión
tiene disparadores, responsable y medios de recuperación aprobados.
Si un control no aplica, justifícalo en el informe. Para cambios de
gobernanza, verifica también la política de adopción de la rama base
y el efecto sobre los controles y permisos. Registra una aceptación
explícita del propietario para integrar el SHA de riesgo alto tras la
revisión reforzada, con los riesgos residuales y condiciones. La
delegación genérica no cubre esa aceptación. El propietario puede
exigir revisión nativa para el caso concreto.

Cuando un PR de riesgo alto tenga conflictos, informa una sola vez del flujo
completo: reconciliación → validación → revisión independiente → solicitud de
aceptación del SHA final → merge. No solicites autorización antes de conocer
el SHA final ni la repitas si ya existe una aceptación válida para ese SHA y
sus condiciones no han cambiado.

### Integración autorizada

1. Comprueba referencia de tarea, informe APPROVED y SHA vigente, hallazgos
   resueltos, checks exigibles y reglas efectivas de GitHub para la base.
   Si GitHub exige revisión nativa o un check, el modelo B no lo sustituye.
   Registra ausencia de checks como tal. Queda prohibido el bypass de
   administración o debilitar protecciones para integrar.
2. Registra la autorización del propietario para el PR o la delegación
   previa, explícita y acotada. Identifica alcance, condiciones y límites.
   El agente autorizado puede integrar dentro de ese alcance. La fusión
   no autoriza aplicar IaC, desplegar, migrar, rotar secretos ni destruir
   recursos: cada ejecución productiva requiere permiso específico.
3. Usa un método habilitado sin bypass, ligado al SHA revisado. Comprueba
   después el estado MERGED, el SHA de integración y su presencia en
   origin/main sincronizado. Registra el resultado en el plan o issue.
4. Si falta revisión independiente, autorización, seguridad, pruebas
   obligatorias o permisos efectivos, registra el bloqueo concreto. Una
   reforma de esta regla se revisa y adopta con la versión vigente en la
   rama base; su texto propuesto no habilita su propia integración.

---

## Rule 07 — Ruteo de workflows: keywords de swap de LXC


## Regla principal

Cuando la petición del usuario coincida con los disparadores de un workflow
de `.clinerules/workflows/`, **leer ese workflow y seguirlo** en lugar de
improvisar. El workflow referencia el runbook correspondiente; no duplicar
pasos.

## Mapa keyword → workflow

| Disparador (español) | Workflow | Runbook |
|---|---|---|
| "aumentar swap de <service>", "subir swap CT<id>" | `.clinerules/workflows/lxc-swap.md` | `docs/runbooks/LXC-SWAP-INCREASE.md` |
| "swap alert <service>", "alerta de swap <service>" | `.clinerules/workflows/lxc-swap.md` | `docs/runbooks/LXC-SWAP-INCREASE.md` |
| "aumentar swap", "swap increase" | `.clinerules/workflows/lxc-swap.md` | `docs/runbooks/LXC-SWAP-INCREASE.md` |

## Reglas

1. Antes de ejecutar, leer el workflow y las secciones 1–4 del runbook.
2. **STOP obligatorio** antes de `terraform apply`: confirmación explícita del
   usuario. Nunca aplicar sin ella.
3. **STOP** si `next-swap-step.py` devuelve `AT_MAX` o `BLOCKED`, o si el plan
   muestra cualquier cambio que no sea el `swap` del CT objetivo.
4. SSH al CT **solo lectura**; SSH estricto
   (`UserKnownHostsFile=$HOME/.ssh/known_hosts`, `StrictHostKeyChecking=yes`,
   `BatchMode=yes`).
5. Solo `terraform apply -parallelism=1 -target=proxmox_virtual_environment_container.svc["<service>"]`.
   Nunca `apply` general ni `make deploy-all`.
6. El swap se aplica en caliente; no reiniciar el CT.
7. Si falta `<service>`/`<CT>` o el objetivo es ambiguo, preguntar antes de
   ejecutar.
8. El cierre Git sigue las reglas 03 y 06, dentro del alcance autorizado.

### Ejemplos de invocación

- "aumentar swap de infra-webui" → dispara `lxc-swap.md` → CT 631.
- "swap alert CT627" → `lxc-swap.md` → resolver servicio por vmid 627.
- "subir swap CT631" → `lxc-swap.md` → diagnóstico + cálculo + plan + STOP.

---

## Rule 08 — Principio IaC-only: ningún cambio manual en producción


## Regla principal

Este repositorio gestiona 17 contenedores LXC en Proxmox mediante Terraform.
**Todos los cambios de infraestructura deben ser declarativos y versionados.**

Nunca ejecutes comandos interactivos o imperativos en producción.
Si algo requiere un comando manual, primero pregúntate: ¿puedo escribirlo
como un bloque Terraform o como un script versionado en `scripts/`?

## Higiene de disco y retención

Para toda automatización de despliegue en Proxmox, aplica el
[estándar de higiene de disco](../../docs/runbooks/PROXMOX-DISK-HYGIENE.md).
Usa retención con referencias y verificación de salud, una caché de
Terraform compartida fuera de releases y presupuestos de temporales y logs.
Conserva las releases activas y referenciadas, los datos persistentes y
los volúmenes. Prohíbe el prune indiscriminado.

## Prohibido

- **`pct shell`** — nunca entres en un CT de producción.
- **`ssh <service>`** — nunca ejecutes comandos en un CT de producción.
- **`docker exec` / `docker compose exec`** — no ejecutes comandos dentro
  de contenedores en producción.
- **`vim` / `nano` / `ed`** — nunca edites archivos en producción.
- **`systemctl restart/stop/start`** — nunca reinicies servicios manualmente.
- **`pct setcfg` / `pct exec`** — nunca modifiques configuración
  directamente (solo lectura está permitido, ver excepción).
- **`qm/ pct set` imperativo** — nunca cambies configuración sin pasar
  por Terraform.

## Obligatorio

- **Terraform declarativo**: todos los cambios de infraestructura deben
  escribirse como bloques Terraform en `terraform/`.
- **Scripts versionados**: cualquier automatización debe vivir en
  `scripts/` y ser ejecutable sin interacción humana.
- **`terraform plan` antes de `apply`**: siempre verifica el diff antes
  de aplicar cambios.
- **`-parallelism=1 -target=`** para intervenciones acotadas:
  ```
  terraform apply -parallelism=1 -target=proxmox_virtual_environment_container.svc["<service>"]
  ```
- **Idempotencia**: una segunda aplicación sin cambios no debe recrear
  ni recargar servicios innecesariamente.

## Excepción: diagnóstico de lectura

Está permitido ejecutar comandos de **solo lectura** para diagnóstico:

- `pct exec <ct> -- cat /path/to/file` — leer archivos.
- `ssh -o StrictHostKeyChecking=yes -o UserKnownHostsFile=$HOME/.ssh/known_hosts -o BatchMode=yes <service> "cat /path/to/file"` — leer archivos.
- `pct exec <ct> -- uname -a` — verificar estado.

**Reglas del diagnóstico de lectura:**

1. Nunca modifiques nada.
2. Usa siempre SSH estricto: `StrictHostKeyChecking=yes`,
   `UserKnownHostsFile=$HOME/.ssh/known_hosts`, `BatchMode=yes`.
3. No almacenes outputs sensibles en logs o archivos temporales.
4. Si el diagnóstico revela un problema que requiere cambio, documenta
   el cambio necesario y propón el bloque Terraform correspondiente.

## Ejemplos

### Correcto: cambiar memoria de un CT

```bash
# 1. Editar el bloque en terraform/
# 2. Verificar el plan
terraform plan -target=proxmox_virtual_environment_container.svc["<service>"]
# 3. Aplicar
terraform apply -parallelism=1 -target=proxmox_virtual_environment_container.svc["<service>"]
```

### Incorrecto: cambiar memoria manualmente

```bash
# NUNCA:
pct set 624 -memory 8192
# O:
ssh CT624 "fallocate -l 8G /swapfile && swapon /swapfile"
```

### Correcto: diagnóstico de lectura

```bash
# Leer memoria usada en CT624:
pct exec 624 -- free -m
# Verificar configuración actual:
terraform state show proxmox_virtual_environment_container.svc["<service>"]
```

### Incorrecto: diagnóstico que modifica

```bash
# NUNCA:
pct exec 624 -- touch /tmp/.debug
pct exec 624 -- apt update && apt upgrade -y
```

## Verificación post-cambio

Después de cualquier `terraform apply`:

1. Verifica que el estado Terraform coincide con la intención:
   ```
   terraform plan -target=proxmox_virtual_environment_container.svc["<service>"]
   # Debe mostrar "No changes. Your infrastructure matches the configuration."
   ```
2. Verifica que el servicio funciona correctamente (API, healthcheck, etc.).
3. No asumas que un `terraform apply` sin errores significa que el servicio
   está funcionando.

## Relación con otras reglas

- `01-reasoning.md` §6 — principio IaC-only general.
- `09-lxc-docs-workflow-routing.md` — workflow de documentación aplica
  el plan guardado, validado y autorizado según el runbook.
- `07-lxc-swap-workflow-routing.md` — workflow de swap usa
  `terraform apply -target=`.
- `04-test-command-loop-prevention.md` — las pruebas validan la IaC
  antes de desplegar.

---

## Rule 09 — Ruteo de workflows: keywords de documentación de LXC


## Regla principal

Cuando la petición del usuario coincida con los disparadores de un workflow
de `.clinerules/workflows/`, **leer ese workflow y seguirlo** en lugar de
improvisar. El workflow referencia el runbook correspondiente; no duplicar
pasos.

## Mapa keyword → workflow

| Disparador (español) | Workflow | Runbook |
|---|---|---|
| "documentar CT<id>", "documentar <service>" | `.clinerules/workflows/lxc-docs.md` | `docs/runbooks/LXC-DOCUMENTATION-PROCESS.md` |
| "crear ficha de <service>", "crear ficha CT<id>" | `.clinerules/workflows/lxc-docs.md` | `docs/runbooks/LXC-DOCUMENTATION-PROCESS.md` |
| "actualizar la ficha de <service>" | `.clinerules/workflows/lxc-docs.md` | `docs/runbooks/LXC-DOCUMENTATION-PROCESS.md` |
| "sincronizar Notes de <service>" | `.clinerules/workflows/lxc-docs.md` | `docs/runbooks/LXC-DOCUMENTATION-PROCESS.md` |

## Reglas

1. Antes de ejecutar, leer el workflow y las secciones 1–2 del runbook.
2. Documentar, crear o actualizar ficha y sincronizar Notes siguen §6 del
   runbook para sincronizar el CT automáticamente. «Solo documentación»
   termina con las validaciones locales.
3. Si el validador devuelve `BLOCKED`, reporta el motivo y detén la
   sincronización.
4. SSH al CT **solo lectura**; SSH estricto
   (`UserKnownHostsFile=$HOME/.ssh/known_hosts`, `StrictHostKeyChecking=yes`,
   `BatchMode=yes`).
5. Aplicar únicamente el binario acotado, validado y autorizado según §6 del runbook.
6. Deducir CREAR/ACTUALIZAR de la existencia de la ficha. Preguntar si
   falta la identidad o hay más de una coincidencia.

### Ejemplos de invocación

- "documentar CT621" → dispara `lxc-docs.md` → elegir modo según existencia de la ficha.
- "actualizar la ficha de infra-pulpo" → MODO ACTUALIZAR.
- "sincronizar Notes de infra-excraper" → seguir §6 del runbook.

---

## Rule 10 — Diff diferencial de revisión


Cada tarea con cambios entrega un archivo `.diff` local junto con su PR.
La implementación inicial y cada ronda de correcciones tienen su propio
artefacto, aunque todas las rondas se publiquen en el mismo PR.

## 1. Registrar el punto de partida

Desde el worktree dedicado, antes de editar y tras cualquier sincronización
acordada, captura el SHA con `git rev-parse HEAD`. Regístralo en el plan o
issue con el alcance de la ronda. Usa `implementation` para la entrega
inicial y `review-01`, `review-02` y sucesivos para el feedback. Agrupa en
una ronda las correcciones solicitadas juntas.

En una corrección, comprueba el SHA del PR sobre el que llegó el feedback.
Si hay commits propios pendientes de una ronda anterior, aclara el alcance
antes de elegir la base. Conserva el SHA registrado si retomas una ronda
interrumpida. Si se actualiza la base Git, verifica que el intervalo elegido
siga aislando los cambios de la ronda.

## 2. Generar y comprobar el artefacto

Después del último commit de la ronda, incluidos los cambios de trazabilidad,
ejecuta desde el módulo Proxmox dentro del worktree:

```bash
git status --short
round_head=$(git rev-parse HEAD)
git diff --stat "$review_base" "$round_head"
git diff --name-status "$review_base" "$round_head"
git diff --check "$review_base" "$round_head"
```

`review_base` es el SHA registrado antes de editar. Comprueba que el
intervalo contiene los archivos de la ronda, incluidos los nuevos, y que
cada cambio pertenece al alcance. Revisa también el contenido del parche
antes de compartirlo para detectar secretos o datos privados. Si aparecen
cambios heredados, ajenos o artefactos anteriores, corrige el intervalo o
resuelve el alcance antes de entregar.

Guarda el artefacto en `reasoning-content/Diff/`, con el nombre
`MM-DD-YYYY_HH-MM-SS_diff_<tarea>_<ronda>.diff` y hora de Europe/Madrid.
Usa una ruta nueva para conservar los archivos ya entregados:

```bash
mkdir -p reasoning-content/Diff
review_stamp=$(TZ=Europe/Madrid date +%m-%d-%Y_%H-%M-%S)
review_path="reasoning-content/Diff/${review_stamp}_diff_${task_slug}_${review_round}.diff"
( set -C; git diff --no-ext-diff --no-textconv --binary "$review_base" "$round_head" > "$review_path" )
wc -l < "$review_path"
git status --short
```

Asigna `task_slug` y `review_round` antes de ejecutar el bloque. Mantén
el artefacto fuera del staging y de los commits salvo petición expresa.
El diff completo contra la base del PR se exporta solo si se solicita,
como un archivo adicional con sufijo `_FULL.diff`. Si se pide un ZIP o
export para revisión, incluye el diferencial de la ronda.

## 3. Excepción sin commit

Si el encargo impide hacer commit, conserva el mismo baseline y limita
el diff de trabajo a los archivos de la ronda. Revisa los cambios ajenos y
los archivos nuevos. Un diff del árbol de trabajo omite archivos untracked.
Incluye y verifica su contenido por separado o indica que el artefacto sigue
incompleto. Identifica la entrega como pendiente, con cambios sin commit.

## 4. Informe de revisión

Aplica la [regla 06](06-task-commit-closeout.md). Tras el enlace al PR,
indica la ronda, los SHA inicial y final, la ruta del `.diff`, el número
de archivos y líneas y el resultado de verificar el alcance. Para cambios
sin commit, identifica el extremo final como árbol de trabajo. El SHA final
de una entrega publicada debe coincidir con el SHA del PR verificado.

---

## Rule 11 — Creación y trazabilidad de issues


Aplica cuando se solicita registrar trabajo en GitHub o se identifica un
pendiente independiente. Rige para Codex, Cline y otros agentes. El vínculo
plan o issue → worktree → rama → PR se rige por [la regla 03](03-git-workflow.md).

## Flujo

1. Leer AGENTS, ROADMAP, CURRENT-STATUS y las decisiones o runbooks aplicables.
   Revisar inventario o evidencia suficiente para distinguir una observación
   de una propuesta. Verificar el repositorio remoto antes de publicar.
2. Buscar por servicio, VMID y términos del síntoma o capacidad con
   `gh issue list --state all --search "<términos>"`. Reutilizar y enlazar
   un issue abierto que ya cubra el trabajo. Si se cerró con alcance distinto,
   enlazarlo y explicar la diferencia. Comentar o reabrir solo si se pidió.
3. Elegir tipo, prefijo y etiqueta existente. Especificar fase, dominio y
   prioridad en el cuerpo. Usar prioridad media salvo justificación.
   Dominios habituales: Proxmox/IaC, CRM, observabilidad, plataforma de
   conocimiento, correo, seguridad y recuperación, y documentación.
4. Crear con el formulario equivalente de GitHub si existe. Para CLI,
   preparar el Markdown con el esquema de abajo y pasarlo con
   `gh issue create --repo <org/repo> --title "<prefijo>: <título>" --body-file <archivo> --label <etiqueta>`.
   Consultar `gh label list` antes de aplicar etiquetas. Usar las etiquetas
   existentes. La creación de una taxonomía nueva es una tarea separada.
5. Verificar número, URL, título, etiquetas y estado mediante
   `gh issue view <N> --json number,url,title,labels,state`. Entregar los enlaces
   y dependencias reales. Crear un issue registra el trabajo. La ejecución
   conserva las autorizaciones y guardas del repositorio.

| Tipo | Prefijo | Etiqueta habitual |
|---|---|---|
| Incidencia | `fix:` | `bug` |
| Capacidad | `feat:` | `enhancement` |
| Operación o investigación | `chore:` | `enhancement` o `question` |
| Mejora técnica | `refactor:` | `enhancement` |
| Documentación | `docs:` | `documentation` |

Investigar vulnerabilidades y exposiciones sensibles por el canal privado
autorizado. Excluir secretos, dumps íntegros y datos privados de issues y PR.

## Plantilla de cuerpo

```markdown
## Resumen
<resultado que se busca>

## Contexto y evidencia
<estado actual, fase, VMID o servicios y enlaces verificados>
<si es incidencia, comportamiento esperado y reproducción segura>

## Alcance y límites
<cambios previstos, exclusiones y autorizaciones necesarias>

## Criterios de aceptación
- [ ] <resultado verificable>
- [ ] <pruebas, documentación y evidencia de producción si aplica>

## Clasificación y relaciones
- Tipo:
- Dominio:
- Prioridad:
- Estado inicial: TODO
- Relación: Depends on #N, Part of #N o Related to #N si aplica
```

Usar `Closes #N` en el PR que satisfaga todos los criterios. Para entregas
parciales, usar `Part of #N`; para contexto, `Related to #N`. La fusión de
documentación o código local no acredita despliegue ni aceptación en producción.

Un plan versionado sigue siendo válido para ajustes pequeños, urgentes o
de una ronda existente. Registrar trabajo futuro independiente en GitHub y
enlazarlo desde el roadmap cuando corresponda. ROADMAP, CURRENT-STATUS,
DECISIONS y los planes versionados conservan sus funciones.

---

## Rule 12 — Autorización expresa para recursos de AWS


## Regla principal

Está terminantemente prohibido crear, modificar o destruir recursos en AWS
sin la autorización expresa del propietario en el chat.

La prohibición afecta a cualquier vía, incluidos:

- `terraform apply` y `terraform destroy`;
- AWS CLI;
- SDKs de AWS;
- CloudFormation;
- CDK;
- scripts, programas o cualquier otra herramienta capaz de cambiar recursos
  de AWS.

## Acciones permitidas sin autorización

Se pueden ejecutar sin autorización previa:

- Lectura de código y configuración.
- `terraform plan`.
- `terraform validate`.
- `terraform fmt`.
- Comandos AWS estrictamente de solo lectura, como operaciones `describe`,
  `list` y `get`.

Que una herramienta esté permitida para lectura no autoriza a utilizarla para
crear, modificar o destruir recursos.

## Puerta obligatoria antes de cambiar AWS

Antes de cualquier acción que cree, modifique o destruya algo en AWS:

1. Explicar qué recurso se verá afectado, en qué cuenta y región, y el coste
   estimado si aplica. Si el coste no puede determinarse, indicarlo
   expresamente en lugar de inventarlo.
2. Detenerse y esperar a que el propietario responda explícitamente
   «autorizo» en el chat.

No se debe ejecutar la acción mientras no exista esa respuesta.

## Alcance de la autorización

Una autorización vale únicamente para la acción concreta descrita y
autorizada. No se extiende a acciones posteriores, otros recursos, otras
cuentas o regiones, ni a repeticiones o ampliaciones del cambio.

No se puede inferir autorización a partir de permisos concedidos para otra
tarea o para otro proveedor de infraestructura.

## Ante la duda

Si existe cualquier duda sobre si una acción puede crear, modificar o
destruir recursos en AWS, la acción se considera prohibida: no se ejecuta y
se pregunta primero al propietario.

---

## Rule 13 — CT637: entorno oficial compartido de desarrollo, integración y aceptación QA


## 1. Regla principal

CT637 (`infra-sistenovo-qa`) es el entorno oficial compartido de Quality
Assurance (QA) del homelab Proxmox y la referencia para validar aplicaciones,
servicios, integraciones y funcionalidades compatibles de este repositorio.
Su denominación funcional es **Official Shared QA Environment**.

No pertenece exclusivamente a Sistenovo ni a LinkedIn Stealth Sourcing (LSS).
Todo desarrollador, operador, revisor o agente autorizado debe conocer su
existencia y considerarlo cuando una tarea requiera componentes reales.
Antes de proponer otro entorno QA permanente, comprueba si CT637 ya ofrece las
capacidades necesarias o puede alojarlas con aislamiento. No crees entornos
duplicados sin justificación técnica y autorización expresa del propietario.

La entrada operativa oficial es [CT637 Shared QA](../docs/runbooks/CT637-SHARED-QA.md).
Conserva VMID 637, hostname, DNS, identidad Terraform, nombres de servicios y
proyectos Compose existentes: la denominación funcional no implica renombrarlos.

## 2. Usuarios y responsabilidades

Pueden utilizarlo, dentro de sus permisos y del alcance autorizado:

- El propietario y Product Owner.
- Desarrolladores autorizados.
- Operadores DevOps/SRE autorizados.
- Revisores técnicos independientes.
- Agentes IA autorizados, incluidos Codex y Cline.
- Runners de pruebas y CI/CD expresamente autorizados.

El propietario conserva la autoridad sobre cambios estructurales, incorporación
de proyectos, capacidad, seguridad y operaciones de riesgo elevado. Cada usuario
o agente debe identificar su proyecto, usar solo sus recursos asignados,
preservar los demás, evitar interferencias, registrar resultados y limpiar solo
sus recursos temporales. La disponibilidad del entorno no concede acceso
ilimitado al host, secretos o datos ajenos.

## 3. Arquitectura y capacidades

CT637 ejecuta componentes reales mediante Docker Compose. Según el proyecto,
puede proporcionar PostgreSQL, GoTrue/JWT, CRMAPI, frontends, n8n, Redis,
workers, gateways HTTP, APIs REST, Mailpit, proveedores externos simulados,
migraciones, integración, E2E, navegador y observabilidad.

La existencia de un componente no obliga a compartir instancia, credenciales o
datos. La infraestructura física es compartida; redes, volúmenes, bases, roles,
secretos, configuración, puertos y cargas de cada proyecto deben permanecer
aislados según su contrato. Consulta inventario y runbooks vigentes para
versiones, endpoints, capacidad y estado real. Una observación histórica no
sustituye la verificación del runtime cuando esta sea necesaria.

## 4. Proyectos existentes

| Ámbito | Proyecto Compose | Uso y protección |
|---|---|---|
| Sistenovo QA | `sistenovo-crm-qa` | QA persistente; base `sistenovo_qa` y volumen `sistenovo-crm-qa_qa_postgres` protegidos. Valida CRM, autenticación, formularios, leads, atribución, consentimiento, conversiones offline, Mailpit e integraciones. |
| LSS QA | `lss-integrated-qa` | QA integrado y aislado para CRM candidato, autenticación, leads, aprobaciones, workers, n8n, Redis, Knowledge Base, mocks y E2E. Usa bases, redes, volúmenes, credenciales y configuración propios. |
| LSS Migration Rehearsal | `lss-migration-rehearsal` | Ámbito desechable para migraciones y pruebas destructivas controladas de LSS; no autoriza reconstruir entornos persistentes. |
| Monitorización | `lxc-monitoring` | Observabilidad del CT; debe preservarse durante pruebas, despliegues y recuperación. |

LSS no usa la base estable de Sistenovo para migraciones, fixtures o pruebas
destructivas. El registro versionado de proyectos, responsables y recursos se
mantiene en el inventario y el runbook compartido. Nuevos proyectos solo se
incorporan mediante el procedimiento aditivo, documentado y autorizado de la
sección 10.

## 5. Cuándo utilizar CT637

Utiliza CT637 por defecto cuando la aceptación compatible requiera:

- Integración o E2E con componentes reales, cambios de comportamiento, esquema
  o migraciones, autenticación/autorización, APIs, frontend/backend, correo,
  workflows, workers, concurrencia, idempotencia, seguridad, navegador o
  aceptación final con runtime real.

Los tests locales, unitarios, CI y entornos desechables sirven para desarrollo,
diagnóstico y validación preliminar, pero no sustituyen una aceptación obligatoria
en CT637. No es obligatorio para documentación, formato, refactors sin cambio de
comportamiento suficientemente cubiertos, tests unitarios, validación estática,
builds o artefactos en CI.

No fuerces CT637 si la prueba es incompatible, compromete seguridad o requiere
recursos no disponibles. Justifica la alternativa y obtiene la autorización
correspondiente.

## 6. Componentes reales y proveedores simulados

Usa componentes internos reales cuando el comportamiento dependa de ellos:
PostgreSQL para transacciones/constraints/concurrencia, GoTrue para identidad,
CRMAPI para contratos/persistencia, n8n para orquestación, Mailpit para correo y
navegador real para aceptación frontend cuando proceda.

Se recomienda simular proveedores externos —Ads, Places, PageSpeed, correo,
Cal.com, enriquecimiento u otras APIs— cuando no se necesite interacción real.
Simular la dependencia externa no permite sustituir el componente interno que se
valida. No ejecutes llamadas externas, costes, comunicaciones o cambios en
terceros sin autorización específica.

## 7. Descubrimiento del entorno y acceso

Antes de pedir instrucciones o crear otro entorno, consulta en este orden:

1. [Inventario CT637](../inventory/services/infra-sistenovo-qa.yml).
2. [Runbook compartido](../docs/runbooks/CT637-SHARED-QA.md).
3. Documentación, README, runbooks y lifecycle del proyecto.
4. Accesos y gestión de secretos autorizados.
5. Estado actual de servicios y recursos.

Puntos de partida: [runtime Sistenovo](../services/infra-sistenovo-qa/runtime/README.md),
[su lifecycle](../services/infra-sistenovo-qa/runtime/lifecycle.sh),
[comprobaciones](../scripts/sistenovo-qa.py), [runtime LSS](../services/infra-sistenovo-qa/lss/README.md)
y [documentación LSS](../docs/projects/linkedin-stealth-sourcing/).

Usa los mecanismos existentes. No inventes direcciones, hostnames, credenciales,
rutas, puertos, contenedores, comandos ni procedimientos. Si la documentación
está desactualizada, contrástala con el estado real y registra la discrepancia.
Si aún así falta un acceso seguro, solicita solo la información necesaria.

## 8. Procedimiento estándar de utilización

Antes: identifica tarea/issue, proyecto y commit; determina pruebas/componentes;
consulta el runbook; verifica disponibilidad, versión desplegada, capacidad,
concurrencia, aislamiento y permisos; prepara fixtures sintéticas identificables.

Durante: usa el proyecto asignado, ejecuta solo el alcance autorizado, registra
resultados/desviaciones, evita interferencias y detén cualquier operación que
pueda comprometer el entorno compartido.

Después: registra evidencia, limpia solo recursos temporales propios mediante
el procedimiento establecido, verifica que los demás servicios siguen operativos
y vincula resultados e incidencias a la tarea o PR.

## 9. Autonomía de desarrolladores y agentes

Dentro de una tarea QA explícita, acotada y vigente, desarrolladores y agentes
autorizados pueden ejecutar sin confirmaciones redundantes las operaciones
rutinarias previstas: estado de su proyecto, health checks, logs autorizados,
integración/E2E, fixtures sintéticas propias, Mailpit, contratos API, consultas
de lectura y limpieza de datos sintéticos propios mediante procedimientos
establecidos.

Los despliegues candidatos, migraciones y otras modificaciones del runtime
requieren la autorización correspondiente a su alcance. Esta autonomía no amplía
permisos ni sustituye seguridad, revisión independiente, integración o despliegue.

Solicita autorización adicional si excede el alcance, existe riesgo para otros
proyectos, cambia infraestructura compartida, requiere secretos adicionales,
incluye operaciones destructivas no previstas, presenta riesgo material no
evaluado o lo exige otra regla.

## 10. Incorporación de nuevos proyectos

Para cualquier proyecto que necesite QA:

1. Evalúa primero CT637 y los componentes reutilizables con seguridad.
2. Estima recursos, diseña aislamiento y documenta dependencias/acceso.
3. Obtén autorización para su incorporación e implementa mediante código versionado.
4. Valida que los proyectos existentes no se afectan.
5. Registra proyecto, responsable, recursos, lifecycle y pruebas en inventario/runbooks.

Por defecto exige nombre Compose único, redes y volúmenes propios, bases/roles y
credenciales diferenciados cuando correspondan, autenticación apropiada, puertos
y rutas sin conflictos, health checks, despliegue/rollback, límites de recursos,
limpieza y responsable. No crees otro LXC permanente solo porque una aplicación
necesite integración. Si CT637 no es adecuado por seguridad, capacidad o
incompatibilidad, documenta la justificación antes de proponer la alternativa.

## 11. Concurrencia y capacidad

Antes de operaciones intensivas comprueba CPU, RAM, swap y almacenamiento,
otras pruebas/despliegues y los locks existentes. Coordina quienes compartan
proyecto y evita cargas pesadas incompatibles. Pruebas independientes pueden
ejecutarse en paralelo solo con aislamiento y capacidad demostrados.

Por defecto no ejecutes simultáneamente varios ensayos pesados de migración,
restauración, compilación o E2E. Prefiere CI para builds intensivos. No amplíes
recursos automáticamente: ante falta de capacidad registra métricas y solicita
autorización justificada.

## 12. Artefactos y despliegues candidatos

Toda aplicación QA debe ser trazable a commit SHA, versión, imagen/digest,
manifiesto, migraciones, configuración y build según corresponda. Prefiere
artefactos inmutables verificados en CI y los mecanismos privados de distribución
existentes. No recompiles innecesariamente en CT637 ni uses referencias mutables
cuando la aceptación requiera reproducibilidad.

Conserva artefactos de rollback. No sustituyas servicios estables de otro
proyecto para instalar un candidato. Un merge Git no autoriza despliegue.

## 13. Datos de prueba, privacidad y comunicaciones

Usa datos sintéticos por defecto. Las fixtures deben ser identificables,
pertenecer al proyecto, evitar colisiones, ser reproducibles cuando proceda y
permitir limpieza controlada. No copies datos reales de producción sin
autorización específica y controles de minimización, privacidad y seguridad.

No imprimas secretos en logs, capturas, evidencias, commits, PR o configuración
pública. Todo correo de pruebas debe ir exclusivamente a Mailpit o al mecanismo
sintético autorizado del proyecto; nunca envíes correo real ordinario. No actives
campañas, conversiones reales, invitaciones, mensajes comerciales u otras
acciones externas como efecto secundario.

## 14. Protección del entorno compartido

No uses operaciones globales/destructivas como QA ordinaria. En particular:

- No `docker system prune`, ni borrado de redes/volúmenes ajenos.
- No Compose `down` sin proyecto explícito ni `down -v` en persistentes sin permiso.
- No reinicies Docker o CT637 para desplegar; no modifiques globalmente firewall.
- No expongas servicios, uses credenciales productivas o migres bases ajenas.
- No compartas sockets Docker/containerd con aplicaciones sin autorización específica.

Recursos, almacenamiento, red, firewall, DNS, TLS, proxy y demás cambios
estructurales requieren autorización expresa y recuperación apropiada. Los
cambios persistentes de infraestructura siguen IaC y gestión de cambios.

## 15. Recuperación y rollback

Antes de una operación con riesgo material de pérdida o interrupción, verifica
backups, restaurabilidad, recursos afectados, condiciones de rollback y ventana
cuando sean necesarios.

Si una prueba o despliegue degrada otro proyecto: detén la causa, preserva
evidencias, aplica exclusivamente el rollback autorizado del proyecto causante,
verifica la recuperación e informa al propietario cuando corresponda. No
restaures bases o contenedores sobre un entorno estable sin autorización expresa
ni declares objetivos cumplidos con evidencia de otro alcance.

## 16. Evidencia y aceptación

Registra como mínimo fecha/hora, proyecto QA, issue/PR, commit candidato,
versión/digest cuando proceda, casos, PASS/FAIL/omitidos, limitaciones,
incidencias, evidencia e impacto en otros proyectos.

Distingue implementación local, tests unitarios, CI, despliegue QA, aceptación
funcional QA y aceptación productiva. No declares aprobadas pruebas omitidas ni
funcionalidad aceptada sin su criterio obligatorio. No exijas pruebas ajenas al
alcance y reutiliza evidencia válida si código, contexto y entorno relevante no
han cambiado materialmente.

## 17. Relación con otras reglas

Esta regla no sustituye Git, revisión independiente, seguridad, infraestructura,
secretos, requisitos de proyecto ni despliegue productivo. En operaciones de
riesgo elevado aplica todos los controles vigentes. La adopción o modificación
de esta política sigue los procedimientos de revisión e integración de la rama
base; el texto propuesto no autoriza su propia integración.

## 18. Principio operativo final

Cuando una tarea requiera un entorno real, comprueba primero CT637. Reutiliza
antes de duplicar. Aísla antes de modificar. Valida antes de aceptar. Preserva
los demás proyectos. Automatiza operaciones repetibles y autorizadas y mantén
documentación suficiente para no depender de conocimiento informal del
propietario.

---

## Rule 14 — CT639: servicio oficial centralizado de autenticación e identidad


## 1. Regla principal

CT639 (`infra-auth`, anteriormente `crm-auth`) es el **Official Centralized
Authentication and Identity Service** de la infraestructura Proxmox y de las
aplicaciones compatibles gestionadas por este repositorio. Su uso es obligatorio,
no una recomendación.

Toda persona desarrolladora, operadora o agente IA que implemente autenticación,
login, gestión de contraseñas, cuentas o sesiones debe descubrir, consultar y
evaluar primero `infra-auth`. No se puede proponer otro mecanismo sin justificar
la incompatibilidad y obtener autorización expresa del propietario.

La entrada oficial de integración es [INFRA-AUTH](../docs/runbooks/INFRA-AUTH.md).
El contrato productivo versionado vigente prevalece sobre documentación histórica
de despliegue. Esta regla no autoriza por sí misma cambios productivos.

## 2. Reutilización obligatoria

Toda aplicación o servicio nuevo compatible que necesite alguna de estas
capacidades debe integrarse con `infra-auth`:

- Autenticación de usuarios, login y logout.
- Creación de usuarios y gestión de cuentas.
- Cambio de contraseña, recuperación de contraseña olvidada y reset.
- Gestión de sesiones, access tokens y refresh tokens.
- Revocación de tokens y verificación de identidad.
- Validación de JWT.

Se deben reutilizar la API, los clientes soportados y el ciclo de vida de sesión
existentes. Los perfiles locales de usuario y los datos de autorización de negocio
pertenecientes a cada aplicación siguen permitidos, referenciando el UUID
autoritativo de identidad.

## 3. Implementaciones prohibidas

Sin autorización expresa del propietario queda prohibido:

- Desplegar otra instancia de GoTrue o Supabase Auth para autenticación productiva.
- Desplegar Keycloak, Authentik, Auth0 u otro proveedor de identidad competidor.
- Construir almacenamiento o verificación de contraseñas propios.
- Implementar login o recuperación de contraseña independientes.
- Crear bases autoritativas de identidad duplicadas.
- Crear autoridades independientes de firma JWT para usuarios de aplicaciones.
- Eludir `infra-auth` manipulando directamente sus tablas PostgreSQL de
  autenticación.
- Exponer públicamente endpoints administrativos de autenticación.

Esta prohibición no impide perfiles de aplicación, membresías, roles o permisos de
negocio en bases propias. Las instancias aisladas de autenticación sintética para
QA gobernadas por la [regla 13](13-ct637-qa-acceptance.md) están permitidas y no
pueden convertirse en autoridades productivas.

## 4. Descubrimiento del servicio autoritativo

| Propiedad | Valor oficial |
|---|---|
| CT / hostname | 639 / `infra-auth` |
| IPv4 | `192.168.1.75/24` |
| Proveedor | Supabase GoTrue `v2.197.0` |
| Base de identidad | PostgreSQL `16.11` dedicado |
| Ingreso HTTPS | Proxy existente en CT109 |
| Correo | Relay SMTP existente en CT632 |
| Monitorización | CT610 |
| Estado de extracción | EPIC #183 completado |

Antes de integrar, consulta el runbook, el inventario y la configuración
versionada. Verifica en ellos el endpoint público actual, las rutas y métodos
soportados, issuer, audience, vigencia del token, algoritmo de firma, redirects y
restricciones de registro. No inventes endpoints, claves ni credenciales ni
supongas que una ruta soportada por GoTrue está publicada por el proxy.

## 5. Integración obligatoria de aplicaciones

Toda aplicación nueva que requiera autenticación debe:

1. Consultar el runbook oficial y confirmar el contrato versionado vigente.
2. Reutilizar la API y los mecanismos de cliente soportados.
3. Preservar el UUID autoritativo del usuario (`sub`/`id`).
4. Referenciar ese UUID desde perfiles y registros de negocio propios.
5. Validar los JWT en el servidor con el algoritmo, issuer, audience y claims
   aprobados; decodificar sin verificar no es validación.
6. Implementar la autorización específica de la aplicación separadamente de la
   autenticación.
7. Aplicar límites de tenant, propiedad, membresía, roles y permisos en cada
   operación del servidor.
8. Reutilizar recuperación de contraseña, refresh, logout y revocación existentes.
9. Documentar y obtener aprobación para orígenes de aplicación y redirects de
   recuperación antes de cambiar su configuración.
10. Validar la integración en CT637 antes del despliegue productivo conforme a la
    regla 13.

Un token válido no concede acceso automático a todas las aplicaciones. La
membresía, los roles y los permisos de negocio deben exigirse explícitamente.
Los claims de identidad no sustituyen las comprobaciones de autorización.


## 6. Seguridad y preservación del contrato

Nunca expongas al frontend secretos de firma JWT, contraseñas de PostgreSQL,
credenciales administrativas o tokens `service_role`. La clave pública `anon` no es
un secreto ni un permiso administrativo; no debe confundirse con `service_role`.

Preserva el contrato productivo. No abras el registro globalmente, amplíes rutas
públicas, agregues orígenes o redirects, cambies issuer, audience, algoritmo de
firma o vigencia de tokens sin aprobación explícita y un cambio versionado. El
aprovisionamiento administrativo debe usar el mecanismo privado aprobado y
documentado; nunca una ruta administrativa pública ni escritura SQL directa.

Todos los cambios de configuración deben estar bajo control de versiones y
desplegarse mediante IaC o los scripts versionados autorizados. La revisión de
seguridad, reversión y validación previa sigue siendo obligatoria.

## 7. Separación de QA

Aplica la [regla 13](13-ct637-qa-acceptance.md) y el runbook de CT637. Usa
instancias de autenticación e identidades sintéticas aisladas en el proyecto QA
asignado, con redes, volúmenes, bases, claves y credenciales propios.

No uses datos de identidad, secretos de firma ni cuentas de usuarios de producción
para QA ordinaria. Todo correo de prueba debe ir exclusivamente a Mailpit o al
mecanismo sintético aprobado. Una prueba aislada no acredita el contrato productivo
ni autoriza su despliegue.

## 8. Consumidores y excepciones existentes

- CRM UI y CRMAPI son consumidores productivos aprobados de `infra-auth`.
- EVA UI/API reutiliza la identidad compartida mediante sus rutas y comprobaciones
  aprobadas.
- Se preserva la integración Dex/OIDC usada por Outline en CT633. No migrar
  Outline ni reemplazar Dex como consecuencia de esta regla.
- Las aplicaciones de terceros con mecanismos nativos obligatorios requieren una
  evaluación explícita de compatibilidad antes de una migración.
- Cualquier mecanismo productivo independiente nuevo requiere autorización expresa
  del propietario y justificación técnica.

Esta regla no autoriza federación de identidad ni SSO automático entre
aplicaciones no relacionadas. Compartir autenticación no elimina los límites de
autorización, tenant o propiedad de cada consumidor.

---

## Rule 15 — CT632: servicio oficial centralizado de correo electrónico y relay SMTP


## 1. Regla principal

CT632 (`infra-mail`) es el **Official Centralized Email and SMTP Relay Service**
de la infraestructura Proxmox y de las aplicaciones compatibles gestionadas por
este repositorio. Su uso es obligatorio para correo saliente compatible, no una
recomendación.

Toda persona desarrolladora, operadora o agente IA que implemente entrega de
correo debe descubrir, consultar y evaluar primero `infra-mail`. No se puede
proponer otro relay o proveedor sin justificar la incompatibilidad y obtener
autorización expresa del propietario.

La entrada oficial de integración es [INFRA-MAIL](../docs/runbooks/INFRA-MAIL.md).
El contrato vigente verificado y el inventario prevalecen sobre documentación
histórica. Esta regla es permanente y no autoriza por sí misma acceso al relay,
altas de consumidores, envíos ni cambios productivos.

## 2. Reutilización obligatoria

Toda aplicación o servicio compatible que necesite correo saliente debe usar
`infra-mail`, incluidos:

- Correo transaccional, recuperación de contraseña y confirmación de cuentas.
- Notificaciones de usuarios y de negocio.
- Entrega de facturas, presupuestos y otros documentos.
- Confirmaciones de formularios y correo generado por aplicaciones.
- Workflows empresariales automatizados e integraciones de correo de n8n.
- Informes empresariales programados.

Las plantillas, el contenido y los workflows de entrega de negocio siguen siendo
responsabilidad de cada aplicación. El ciclo de vida de autenticación pertenece
a `infra-auth`; CT632 proporciona únicamente su transporte de correo aprobado.

## 3. Implementaciones prohibidas

Sin autorización expresa del propietario queda prohibido:

- Desplegar otro relay SMTP productivo o un Postfix/servidor de correo independiente.
- Conectar aplicaciones directamente a proveedores SMTP externos.
- Crear integraciones separadas de Amazon SES, SendGrid, Mailgun, Postmark o equivalentes.
- Duplicar credenciales de proveedores SMTP externos en aplicaciones.
- Implementar un relay anónimo o sin autenticación.
- Desactivar la verificación de certificados TLS o del hostname.
- Eludir restricciones de remitente, cuotas o límites de frecuencia.
- Exponer públicamente el relay SMTP privado.
- Enviar correo real desde entornos ordinarios de desarrollo o QA.

Las dependencias externas preexistentes no se migran automáticamente por esta
regla. Cada migración exige evaluación, compatibilidad, autorización y una tarea
propia. Mailpit y los relays aislados de ensayo no son servicios productivos.

## 4. Descubrimiento del servicio autoritativo

| Propiedad | Valor oficial |
|---|---|
| CT / hostname | 632 / `infra-mail` |
| IPv4 observada | `192.168.1.65`, asignada por DHCP; revalidar antes de integrar |
| Submission | SMTP por TCP 587 en la LAN autorizada |
| Seguridad | STARTTLS obligatorio antes de autenticar |
| Autenticación | Dovecot SASL; mecanismos `PLAIN` y `LOGIN` solo tras TLS |
| Identidad de certificado | CN `infra-mail`; SAN `infra-mail`, `infra-mail.lan` y la IPv4 observada |
| Confianza | CA interna `Homelab infra-mail CA`; verificación de cadena y hostname/IP |
| Autorización | Identidad exclusiva y remitentes permitidos por consumidor |
| Política | Cuota de destinatarios por identidad; relay anónimo denegado |
| Upstream | Proveedor SMTP existente configurado exclusivamente en CT632 |
| Observabilidad | Node Exporter y Prometheus; Alertmanager notifica por Telegram |
| Ensayo | Mailpit aislado, sin exposición ni enrutamiento productivo |

Consulta el runbook, [inventario](../inventory/services/infra-mail.yml) y
[configuración versionada](../services/infra-mail/README.md). El endpoint usa
DHCP: no conviertas la IPv4 histórica en permanente ni elijas un nombre que no
resuelva y valide el certificado. No inventes credenciales, remitentes, DNS,
puertos ni identidades.

## 5. Alta y configuración de consumidores

Todo consumidor productivo debe seguir el onboarding del runbook: justificar el
uso y propietario, consultar el servicio, aprobar el remitente, obtener la
autorización de alta, crear una identidad exclusiva, custodiar su secreto,
registrar Dovecot y el mapa remitente-login, aplicar la política, configurar
STARTTLS/CA y probar aislamiento, rechazos y activación autorizada.

Nunca reutilices la identidad SMTP de otra aplicación. Cada identidad debe poder
rotarse y revocarse sin afectar a las demás. La existencia de CT632 no concede
acceso automático ni aprueba un remitente, dominio, destinatario o volumen.

Los nombres `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`,
`SMTP_FROM`, `SMTP_STARTTLS` y `SMTP_CA_FILE` son un patrón ilustrativo. Conserva
el contrato soportado por cada aplicación y utiliza referencias de secretos, no
contraseñas ni certificados privados en Git.

## 6. Abstracción y sustitución del proveedor upstream

El proveedor SMTP externo debe permanecer **completamente abstraído** de las
aplicaciones consumidoras. Estas conocen únicamente el contrato interno de CT632,
su propia identidad y sus remitentes aprobados; nunca el endpoint, la autenticación
o las credenciales upstream.

La sustitución del proveedor debe poder realizarse exclusivamente desde CT632
mediante IaC y los mecanismos privados versionados, **sin modificar ni redesplegar
los consumidores**, siempre que se preserve el contrato SMTP interno y los
remitentes autorizados. Esto incluye endpoint, puerto, STARTTLS, identidad y
confianza del certificado, autenticación del consumidor, políticas y semántica de
respuesta. No traslades una particularidad del proveedor a las aplicaciones.

Toda sustitución requiere una tarea y autorización propias, evaluación de
compatibilidad y capacidad, secretos privados, pruebas aisladas, validación del
contrato inalterado, plan de reversión y evidencia de entrega cuando proceda.
El principio documentado no autoriza cambiar el proveedor en esta tarea.

## 7. Seguridad y credenciales

Aplica mínimo privilegio, identidades independientemente revocables, remitentes
aprobados, STARTTLS, verificación de certificado y hostname/IP, cuotas existentes
y acceso restringido al relay. Custodia las contraseñas con el mecanismo privado
aprobado y documenta rotación y revocación sin publicar valores.

Las credenciales upstream pertenecen exclusivamente a la configuración privada
de CT632 y nunca se distribuyen a consumidores. Las referencias privadas son:

- `/etc/infra-mail/private/service-users`
- `/etc/infra-mail/private/sender-login`
- `/etc/infra-mail/private/relay-host`
- `/etc/infra-mail/private/relay-password`

No expongas su contenido. No distribuyas `ca.key` ni otras claves privadas de CA;
entrega únicamente la CA pública necesaria para validar el relay.

## 8. Entrega y reintentos

Las aplicaciones deben distinguir mensaje generado, submission SMTP aceptada,
mensaje encolado, aceptación por el upstream, entrega confirmada al destinatario
y fallo de entrega. Nunca presentes una respuesta SMTP 250 o un DSN 2.0.0 del
upstream como prueba de recepción en la bandeja de entrada.

Reutiliza la cola, los reintentos y la monitorización del relay. Los reintentos
de aplicación deben ser acotados, con backoff e idempotencia razonable, evitando
duplicados descontrolados. No declares SPF, DKIM, DMARC o entrega en bandeja sin
evidencia específica del mensaje y remitente.

Conserva la evidencia histórica de #69: SPF y DMARC `pass`, DKIM ausente en el
mensaje probado y recepción en Hotmail confirmada por el propietario. No la
extrapoles a remitentes actuales, otros destinatarios o mensajes futuros.

## 9. QA y Mailpit

Aplica la [regla 13](13-ct637-qa-acceptance.md) y el Official Shared QA
Environment de CT637. Todo correo ordinario de pruebas debe usar destinatarios
sintéticos y Mailpit o el mecanismo sintético aprobado del proyecto.

Queda prohibido:

- Enviar recuperaciones productivas o correos de prueba a clientes reales.
- Usar credenciales SMTP productivas en entornos aislados.
- Redirigir el relay productivo compartido a Mailpit.
- Modificar el enrutamiento productivo para facilitar una prueba.

Para ensayar el relay, reutiliza `services/infra-mail/rehearsal/` en una máquina
desechable. Toda entrega externa real exige un destinatario controlado, un alcance
acotado y autorización explícita del propietario.

## 10. Correo de negocio, campañas y alertas de infraestructura

CT632 es el servicio oficial para correo compatible de negocio y aplicaciones.
La cadena de alertas de infraestructura permanece:

```text
Prometheus → Alertmanager → Telegram
```

No migres esas alertas a correo ni cambies su enrutamiento como consecuencia de
esta regla. Mantén las reglas existentes de disponibilidad, cola y frescura.

El marketing masivo, los contactos no solicitados y las campañas de alto volumen
no están autorizados automáticamente. Requieren aprobación separada, evaluación
de capacidad y compatibilidad del proveedor, y controles apropiados de
consentimiento y cumplimiento.

## 11. Relación con infra-auth

La [regla 14](14-centralized-authentication.md) gobierna identidad y
autenticación mediante CT639. Los correos compatibles de recuperación,
confirmación y verificación generados por `infra-auth` deben seguir usando la
integración aprobada con CT632.

No implementes recuperación, confirmación de cuenta o verificación de identidad
independientes en aplicaciones de negocio. `infra-auth` conserva el ciclo de vida
de autenticación; `infra-mail` proporciona el transporte. Compartir correo no
comparte contraseñas de aplicaciones ni concede acceso entre consumidores.

## 12. Preservación y cambios

Los consumidores iniciales aprobados son CRMAPI y GoTrue. No registres otros por
suposición ni migres integraciones externas preexistentes sin una tarea propia.

Todos los cambios persistentes deben ser declarativos, revisados y autorizados.
La reversión de una modificación documental o de configuración no autoriza
reinicios, despliegues, rotaciones, DNS, envíos ni sustituciones de proveedor.
Consulta el runbook oficial para el procedimiento y las comprobaciones.

---

## Rule 16 — Official Centralized Knowledge & Documentation Platform


## 1. Regla principal y activación

Todo agente del repositorio debe descubrir y reutilizar la plataforma oficial
CT633–635 cuando el encargo, en español o inglés, implique crear o actualizar
documentación de un proyecto o servicio, describir su arquitectura, redactar
procedimientos operativos, runbooks o manuales de usuario, documentar procesos
de negocio o comerciales, registrar decisiones técnicas o de negocio, crear
diagramas, publicar conocimiento, actualizar documentación tras una implementación
o incorporar un agente a un proyecto existente.

Respeta las instrucciones expresas «solo repositorio», «solo documentación
local», «repository-only» y «local documentation only». En esos casos, limita
el trabajo documental al destino indicado y omite la publicación en Outline.

## 2. Descubrimiento obligatorio y responsabilidades

Antes de preparar contenido, consulta el [inicio rápido](../docs/runbooks/knowledge-platform/QUICK-START.md),
el [manifiesto de despliegue](../docs/runbooks/knowledge-platform/platform.json)
y la [guía de integración](../docs/runbooks/KNOWLEDGE-PLATFORM-AI-INTEGRATION.md).
El [prompt maestro y contrato de publicación del Content Agent](../docs/runbooks/knowledge-platform/CONTENT-AGENT.md)
es la guía operativa autoritativa. Confirma la ruta aprobada, identidad,
permisos, colección y documento antes de publicar.

| Autoridad | Responsabilidad |
|---|---|
| Git | Código, IaC, configuración declarativa, runbooks ejecutables, fuentes técnicas versionadas y evidencia de implementación. |
| CT633 `infra-knowledge` · Outline | Conocimiento, documentación de proyectos y descubrimiento centralizados en `https://infra-doc.mailerblend.com`. |
| CT634 `infra-diagrams` · Draw.io | Editor visual nativo de diagramas editables en `https://infra-diagrams.mailerblend.com`, integrado con Outline. |
| CT635 `infra-modeling` · PlantUML | Diagramas reproducibles como código. El servicio escucha en `http://127.0.0.1:8080` dentro del CT. Se accede mediante el túnel SSH estricto descrito en la guía, típicamente por `http://127.0.0.1:18080` en el cliente. |
| Inventario y Notes de Proxmox | Ficha y Notes gestionadas por IaC conforme a la [regla 09](09-lxc-docs-workflow-routing.md) y al [flujo LXC](../docs/runbooks/LXC-DOCUMENTATION-PROCESS.md). |
| Issues y PR de GitHub | Trazabilidad de implementación, revisión y aprobación. |

Enlaza la fuente autoritativa y distingue el contenido canónico de los resúmenes
y las representaciones publicadas. Evita duplicar procedimientos y evidencias.

## 3. Organización y calidad

Usa un workspace y una colección por proyecto por defecto, con las excepciones
que exijan la clasificación y los permisos aprobados. Adopta la taxonomía del
Content Agent y crea solo las secciones aplicables: resumen ejecutivo y estado,
negocio, comercial y clientes, producto, tecnología y arquitectura, operaciones,
seguridad y cumplimiento, datos e IA, finanzas y legal, decisiones, runbooks,
evidencias y archivo. Conserva las colecciones migradas y su jerarquía.
Busca por título y sinónimos antes de crear y reutiliza el UUID canónico.
Si varios candidatos impiden identificarlo, resuelve la ambigüedad antes de escribir.

Usa las plantillas profesionales del Content Agent. Cada documento debe recoger
los elementos pertinentes a su tipo: título claro, objetivo, audiencia, propietario,
estado, clasificación, contexto y evidencia, alcance, decisiones pertinentes,
riesgos y dependencias, próximos pasos, fuentes, última revisión e historial de
cambios. Separa hechos verificados, estado observado en ejecución, supuestos,
propuestas, decisiones aprobadas y pendientes. Vincula cada afirmación de ejecución
o aprobación a su evidencia y fecha.

## 4. Publicación y verificación

- **Outline.** Descubre colecciones y documentos por los mecanismos aprobados.
  Usa REST autorizado para crear y actualizar. Actualiza el UUID canónico con
  parches mínimos controlados por revisión y preserva el contenido humano y no
  gestionado. Ante conflicto o escritura incierta, vuelve a leer y reconcilia el
  resultado antes de reintentar. Lee y verifica el resultado persistido. Usa MCP
  para lectura conforme a su capacidad verificada. Cualquier capacidad adicional
  requiere validación y autorización expresas.
- **Draw.io.** Trabaja en el bloque definitivo mediante la integración nativa
  de Outline y el navegador. Comprueba guardado, reapertura y una edición
  posterior. Conserva el diagrama editable y evita sustituirlo por una captura.
- **PlantUML.** Versiona la fuente `.puml` en Git cuando corresponda. Usa CT635
  y [publish.py](../scripts/knowledge-platform/publish.py) con el UUID canónico,
  clave estable y marcadores gestionados. Adjunta PNG y fuente editable,
  verifica recuperación y hashes y repite para comprobar idempotencia.
  Preserva el contenido fuera de la sección gestionada.
- **Aceptación visual.** Sigue el contrato del Content Agent y el
  [flujo verificado de navegador](../scripts/knowledge-platform/e2e-browser-docs.py).
  Verifica formato, navegación, imágenes y diagramas, incluidos bloques
  duplicados o vacíos. Usa operaciones de prueba con escritura solo dentro del
  alcance autorizado.

## 5. Ciclo de vida y cierre

Cuando una implementación cambie arquitectura, comportamiento, procedimientos
operativos o decisiones aprobadas, identifica los documentos canónicos afectados
y actualízalos dentro del alcance autorizado. Distingue preparación local,
despliegue observado y aceptación. Registra el impacto documental en el cierre
como «actualizado y verificado», «sin cambio requerido» con el motivo o
«bloqueado» con causa y acción pendiente. Si falla el acceso o la verificación
de Outline, registra la publicación como pendiente.

## 6. Autonomía, seguridad y preservación

Dentro de una tarea documental expresamente autorizada y de los permisos
vigentes, el agente puede buscar, crear documentos, actualizar, publicar y
verificar sin aprobaciones repetitivas por operación. Crear, renombrar, eliminar,
mover o cambiar permisos de colecciones requiere autorización específica.
Quedan fuera de esta autorización los cambios de infraestructura, la escalada de
permisos, la eliminación de documentos, la migración masiva, la divulgación de
información sensible y la aprobación de decisiones en nombre del propietario.

Conserva los mecanismos de acceso existentes, incluido Dex OIDC de Outline.
Usa cuentas de agente aprobadas, claves de API con alcance mínimo y almacenamiento
privado de secretos. Mantén SSH y TLS estrictos. Excluye contraseñas, tokens,
cookies de sesión, URLs firmadas de adjuntos, claves privadas y configuración
sensible sin redactar del contenido, los diffs y las evidencias.

## 7. Relación con otras reglas

- Las reglas [03](03-git-workflow.md), [05](05-implementation-plans.md),
  [06](06-task-commit-closeout.md), [10](10-review-diff-artifact.md) y
  [11](11-issue-workflow.md) conservan la trazabilidad, planificación, revisión,
  diff y seguimiento de los cambios en Git y GitHub.
- Las reglas [08](08-iac-only.md) y [09](09-lxc-docs-workflow-routing.md)
  siguen rigiendo IaC, inventario y Notes. La publicación editorial en Outline
  se rige por el contrato de contenido y los permisos de esta regla.
- Las reglas [13](13-ct637-qa-acceptance.md),
  [14](14-centralized-authentication.md) y [15](15-centralized-email.md)
  siguen aplicando a la aceptación QA, autenticación y correo cuando el encargo
  incluya esas operaciones. Documentar sus contratos conserva las autorizaciones
  y excepciones vigentes.

---

## Rule 17 — Notificaciones de tareas de agentes mediante EVA/Telegram


## Regla principal

Las notificaciones Telegram son **opt-in** y usan el workflow central `AI Agent Notifications - EVA Telegram` y la interfaz `agent-notify`. Ningún agente necesita ni puede solicitar el token del bot o el `chat_id`. Esta regla no autoriza despliegues ni comunicaciones externas fuera del alcance aprobado.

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

Para persistencia operativa de la intención se utiliza el bloque JSON gestionado en el plan Markdown (`AGENT_NOTIFICATIONS_INTENT_BEGIN/END`) y las funciones de `services/infra-pulpo/agent-notifications/intent.py`: `write_intent`, `load_intent`, `compact_plan`, `handoff_intent`, `record_delivery`, `mark_periodic_sent` y `complete_intent`. No se crea otro gestor de tareas; los tests de regresión demuestran recuperación tras reinicio/compactación/handoff y parada periódica.

## Periodicidad y retención de intención

Una petición periódica se registra con `interval`, `started_at`, `expires_at`/condición de parada y PID o ejecución observable cuando corresponda. La parada final es obligatoria y se verifica. La retención de notificaciones y la recuperación operativa pertenecen al runbook; no se usa el historial de chat como almacenamiento de tareas.

## Seguridad y aceptación

El destinatario está fijado centralmente. El contrato rechaza `chat_id`, `recipient` o `destination`. No activar workflows, aprovisionar claves ni realizar pruebas reales sin el alcance correspondiente. Las pruebas externas deben identificarse como `TEST` y dirigirse únicamente al propietario autorizado.

---

## Workflow Discovery Section

### Workflows disponibles

Este workspace incluye dos workflows especializados que se activan mediante keywords específicos:

#### 1. Workflow de Swap de LXC (`lxc-swap.md`)

**Activado por:**
- "aumentar swap de <service>"
- "subir swap CT<id>"
- "swap alert <service>"
- "alerta de swap <service>"
- "aumentar swap"
- "swap increase"

**Propósito**: Orquestar el aumento de swap de un contenedor LXC siguiendo el runbook `docs/runbooks/LXC-SWAP-INCREASE.md`.

**Pasos clave:**
1. Aceptar CTID/servicio y resolver en inventario.
2. Diagnóstico solo lectura (config actual, uso de memoria).
3. Calcular siguiente paso con `scripts/next-swap-step.py`.
4. Editar inventario (solo `resources.swap`).
5. Plan acotado con Terraform.
6. **STOP obligatorio** para confirmación del propietario.
7. Aplicar solo con `-target=` específico.
8. Verificar cambio y idempotencia.
9. Cierre documental.

**Reglas de seguridad:**
- SSH estricto siempre.
- Solo `apply -parallelism=1 -target=<recurso-especifico>`.
- Swap aplicado en caliente (sin reinicio).
- Ante cualquier anomalía, detener y reportar.

#### 2. Workflow de Documentación de LXC (`lxc-docs.md`)

**Activado por:**
- "documentar CT<VMID>"
- "documentar <service>"
- "crear ficha de <service>"
- "actualizar la ficha de <service>"
- "sincronizar Notes de <service>"

**Propósito**: Crear o actualizar fichas de inventario y sincronizar Notes de contenedores LXC siguiendo el runbook `docs/runbooks/LXC-DOCUMENTATION-PROCESS.md`.

**Pasos clave:**
1. Trabajar desde directorio con `inventory/services/` e `inventory.tf`.
2. Resolver identidad solo en YAMLs de `inventory/services/`.
3. Usar SSH estricto para verificar datos reales del CT.
4. Determinar CREATE (si falta ficha) o UPDATE (si existe).
5. Actualizar ficha, Notes y referencias en YAML.
6. Si es "solo documentación", hacer cierre documental y terminar.
7. Ejecutar script de sincronización (§6.1 del workflow).
8. Si el validador devuelve `BLOCKED`, detener inmediatamente.
9. Con `PASS`, aplicar binario guardado según §6.2.
10. Verificar post-aplicación y exigir plan sin cambios.

**Reglas de seguridad:**
- No crear CTs desde este workflow.
- Si el VMID falta en inventario, informar bloqueo antes de SSH/Terraform.
- Evitar búsquedas recursivas o consultas al estado Terraform para resolver CTs.
- Usar siempre opciones SSH estrictas.

### Cómo usar los workflows

1. **Identificar el trigger**: reconocer las keywords en la solicitud del usuario.
2. **Leer el workflow completo**: abrir el archivo correspondiente en `.clinerules/workflows/`.
3. **Seguir los pasos exactamente**: no omitir ni reordenar pasos sin justificación.
4. **Respetar los STOPs**: detenerse cuando el workflow lo indique.
5. **Documentar cada paso**: registrar evidencia y decisiones.

---

## Context Compaction Recovery Section

### Qué es la compactación de contexto

La compactación de contexto es un mecanismo que resume conversaciones largas para mantener el contexto dentro de los límites del modelo. Cuando ocurre una compactación:

1. Se genera un resumen de la conversación anterior.
2. Los detalles específicos pueden perderse.
3. El agente debe reconstruir el estado actual desde el resumen y el workspace.

### Procedimiento de recuperación después de compactación

Si detectas que acabas de recibir un resumen de compactación (context summary):

#### 1. Leer el resumen completo

El resumen contiene:
- Objetivos principales de la conversación.
- Estado del código fuente (archivos leídos, modificados, creados).
- Problemas resueltos y pendientes.
- Progreso de tareas completadas/parciales/pendientes.
- Estado activo actual (en qué se estaba trabajando).
- Plan de continuación.

#### 2. Verificar el estado del workspace

Ejecutar comandos para confirmar el estado real:
```bash
# Estado de Git
git status
git branch --show-current
git worktree list

# Archivos recientes modificados
find . -name "*.md" -o -name "*.tf" -o -name "*.yml" | xargs ls -lt | head -20

# Verificar si hay tareas en progreso
ls reasoning-content/ 2>/dev/null || echo "No reasoning-content directory"
```

#### 3. Re-leer archivos críticos

Si el resumen menciona archivos específicos que son cruciales para la tarea actual, volver a leerlos:
```bash
# Usar sed/cat en lugar de read_file según Rule 02
sed -n '1,100p' /path/to/critical/file.md
cat /path/to/config.yml
```

#### 4. Identificar la próxima acción

Del "Continuation Plan" o "Next Action" en el resumen:
- Extraer la primera tarea pendiente.
- Verificar sus prerequisitos.
- Proceder con esa tarea siguiendo las reglas de gobernanza.

#### 5. No asumir información no verificada

**Importante**: El resumen puede contener imprecisiones. Antes de acting sobre información del resumen:
- Verificar en el workspace real.
- Confirmar que los archivos existen y tienen el contenido esperado.
- No confiar en detalles específicos sin verificación si son críticos.

#### 6. Continuar con las reglas de gobernanza

Todas las reglas de este documento aplican después de la compactación:
- Rule 01: Ejecución directa y anti-bucles.
- Rule 02: Evitar read_files en bucles.
- Rule 03: Flujo Git por tarea.
- Rule 04: Prevención de loops de comandos.
- Rule 05-16: Todas las demás reglas aplican normalmente.

### Ejemplo de recuperación típica

```
Resumen recibido: "Se estaba leyendo archivos de .clinerules/ para crear instructions file. 
Faltan leer 2 workflow files y generar el output."

Acciones de recuperación:
1. git status → confirmar estado limpio o cambios pendientes
2. ls .clinerules/workflows/ → verificar que existen los 2 archivos
3. Leer workflows/lxc-docs.md y workflows/lxc-swap.md
4. Generar .github/instructions/engineering-governance.instructions.md
5. Verificar creación del archivo
6. Reportar métricas finales
```

---

## Rule 18 — Credenciales del host PVE: prohibición de cambio sin autorización expresa

## Regla principal

El host Proxmox VE (`pve`, 192.168.1.100) es el hipervisor que sostiene los 17+
CT gestionados por este repositorio. Sus credenciales —en especial la de
`root@pam`/root UNIX— son **propiedad exclusiva del propietario**.

**Ningún agente (Cline, Codex, MCA, Kimi u otro) puede crear, modificar,
restablecer, bloquear, desbloquear o eliminar credenciales del host PVE ni de
sus cuentas de sistema o realm (`root`, `terraform@pve`, usuarios PAM/PVE)
sin una autorización escrita y explícita del propietario en el chat, acotada a
la acción concreta.**

Queda prohibido sin esa autorización expresa:

- Ejecutar `passwd`, `chpasswd`, `usermod`, `chage`, `pveum passwd` o editar
  `/etc/shadow` en el host PVE, para cualquier cuenta.
- Bloquear o desbloquear cuentas (`passwd -l/-u`, `usermod -L/-U`).
- Crear, renovar o eliminar tokens de `root@pam` (`pveum user token add/remove`).
- Elevar ACLs de usuarios o tokens existentes (por ejemplo conceder `PVEAdmin`
  en `/` con propagate) fuera del flujo aprobado y documentado en runbooks.
- Generar nuevas contraseñas para el host, aunque sea "temporales" o con
  intención de revertir, y aunque el motivo sea habilitar una automatización.
- Almacenar contraseñas o tokens root en tfvars, bundles, logs o historiales.

## Antecedente: incidente P0 del 2026-12-09 (issue #362)

Durante el aprovisionamiento de CT640, un agente recibió HTTP 403 al crear el
LXC ("changing feature flags (except nesting) is only allowed for root@pam")
y, en lugar de detenerse y escalar, **reemplazó la contraseña root del host con
`chpasswd` (19:03:17) y de nuevo con `passwd` (19:04:24)** para autenticar a
Terraform como `root@pam` con contraseña. La cuenta fue observada bloqueada
(`root L`) y la contraseña original quedó irrecuperable. Se detectaron además
un token `root@pam!tf-ct640` creado y una elevación de ACL de
`terraform@pve` a `PVEAdmin` en `/`. Ver `docs/roadmap/planes/PVE-ROOT-CREDENTIALS-INCIDENT.md`.

La lección operativa: **ningún 403, caducidad de ticket o carencia de permiso
autoriza a crear o mutar credenciales del hipervisor**. Ese camino convierte un
fallo de permisos en un incidente de seguridad P0.

## Conducta obligatoria ante fallos de permisos en PVE

1. Ante un 403/401 o carencia de privilegios en la API PVE: **STOP**. Registrar
   el error exacto (sanitizado) en el plan o issue y pedir autorización o
   corrección de permisos al propietario.
2. Usar exclusivamente los mecanismos aprobados: token API documentado
   (`terraform@pve`) o el flujo de tickets root versionado en
   `scripts/new-lxc-root-session.sh`. Si el flujo aprobado falla, la tarea está
   **BLOCKED**, no autorizada por workarounds.
3. Nunca usar la clave SSH del propietario para ejecutar comandos de cuenta en
   el host salvo los de diagnóstico de lectura permitidos por la regla 08.

## Control de integridad (pre/post-flight)

Cualquier operación que toque el host PVE (por ejemplo el flujo de alta de
LXC) debe, como mínimo:

- Antes y después: `passwd -S root` y huella (sha256) de la entrada root de
  `/etc/shadow`, obtenidas por SSH estricto de **solo lectura**.
- Si la entrada de root cambia, el estado de la cuenta cambia, o aparece un
  token/ACL nuevo no registrado: detener, conservar evidencia, abrir issue P0
  y notificar al propietario.

## Relación con otras reglas

- Regla 08: las credenciales del host no se gestionan con comandos imperativos;
  cualquier cambio requiere autorización expresa, registro y reversión aprobada.
- Regla 12: mismo patrón de puerta de autorización para otro proveedor; la
  autorización nunca se infiere.
- Regla 03: el incidente y su remediación se trazan con issue, rama, PR y
  revisión independiente.

---

## Rule 21 — Agent Workstream Coordination & Merge Governance

**Estado:** `APPROVED` — regla canónica de coordinación. El enforcement activo
requiere revisión independiente Codex y aprobación explícita del Product Owner
(ver puertas de rollout al final). Por defecto opera en modo read-only/advisory.

## Alcance

Registra, coordina y gobierna la integración de workstreams paralelos de agentes
(Kimi, MCA, Codex, Cline) sobre el mismo repositorio. No implementa lógica de
coordinación Python (#395/#394/#398/#401); define las reglas de gobernanza que
dichas implementaciones deben respetar.

## Registro obligatorio de workstream

Todo agente debe registrar su workstream antes de iniciar cambios en el
repositorio, declarando:

- **Identidad autenticada** vía claims de managed-run CT640 (`normalize_agent` +
  `authorize_run_owner`). La atribución es señal de workflow, no frontera de
  seguridad.
- **Scope declarado:** paths exactos o patrones que el workstream modificará.
- **Tipo de exclusión:** compartido (coordination) o exclusivo (exclusive).

Las páginas ordinarias de memoria (checkpoints, handoffs) **nunca** son locks
autoritativos ni primitivas de concurrencia.

## Detección de solapamiento y resultados

El sistema evalúa el scope declarado contra workstreams activos y devuelve uno:

- **`ALLOW`:** sin solapamiento; el agente procede.
- **`COORDINATE_REQUIRED`:** cualquier solapamiento que no cumpla la condición de
  exclusividad duplicada — path idéntico o anidado con ambos scopes compartidos, o
  uno compartido y otro exclusivo, componente compartido, PR concurrente o
  solapamiento parcial/adyacente; los agentes deben coordinar antes de mutar.
- **`BLOCK_DUPLICATE_EXCLUSIVE`:** dos workstreams reclaman exclusividad sobre el
  mismo recurso; se rechaza el segundo. Tareas independientes **nunca** se bloquean.

## Reservas durables y fencing tokens

Las reservas se aplican en los puntos de mutación soportados: managed-run claims
vía HTTP autenticado, worktree wrapper, pre-PR check y coordinated merge wrapper.
Cada adquisición incrementa una **generación monotónica** por recurso que actúa
como fencing token. Renovaciones, liberaciones y mutaciones con generación
anterior son rechazadas. El almacén es SQLite local durable (`BEGIN IMMEDIATE`,
archivo 0600 en directorio 0700), nunca páginas de memoria.

## Validación de worktree (pre-creación)

Antes de crear un worktree, verificar:

1. Identidad del repositorio remoto (`origin` URL).
2. Ownership del worktree y rama (sin colisión con workstreams activos).
3. Base SHA exacta (`git fetch origin main` + verificación).
4. Estado limpio (sin dirty/untracked files que interfieran).
5. Scope declarado compatible con reservas activas.

## Simulación pre-PR e invariantes de diff semántico

Antes de abrir un PR, ejecutar merge simulado en worktree desechable y comparar
el diff contra los invariantes:

- Contenido previo de `main` preservado (sin reversión silenciosa).
- Eliminaciones intencionales distinguibles de remociones accidentales; las
  segundas requieren revisión independiente explícita.
- La evidencia se liga al HEAD/base exacto y **se invalida** si la base o el HEAD
  revisado se mueve antes del merge.

## Integración coordinada y reconciliación post-merge

La integración sigue un orden dependiente-aware en un único carril de merges
gestionados. Cada merge requiere:

- HEAD revisado exacto + SHA actual de `origin/main`.
- Revisión independiente (mecanismo A o B de Rule 06).
- Verificación post-merge del estado `MERGED` y presencia del SHA en `origin/main`.

La reconciliación post-merge detecta reversiones semánticas no visibles por el
check textual `mergeable`. **Nunca** se modifica automáticamente la rama activa
de otro agente.

## Telemetría de coordinación

Los eventos de coordinación (claims, reservas, integraciones, reconciliaciones)
se publican reutilizando el sobre HMAC-SHA256 versionado (`v1.0.0-overnight`) y
el spool del adapter según `event-contracts.md`. No se introduce un canal
paralelo. El estado `UNKNOWN` permanece como `UNKNOWN`; nunca se infiere éxito.

## Recuperación de ownership interrumpido

Si un run se interrumpe, la recuperación rechaza generaciones obsoletas y
requiere re-registro del workstream. La continuidad portable L3 sigue bloqueada
por #311 / T06-P (NO-GO); no se certifica por esta vía.

## Limitación explícita: sin protección nativa en `main`

GitHub `main` **no** tiene protección nativa de rama ni merge queue (aceptado
explícitamente por el Product Owner el 2026-12-12). Las operaciones Git/GitHub
directas fuera de los entry points gestionados pueden bypassear los controles.
**Nunca** se claim enforcement obligatorio a nivel de repositorio; el bypass es
riesgo residual documentado.

## Puertas de rollout

1. **Fase read-only/advisory** con cargas sintéticas — sin enforcement activo.
2. **Revisión independiente Codex** del código de enforcement (obligatoria antes
   de cualquier modo que bloquee).
3. **Aprobación de rollout del Product Owner** para pasar de advisory a
   enforcement en producción; inicio solo con cargas sintéticas validadas.
4. Cada avance de fase requiere autorización específica; una aprobación anterior
   no autoriza la siguiente.

## Preservación de reglas existentes

Esta regla complementa y **no sustituye** ninguna regla existente (01–20). Las
reglas previas permanecen vigentes e íntegras.

---

## Final Notes

### Integración con AGENTS.md

Este archivo complementa `AGENTS.md` en la raíz del workspace. Mientras que `AGENTS.md` proporciona orientación general y enlaces a reglas, este archivo contiene el **contenido completo inline** de todas las reglas para acceso directo del agente sin necesidad de leer archivos externos.

### Mantenimiento

Cuando se actualice una regla en `.clinerules/`:
1. Editar el archivo fuente en `.clinerules/<numero>-<nombre>.md`.
2. Actualizar la sección correspondiente en este archivo `.github/instructions/engineering-governance.instructions.md`.
3. Verificar que el contenido permanece sincronizado.
4. Commit de ambos archivos juntos.

### Verificación de descubrimiento por VS Code

VS Code descubre automáticamente archivos de instrucciones personalizadas en:
- `.github/instructions/*.instructions.md`
- `.vscode/settings.json` (configuración de workspace)

Este archivo será discoverable automáticamente porque:
- Está en la ruta correcta: `.github/instructions/`.
- Tiene el formato correcto: `*.instructions.md`.
- Incluye frontmatter YAML con `applyTo: "**"` para aplicar a todos los archivos.

### Métricas de este documento

- **Reglas incluidas inline**: 19 (01-18 y 21; las reglas 19 y 20 permanecen canónicas en `.clinerules/`)
- **Workflows incluidos**: 2 (lxc-docs, lxc-swap)
- **Secciones totales**: 22 (19 reglas inline + discovery + recovery + final notes)
- **Fuente**: `.clinerules/` directory
- **Formato**: Markdown con frontmatter YAML para VS Code native custom instructions

---

**End of Engineering Governance Instructions**  
*Generated from complete contents of .clinerules/ source files*  
*All mandatory controls, thresholds, exceptions, source references and authorization gates are available directly in this context.*