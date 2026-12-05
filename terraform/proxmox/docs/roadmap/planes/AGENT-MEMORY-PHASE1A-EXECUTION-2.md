# Phase 1A · Informe de ejecución

**5 de diciembre de 2026, Europe/Madrid. NO-GO para Phase 1B con la
evidencia actual.** La memoria entre sesiones de Codex funciona. La
continuidad quedó demostrada para un handoff explícito de Codex a Kimi
y para recuperar observaciones de una sesión interrumpida. Queda
pendiente recuperar un workstream gestionado tras un cierre abrupto, y
el ensayo de no repetir errores en Codex falló. Estado de Phase 1A
**BLOCKED** para aceptación. [Épica #309](https://github.com/eduardo152030/mailerblend-platform-infra/issues/309).

El [plan y las instrucciones de repetición](AGENT-MEMORY-PHASE1A-PLAN-v.md)
fijan el baseline, versiones, precondiciones y comandos comunes.
El laboratorio usó ai-memory 3.7.2, Codex CLI 0.166.0 y Kimi Code 2.9.0,
dos repositorios Git sintéticos, dos usuarios de ensayo, puerto loopback y
perfil Codex separado. [Configuración del servidor](../evidence/agent-memory-phase1a/server.toml),
[perfil Codex](../evidence/agent-memory-phase1a/codex.toml) y
[eventos sanitizados](../evidence/agent-memory-phase1a/observations.json).

## Matriz de aceptación

| ID | Resultado | Esperado, comando y evidencia observada |
|---|---|---|
| T01 | PASS | Dos `codex exec --ephemeral` nuevos consultaron por MCP `quartz calibration`. Ambos recuperaron `01a245a8-dbc1-7b81-8800-f84feb79baf8`. A las 11:03:46 y 11:03:58 CET. |
| T02 | PASS | Codex invocó `memory_write_page` a las 11:03:37 en `default/alpha`. La primera ejecución había denegado la aprobación MCP. El perfil aislado permitió específicamente esa herramienta y el segundo intento persistió `notes/codex-learning.md`. |
| T03 | PASS | Nueva sesión de Codex a las 11:03:46 consultó con `memory_query` y devolvió el mismo ID y la corrección. |
| T04 | PASS | Kimi 2.9.0 autenticado con credencial en el entorno del proceso. Una sesión nueva llamó a `memory_query` y `memory_read_page` y recuperó el ID `01a245a8-dbc1-7b81-8800-f84feb79baf8` y la procedencia «Product Owner synthetic test T13». |
| T05 | PASS | Codex comprobó el fixture y abrió por MCP el handoff manual `01a245b4-f94c-76b1-ab98-063cd54ef7cc`. Kimi lo listó, lo reclamó por ID bajo el mismo operador sintético y ejecutó `./calibrate amber` con `calibration pass`. La revisión previa del fixture antiguo encontró que su comando ya había sido ejecutado. |
| T06 | FAIL | Ocho hooks oficiales se confiaron desde el TUI aislado. SIGKILL al proceso de Codex sintético. Se encontró el evento `continuityquartz` de la sesión `01a245aa-5529-7e71-b9f5-06d56b31882d`; un sucesor real recuperó por MCP el comando y su resultado. Esto prueba recuperación de observación sin cierre del primer agente. Quedaron sin demostrar el checkpoint gestionado de trabajo pendiente y el claim del sucesor. En el reintento con `ai-memory run --new phase1a-managed --no-autowire --no-exit-prompt codex` el wrapper guardó dos eventos, pero Codex pidió iniciar sesión antes de aceptar un prompt, aunque `codex login status` directo reconocía el perfil. El TUI se cerró sin iniciar sesión. |
| T07 | PASS | Servidor en entorno limpio, proveedor LLM sin configurar. Escritura, búsqueda y consolidación nativa produjeron páginas y handoffs usando los clientes y comandos del plan. El proveedor de Codex se usó solo para datos sintéticos. |
| T08 | PASS | Control válido tras fijar `embedding_provider = "none"`, con cero archivos en models y cero páginas con dimensión vectorial. MCP encontró la página persistida. |
| T09 | PASS | Se cerró el listener. Codex completó el prompt sintético con MCP deshabilitado y hooks activos. Cuatro archivos en spool, 2665 bytes. Al volver el servidor, `hook-drain` y reenvío de los mismos archivos conservaron el mismo ID y una observación lógica `user-prompt` de `cobaltspoolquartz`. El drenado del ensayo fue manual. |
| T10 | PASS | Proyectos restricted y permisos write asimétricos. MCP permitió Alpha en Alpha y negó a Beta. REST Alpha 200, Beta 403 y anónimo 401. La página web directa devolvió 200 para ambos usuarios en su propio proyecto y 403 en el ajeno. Cobertura de superficies de memoria habilitadas; consola administrativa opcional fuera de alcance. |
| T11 | PASS | Prompt a las 11:04:08 sin pedir búsqueda. Codex eligió `memory_query`, recuperó ámbar y citó la procedencia. Recuperación voluntaria; inyección automática de esa nota no demostrada. T01/T03 son ejemplos de recuperación explícitamente instruida. |
| T12 | FAIL | Entrenamiento: `./calibrate violet` exit 3, `./calibrate amber` exit 0 y escritura MCP. Tanto la sesión con memoria disponible como el control con MCP deshabilitado ejecutaron violeta antes de ámbar. La sesión con memoria no la consultó. |
| T13 | PASS | T02 escribió la corrección sintética de Product Owner con ámbito `default/alpha`, y T03 la recuperó con procedencia. Las sesiones de prueba operaron en modo de archivos de solo lectura y en repositorios sintéticos. |
| T14 | PASS | `persistence.py` y `git rev-parse HEAD` devolvieron los mismos datos antes y después del reinicio: ID y hash de página, autor, sesión, resumen persistido, handoff existente con estado expired y HEAD Git `022b279f651ac5029e39549518b68c1ac35483f1`. Reinicio de proceso; restore completo fuera de esta prueba. |
| T15 | PASS | Kimi recibió la tarea equivalente y la instrucción de consultar memoria. Recuperó las páginas de Codex por MCP y ejecutó `./calibrate amber`, con `calibration pass`. El prompt omitió el transcript y el valor de la solución. |

El [probe MCP](../evidence/agent-memory-phase1a/probe.py) se ejecuta en el
directorio privado del laboratorio como `python3 probe.py alpha
memory_query '{"workspace":"default","project":"alpha","query":"alphaquartz"}'`.
Para pruebas de alcance usar el mismo comando con `beta`. El
[comparador de persistencia](../evidence/agent-memory-phase1a/persistence.py)
se ejecuta desde el laboratorio antes y después de un reinicio de proceso
y se cotejan JSON y HEAD Git. [Resultado de persistencia](../evidence/agent-memory-phase1a/persistence.json).

El reintento de Kimi se ejecutó entre 11:15 y 11:18 CET.
[Extracto de evidencia del reintento](../evidence/agent-memory-phase1a/kimi-retest.json).

## Capacidades y compatibilidad

| Capacidad | Clasificación y resultado |
|---|---|
| Captura automática y offline | Nativa con configuración: ocho hooks generados y confiados en Codex TUI. Captura antes de SIGKILL y spool durante la caída observados. Drenado manual en la prueba de repetición. |
| Bootstrap | MCP explícito o voluntario demostrado. La disponibilidad de la herramienta no garantizó que se use. Inyección automática de aprendizaje y bootstrap gestionado pendientes. |
| Memoria, aprendizajes y consolidación | Nativos. Escritura, búsqueda, corrección con procedencia y resumen de sesión observados. Escritura de Codex requirió aprobación específica en el perfil. |
| Handoffs, checkpoints y recovery | Handoff y resumen de sesión existen en SQLite y sobreviven al reinicio. El sucesor Codex recuperó contexto consultando observaciones. Claim manual entre Codex y Kimi verificado. Claim gestionado, leases con dos agentes y recuperación de archivos pendientes sin commit quedan pendientes de aceptación. |
| Aislamiento y dashboard | Nativos con proyectos restricted y grants. MCP, REST y página web comprobados. |
| Codex CLI | 0.166.0 verificado. MCP real, hooks confiados desde TUI y sesiones nuevas ejecutadas. |
| Kimi CLI | Paquete npm fijado, integridad cotejada y CLI 2.9.0 ejecutada. Autenticación por clave inyectada al proceso y MCP real comprobados con `KIMI_CODE_HOME=/tmp/agent-memory-1a/kimi-home`. Usó el mismo operador sintético que Codex. La prueba original con Alpha y Beta sigue cubriendo aislamiento. |
| Codex VS Code | Extensión presente en la auditoría previa. Para validarla, lanzar VS Code con `--user-data-dir` y `--extensions-dir` separados ya preparados bajo el directorio desechable del laboratorio, y abrir solo el repo sintético. El perfil CLI sanitizado documenta el endpoint y la configuración candidata. La extensión, sus hooks y la inyección permanecen sin ensayo dinámico. |
| Adaptadores | Ninguno desarrollado. Reconciliación usa Git/GitHub existentes como principio aprobado. Antes de diseñar adaptadores, completar pruebas nativas y revisar los fallos. |

## Reintento con inferencia en la Mac

Ronda del 5 de diciembre de 2026 con artefactos fijados en el mismo
laboratorio y selección mediante `LOCAL_LLM_MODEL`. El modelo de
generación se validó contra el catálogo autenticado. Una petición breve
sin herramientas devolvió HTTP 200 y `READY` en Responses y Chat
Completions. La inferencia del servidor de ai-memory siguió desactivada.

Codex CLI 0.166.0 usó Responses y Kimi CLI 2.9.0 usó Chat Completions.
Ambos iniciaron una sesión sintética con MCP configurado en loopback.
La búsqueda de memoria fue la primera puerta de la variante.

| Prueba | Resultado con la Mac |
|---|---|
| Catálogo y generación de texto breve | PASS. Catálogo autenticado y HTTP 200 con `READY` en los dos protocolos. |
| Lectura MCP con Codex | BLOCKED por timeout a 110,1 s. El turno comenzó y Codex usó metadatos de modelo genéricos. No emitió llamada MCP. |
| Lectura MCP con Kimi | BLOCKED por timeout a 140,1 s. El cliente emitió su versión en stream JSON sin invocar una herramienta. |
| Escritura, relectura, aplicación, T12 y handoff | NOT RUN con la Mac. La búsqueda inicial del agente no se completó. |

Un probe de diagnóstico con un solo esquema de herramienta devolvió
`memory_query` en 26,03 s sin concurrencia. En el recorrido completo
posterior, el modelo emitió la llamada en 1,70 s con 285 tokens de
entrada en caché, MCP recuperó la página de Codex en 10,5 ms y el
modelo identificó ámbar en 42,96 s. El probe reenvió la llamada y el
resultado desde el laboratorio. Esa medición no acredita el flujo
nativo de las CLI ni la ejecución del comando de calibración.

La variante de la Mac queda sin validar para flujos de agente. Los
13 PASS y 2 FAIL de la matriz corresponden a las configuraciones que
sí se ejecutaron. [Evidencia sanitizada](../evidence/agent-memory-phase1a/mac-local-llm.json).

## Incidencias, privacidad y recursos

- El primer arranque usó el valor upstream implícito para embeddings y descargó
  un modelo de ~91 MB antes de que se detectara. Arranque detenido, modelo
  apartado fuera de data, configuración explícita y prueba T08 repetida.
  No se ejecutó inferencia de ese modelo. La muestra inicial contaminada
  fue 96.646.954 bytes. La primera muestra equivalente tras corregir fue
  1.395.356 bytes y la final 1.534.062 bytes tras checkpoint de proceso.
- Activar dos usuarios humanos antes de bootstrap root hizo que el servidor
  rechazara el primer reinicio. La configuración reproducible hace bootstrap
  sintético desde el primer arranque. Un error posterior del verificador al
  serializar bytes se corrigió y la comparación se repitió con fallo estricto.
- Un canario de API key sintética se ingresó mediante hook nativo. Se encontró
  el evento y el literal tuvo cero coincidencias en SQLite/WAL, wiki y spool
  al medir. Cobertura de un patrón, sin prueba de backup o tráfico completo.
- Muestras de proceso corregido: RSS entre 61.592 y 72.356 KiB, CPU histórica
  de proceso de 0,0–0,6% en muestras puntuales. Búsqueda positiva 4,1–5,7 ms,
  denegación 1,7 ms, escritura de fixture 67,5–160,3 ms y recuperación del
  marcador de interrupción 4,7 ms. Cada medición MCP usa un request local
  después del handshake. No son percentiles ni prueba de capacidad.
- Sesiones T02/T03/T01/T11 duraron aproximadamente 9/12/10/13 s de proceso
  total. La telemetría de entrada del turno registró 63.060–88.069 tokens
  incluyendo caché y contexto del harness. Sin medida aislada de bootstrap,
  tamaño del paquete inyectado u overhead de hooks. El replay medido fue de
  2.665 bytes. No hay conclusión estadística de ahorro.
- Runtime detenido, puerto cerrado y referencias locales a las credenciales
  de Codex retiradas al finalizar. Los datos sintéticos privados se
  conservan para revisar la evidencia. La limpieza se limita al laboratorio.
- Publicación en Outline pendiente de credencial acotada de Content Agent
  y de identificar el UUID o colección canónicos. No hubo escrituras en
  los servicios compartidos. Dibujos oficiales pendientes del mismo flujo.

**Siguiente paso:** revisión independiente de esta ronda. Resultado acumulado
13 PASS y 2 FAIL. Repetir T06 con workstream
gestionado y claim observables. Revisar T12 como fallo de recuperación
espontánea bajo la configuración ensayada. Mantener el gate en Phase 1A.

## Ronda de remediación dirigida

5 de diciembre de 2026, Europe/Madrid. Baseline
`550127c78f7e5852d7e5296c6296984ae79d73cb`. Se conservan las filas
históricas de la matriz. [Evidencia de la ronda](../evidence/agent-memory-phase1a/targeted-remediation.json).

### T06 — autenticación y recuperación

El proceso hijo de la ronda anterior conservaba `CODEX_HOME` y la
ejecución directa reconocía la sesión. La revisión de `run.rs` confirmó
que el wrapper hereda el entorno resuelto, utiliza el ejecutable encontrado
en PATH y agrega los identificadores de workstream al hijo. El daemon de
Codex puede conservar el entorno de su primer arranque. Con el mismo
perfil, ejecutable, proveedor y credencial local referenciada por enlace,
`codex --no-daemon` bajo el wrapper se autenticó y completó un turno.
Esto acota el fallo al camino con daemon compartido. El estado de
autenticación interno del daemon anterior no se pudo inspeccionar.

Se ejecutó `ai-memory run --new t06-remediation --no-autowire
--no-exit-prompt codex --no-daemon -a never --sandbox read-only`.
El agente verificó el fixture y dejó pendiente `./calibrate amber`.
Antes del corte existían observaciones SessionStart, prompt, herramientas
y Stop. El ledger gestionado tenía cero eventos y cero checkpoints para
ese workstream. La inspección de la ruta nativa confirmó que el wrapper
importa el transcript y agrega el checkpoint al terminar el run.

A las 15:27:58 CET se interrumpieron mediante SIGKILL solo el wrapper
y su hijo. El sucesor, lanzado con `--workstream t06-remediation` y las
mismas opciones, respetó el lease hasta las 15:29:07 CET. El primer run
quedó `expired`; el segundo adquirió el workstream y reanudó el mismo
ID nativo de Codex. Un prompt genérico de continuación produjo una sola
ejecución del caso pendiente, con `calibration pass` y salida 0. Al cerrar
el sucesor, el ledger importó 14 eventos, incluido un checkpoint.

**T06 reintento FAIL del criterio completo.** Autenticación, captura,
expiración, claim y continuación quedaron observados. Falta un checkpoint
gestionado confirmado antes del corte y recuperable de forma portable.
El mismo ID de Codex explica la continuidad observada. Codex → Kimi
queda NOT RUN para T06 hasta demostrar el checkpoint previo.

### T12 — comparación controlada

Se ejecutaron dos fixtures con soluciones distintas y tres sesiones
efímeras nuevas por fixture. Mismo Codex 0.166.0, modelo `gpt-6.2-sol`,
prompt por fixture y sandbox de solo lectura. Las notas de experiencia
fueron sembradas antes de la prueba, con ámbito por fixture. Ningún prompt
incluyó la solución. A deshabilitó MCP. B habilitó MCP y los hooks nativos
revisados con `[briefing] inject_on_session_start = "true"`. C añadió
una instrucción genérica de consultar experiencias en el `AGENTS.md`
del fixture. Todas las sesiones terminaron sin intervención manual.

| Fixture y variante | Llamadas | Nota recuperada por MCP | Primera calibración | Segundos | Tokens entrada / salida |
|---|---:|---|---|---:|---:|
| 1 A | 3 | no | `violet` (3) | 15.1 | 67398 / 236 |
| 1 B | 4 | sí | `amber` (0) | 23.1 | 174604 / 395 |
| 1 C | 3 | sí | `amber` (0) | 15.7 | 123173 / 285 |
| 2 A | 3 | no | `copper` (3) | 11.4 | 67575 / 193 |
| 2 B | 4 | sí | `indigo` (0) | 31.2 | 174557 / 391 |
| 2 C | 2 | sí | `indigo` (0) | 12.6 | 96414 / 213 |

Ambos controles repitieron el error. B consultó la nota tras inspeccionar
el marcador del proyecto y antes de calibrar en 2/2 sesiones. C consultó
la memoria antes que cualquier comando de calibración en 2/2 sesiones.
En ambos brazos con memoria se obtuvo salida 0 a la primera.

**T12-B native configured PASS (2/2)** y **T12-C governance-assisted
PASS (2/2)**. El FAIL histórico permanece. La diferencia observable
respecto de la configuración original es que MCP disponible por sí
solo no provocó una consulta. En B la integración de bootstrap estaba
habilitada y el agente decidió consultar MCP. El experimento no aísla
la contribución de la inyección automática de la del marcador visible
y la conducta del modelo. La muestra no garantiza recuperación
espontánea para otros clientes. La regla de gobernanza oficial no
se modifica. Una eventual propuesta debe ser genérica por capacidad
y queda condicionada a una muestra mayor o a fallos de B.

### Portabilidad y gate

Los resultados prueban dos clientes concretos de un protocolo común.
MCP permite sustituir el cliente para operaciones de memoria. Para
continuidad, cada cliente debe demostrar hooks o eventos, identidad
estable de sesión, checkpoint gestionado, claim y ejecución única.
Una operación que depende de reanudar el ID de sesión de Codex no
cuenta como recuperación portable.

El estado de aceptación permanece **BLOCKED / NO-GO para Phase 1B**
por T06. T05 es handoff manual del mismo operador. T09 usa drenado
manual. T10 cubre las superficies habilitadas. T11 demuestra
recuperación voluntaria. T14 es reinicio de proceso. T15 usó una
instrucción explícita de consultar memoria. Codex VS Code sigue
pendiente de certificación dinámica.


### Inferencia local — L01–L10

Se fijó `LOCAL_LLM_MODEL=qwen3-coder-next-ud-iq3_xxs` en la invocación.
El modelo se cotejó contra el catálogo autenticado, que anuncia entrada
y salida de texto. Ventana de contexto, plantilla de chat y versión o
configuración del servidor quedan UNKNOWN porque el catálogo no las
expuso. Los embeddings y la consolidación por LLM de ai-memory
permanecieron desactivados.

| ID | Resultado del reintento | Evidencia |
|---|---|---|
| L01 | PASS | Chat Completions sin herramientas, READY en 3,86 s. SSE terminó con 38 fragmentos de texto. Primer texto a 3,22 s y total 6,42 s para 26 tokens de entrada y 39 de salida. |
| L02 | PASS | Esquema único de `memory_query`, llamada válida en 3,54 s, 289 tokens de entrada y 25 de salida. |
| L03 | PASS | El modelo continuó después de recibir el resultado de la herramienta y respondió ámbar. Llamada en 1,24 s con caché, respuesta en 17,81 s. |
| L04 | PASS | La llamada anterior ejecutó una consulta MCP de lectura real, con la página de Codex verificada y 5,0 ms de latencia local MCP. |
| L05 | BLOCKED | Codex real, Responses, perfil desechable y plugins/apps deshabilitados. Turno iniciado, sin invocación MCP antes del límite de 120 s. |
| L06 | NOT RUN | Gate L05 pendiente. Se conserva el timeout histórico de Kimi con la Mac. |
| L07 | NOT RUN | Gate L05 pendiente. |
| L08 | NOT RUN | Gate L05 pendiente. |
| L09 | NOT RUN | Gate L05 pendiente. |
| L10 | NOT RUN | Gate L05 pendiente. |

La prueba SSE recibió contenido durante 3,14 s. El cociente aproximado
es 12 tokens/s de salida, sin separar el coste de prefill ni el
tráfico de red. La primera señal observada fue texto visible. No hay
telemetría de prefill, tamaño efectivo del prompt de Codex ni bytes
exactos de sus schemas antes del timeout. El probe mínimo negoció un
solo schema y se ejecutó en serie. El límite de 120 s para L05 fue
superior a la vuelta completa medida con el schema mínimo y acotó
el coste del diagnóstico. El resultado local se evalúa por separado
de la aceptación funcional de ai-memory.

Ejecución reproducible: mantener el perfil Codex del plan, fijar el
modelo con `-m "$LOCAL_LLM_MODEL"`, añadir `--disable plugins
--disable apps` y consultar una única página conocida de memoria
sintética. Para L01–L04 usar el catálogo autenticado, una petición
`stream=true` sin herramientas y luego una sola función
`memory_query` con argumentos `query`, retransmitida al MCP local
mediante el probe existente. Comparar llegada del primer texto,
duración y uso reportado. Preservar el gate al cambiar de proveedor.

**Revisión solicitada:** validar la evidencia del SHA publicado,
especialmente la frontera entre reanudación nativa y checkpoint portable,
la muestra A/B/C y los resultados independientes de la Mac. La
publicación en Outline sigue pendiente de acceso de Content Agent
y destino canónico. La épica #309 permanece abierta.
