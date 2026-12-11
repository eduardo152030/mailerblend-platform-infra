# 20 — Espera local determinista para agentes de ingeniería (INTERINA)

**Estado:** `APPROVED` — uso diario controlado para KIMI_MOONSHOT_AI supervisando MCA
(aprobado por el Product Owner el 2026-12-11 tras la integración del PR #383). No sustituye
la Regla 19 ni las guardas de seguridad vigentes. Detección confirmada de bucles/`STALLED` y
certificación de Codex permanecen pendientes.

## Regla vigente para supervisores (KIMI_MOONSHOT_AI / futuros; Codex pendiente de certificación)

Para esperar una tarea MCA lanzada mediante
`services/infra-agent-memory/bin/launch-mca-run.sh`, invocar únicamente el monitor local
aprobado en el worktree/repositorio:

```bash
services/infra-agent-memory/bin/wait-mca.sh <task-id> --run-dir <run-dir> --runtime <runtime>
```

- Usar el directorio privado (`0700`) proporcionado por el launcher. No usar polling
  `sleep + tail` ni leer logs de MCA mientras se espera.
- El presupuesto de espera es una ventana máxima de observación, nunca un tiempo mínimo: el
  monitor detecta la finalización del proceso por eventos (`pidfd`) o cada 5 s como máximo.
- **`EXITED` (exit 0):** inspeccionar `agent_exit_code` y verificar el resultado real y la
  evidencia del repositorio. `EXITED` no significa éxito de ingeniería.
- **`STILL_RUNNING` (exit 5):** la ventana máxima de observación (2700 s por defecto) venció o el
  monitor se interrumpió; **`process_state: "RUNNING"` indica que el agente sigue vivo y la tarea
  NO ha terminado**. La notificación `task.completed` de la herramienta del CLI solo indica que
  terminó el monitor: nunca la interpretes como finalización de la tarea salvo que `state` sea
  `EXITED`. En Kimi Code CLI 2.9.0, al lanzar `wait-mca.sh` en segundo plano
  (`run_in_background=true`, `disable_timeout=true`), pasa también `--background` para usar el
  presupuesto completo de la política (2700 s) en lugar del tope de primer plano de 295 s, y
  recibirás una única notificación sin despertares intermedios (1 turno de inferencia al completar).
  Si se usa primer plano, reinvocar el monitor sin análisis adicional y contar cada reinvocación
  comercial del supervisor. Nunca matar ni relanzar al agente.
- **`REPETITION_OBSERVED` (exit 3) o `IDLE` (exit 4):** solo se devuelven si una política
  explícita activa su escalado (desactivado por defecto); son observaciones, no pruebas de un
  bucle real ni de un proceso bloqueado (`STALLED`). Detener la espera y reportar la evidencia
  acotada al usuario.
- **`INVALID_EXIT` (exit 6) o `MONITOR_ERROR` (exit 7):** detener la espera y reportar el motivo
  (`reason_code`) sin leer logs sensibles al contexto comercial.
- **`USAGE` (exit 2):** corregir la invocación o configuración; no reintentar a ciegas.

Nunca terminar, reiniciar ni relanzar al agente desde esta regla. Nunca permitir que un
supervisor comercial tome el control silencioso de la tarea del agente local ni que se active un
fallback comercial automático. Esta versión interina no declara `STALLED` ni proporciona
continuidad gestionada (L3).

## Persistencia en AI-Memory

Guardar únicamente un resumen compacto por ejecución con `bin/wait-memory-report` (versión/hash
de política, estado de aprobación, duración, latencia de detección y métricas medidas). La copia
en AI-Memory nunca prevalece sobre la política canónica versionada en Git.
