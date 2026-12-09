# Mac–WSL Remote AI · plan de implementación

- **Issue:** [#312](https://github.com/eduardo152030/mailerblend-platform-infra/issues/312)
- **Estado:** IN PROGRESS · ejecución aprobada por el propietario
- **Ronda:** `implementation`
- **Base:** `a3ce2b7945ef1e5a0c6893cc650d9f8a7e20d796`
- **Rama:** `feat/mac-wsl-remote-ai`
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-mac-wsl-remote-ai`
- **Ámbito:** WSL `jainer@Jainer`; Mac únicamente como proveedor HTTP de inferencia

## Ronda `qwen4-sync` · 8 de diciembre de 2026

- **SHA inicial:** `6f22c982ff637a3ceb4fb31b0c7d348087e021c7`.
- **Autorización y alcance:** el propietario seleccionó Qwen4-35B-A3B UD-IQ4_XS como baseline operativo del 8 al 15 de diciembre. Actualizar los clientes WSL/Windows ya instalados y estas fuentes del instalador, sin reinstalar aplicaciones, cambiar el Mac, usar SSH/túneles, ejecutar benchmarks ni modificar Codex o Kimi_Moonshot AI.
- **Contrato:** alias exacto `qwen4-35b-a3b-ud-iq4_xs`, endpoint `http://192.168.1.61:8080/v1`, Thinking OFF, reasoning budget 0, MTP OFF, contexto 65536, entrada cliente 57344, salida 4096 y reserva 8192. Conservar credencial, streaming, visión declarada, tool calling, permisos, MCP, historias e identidad MCA.
- **Evidencia de decisión:** tres experimentos EvalPlus completos de 542 ejercicios cada uno. Thinking OFF obtuvo Combined Plus 80,81 % en 1 h 32 min; Unlimited 77,68 % en 5 h 55 min; Thinking 512 obtuvo 77,31 % en 3 h 59 min. No repetir benchmarks.
- **Criterios:** health/modelos autenticados, completion breve, ambos CLI, agente de solo lectura, herramientas reales en workspace aislado, Thinking OFF, VS Code/Cline, aislamiento comercial, preservación de rollback y documentación. GUI VS Code se distingue de validación de configuración.
- **Notificación:** obligación full_result persistida en `/home/jainer/work/mac-coding-agent-lab/QWEN4-OPERATIONAL-SYNC-2026-12-08.md`; evento terminal mediante EVA con estado DELIVERED e IDs.
- **Incidencia inicial:** TCP 8080 conecta, pero las primeras lecturas HTTP agotaron timeout sin bytes. Continuar solo cambios de cliente seguros y repetir sondas acotadas; ninguna acción Mac está autorizada.
- **Resultado estático:** clientes instalados y fuentes sincronizados; 14/14 tests, alias/contexto, VS Code/Cline, aislamiento y rollback PASS. Evidencia en `../evidence/mac-wsl-remote-ai-2026-12-08/QWEN4-SYNC.md`.
- **Bloqueo vivo superado:** el PO verificó health/auth/Qwen4 y chat exacto. Reanudación secuencial: MCA CLI PASS (`MCA_QWEN4_OK`), OpenCode Read PASS y tarea aislada con Read ×3, Write ×1, Bash ×1 y archivos exactos PASS. Solo partes text y modelo Qwen4 en la traza. VS Code GUI NOT_TESTED.
- **Integración:** SHA previo `992cd5643d76135f2d8f93ef807d2acff361b416`; `origin/main` `e1500e79a572e1375f7087554281dd756aedfb30`. Conflictos limitados a ROADMAP/CURRENT-STATUS/DECISIONS resueltos conservando ambos historiales completos. PO autorizó merge condicionado a aceptación y revisión independiente. Cierre #312 y notificación final quedan posteriores al merge.

## Alcance aprobado

Implementar e instalar `mac-ai` para chat y coding agent desde cualquier directorio WSL. Se reutilizan la credencial privada existente y los componentes funcionales de `mac-coding-agent`; OpenCode `1.19.6` es el primer candidato de agente y solo se acepta tras tool calling nativo y ejecución multi-step reales con Ornith.

La API autorizada es `http://192.168.1.61:8080/v1`, modelo `ornith-1-5-35b-a3b-ad-q4_k-iq4_xs`. No se modifica el Mac, Cline, llama-server, el modelo ni sus parámetros. No hay SSH, túneles, puertos adicionales, modelos nuevos ni otro servidor. La LAN HTTP no cifrada es una limitación aceptada y documentada; no se amplía su exposición.

## Implementación y verificaciones

1. Wrapper Python estándar para chat, gestión de conexión, diagnóstico e instalación; preserva argumentos, stdin, archivos, rutas y cwd.
2. Chat interactivo multi-turno con streaming, `/reset`, `/exit`, Ctrl-C y límites de contexto; una petición por proceso para preguntas, archivos o stdin.
3. Agente local en WSL con aprobación de escrituras/comandos, denegaciones reforzadas y descubrimiento verificado de AGENTS/.clinerules.
4. Instalador idempotente en `~/.local/bin`, sin sudo ni activación; copia de la guía en home y rollback sin borrar configuración por defecto.
5. Pruebas unitarias, workspaces sintéticos desechables, integración real Ornith y evidencia saneada en `docs/roadmap/evidence/mac-wsl-remote-ai-2026-12-07/`.
6. Guía práctica raíz `como hablar con mac.md`; publicación/enlace Outline conforme a regla 16 si existe acceso autorizado.
7. Cierre con ROADMAP/CURRENT-STATUS, diff diferencial y PR. La revisión independiente reforzada y aceptación del SHA final son puertas previas al merge.

## Matriz de aceptación

| Pruebas | Criterio |
|---|---|
| T01–T06 | Health, modelos autenticados, clave inválida rechazada, API directa, reconexión/idempotencia y ausencia de túneles |
| T07–T12 | Respuesta real, contexto, multilínea, archivo, stdin, streaming/cancelación |
| T13–T21 | Leer, buscar, crear/modificar con aprobación, shell/tests aprobados, Git, instrucciones y bloqueos |
| T22–T27 | Home, /tmp, dos proyectos, espacios, terminal nueva e idempotencia |
| T28–T34 | Mac/Cline preservados, secretos ausentes, single-slot, error de disponibilidad, documentación y rollback |

Cada caso se registra como PASS, FAIL, BLOCKED o NOT RUN con evidencia del runtime. Los tests simulados no sustituyen la aceptación real. No se repiten benchmarks ni se cambian slots para concurrencia.

## Riesgos y reversa

OpenCode puede permitir valores inseguros si su configuración de proyecto prevalece; se probará precedencia, ejecución indirecta y denegaciones antes de aceptarlo. Sus controles son de aplicación, no aislamiento del sistema operativo. La reversa retira únicamente launcher/runtime gestionados y conserva credenciales/configuración salvo purga explícita. No existe rollback del Mac porque no se modifica.

## Resultado

Implementado e instalado en la estación WSL real `mac-ai 1.0.0` con OpenCode `1.19.6`. Se reutilizó la credencial local modo 0600 sin mostrarla; Cline y Mac permanecieron intactos. Chat, archivos/stdin, tool calling nativo, multi-step, aprobaciones, denegaciones/escalación, cwd, terminal nueva, sesiones nativas, concurrencia y rollback tienen evidencia real.

- Aceptación: **34 PASS · 0 FAIL · 0 BLOCKED · 0 NOT RUN** bajo la arquitectura directa aprobada.
- Suite local: **12/12 PASS**.
- Evidencia: `docs/roadmap/evidence/mac-wsl-remote-ai-2026-12-07/ACCEPTANCE.md` y `SECURITY.md`.
- Guía: raíz `como hablar con mac.md` y copia instalada en home.
- Regla 16: publicación Outline **BLOCKED** por ausencia de token/MCP autorizado; no se reutilizaron credenciales desconocidas ni se omitió el registro.
- Riesgo residual adicional: clave preexistente detectada en `.bash_history`; no introducida por esta tarea, no impresa ni modificada. Saneado/rotación requieren acción separada.
- Siguiente paso: commit, PR, diff diferencial y revisión independiente reforzada. Merge y DONE quedan bloqueados hasta revisión y aceptación PO del SHA final.
