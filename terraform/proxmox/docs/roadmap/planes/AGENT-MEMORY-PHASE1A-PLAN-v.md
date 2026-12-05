# Agent Memory y Continuity · Phase 1A

- Fecha de seguimiento: 5 de diciembre de 2026, Europe/Madrid.
- Fase de infraestructura: 7. Épica [#309](https://github.com/eduardo152030/mailerblend-platform-infra/issues/309).
- PR de revisión: [#310](https://github.com/eduardo152030/mailerblend-platform-infra/pull/310).
- Rama: `test/agent-memory-phase1a`. Worktree: `/tmp/mailerblend-agent-memory-phase1a`.
- Baseline: `052a2b5fe3c3c7ffd47873f41d39cc059bc5d542`.
- Run de laboratorio: `/tmp/agent-memory-1a`. Puerto exclusivamente loopback `127.0.0.1:49391`.

## Alcance y decisiones del propietario

AM-001 aprobado para PoC. AM-002 aprobado como principio de reconciliación.
AM-003 aprobado con condiciones de captura y recuperación segura.
AM-004 diferido a integración productiva. AM-005 aprobado como requisito
pendiente de validación dinámica. Candidato único ai-memory v3.7.2,
`cceb6591722c0fc3ff70aaabe245f101d97d5ea7`. Hindsight queda como referencia.
El futuro servicio parte de 2 vCPU, 2048 MiB RAM y 10 GiB persistentes.
No hay autorización de alta. Evaluar umbrales de 70% y 85% y crecimiento
separado de Git, SQLite, WAL, eventos, checkpoints, workstreams, handoffs,
logs y artefactos.

La aceptación exige T01–T15 con dos repositorios sintéticos y dos identidades,
sin extensiones propias ni infraestructura compartida. Phase 1B queda sujeta
a decisión separada. Los ensayos de agentes usan clientes reales.

## Artefactos y configuración reproducible

1. Descargar desde la [release](https://github.com/akitaonrails/ai-memory/releases/tag/v3.7.2),
   verificar SHA-256 antes de extraer y ejecutar. Binario Linux x86_64:
   `9949a2e5819e43b8adc7a553c9519d43d15319072e6243ad32448ccd904649d8`.
   Bundle de hooks: `4647731bd61d9dce33ef54fc3a694d62b590998a232815b9fa4ed98886b97926`.
2. Inicializar con `ai-memory init --data-dir "$LAB/data"`, en un directorio
   privado desechable y con entorno limpio. En el TOML generado establecer
   `embedding_provider = "none"` en la raíz y conservar LLM sin proveedor.
   Fijar `auto_improve.require_approval = true` y
   `auto_improve.scheduler.enabled = false`. Mantener solo los artefactos
   fijados y fuera de mecanismos de actualización.
3. Preparar bootstrap de root sintético desde el primer arranque mediante
   `AI_MEMORY_AUTH__INITIAL_ROOT_PASSWORD` solo en el entorno privado
   del proceso. Arrancar con `ai-memory serve --data-dir "$LAB/data"
   --transport http --bind 127.0.0.1:49391`. Quitar la variable del
   arranque posterior a la creación del root.
4. Crear `alpha` y `beta` mediante `user add-human --username NOMBRE --json`
   y emitir credenciales con `api-key add --username NOMBRE --label phase1a --json`.
   Redirigir el resultado a fichero privado. Crear los proyectos mediante
   la primera escritura de página de root. Usar `project access --workspace
   default --project NOMBRE --mode restricted` y `user grant --user NOMBRE
   --workspace default --project NOMBRE --level write`.
5. Crear dos repositorios con `git init` dentro del laboratorio. Para Codex
   0.166.0 usar un `CODEX_HOME` aislado y MCP Streamable HTTP con
   `url = "http://127.0.0.1:49391/mcp"` y
   `bearer_token_env_var = "PHASE1A_MEMORY_TOKEN"`. Exponer únicamente
   las herramientas requeridas. Para el ensayo de escritura se autoriza
   solo `memory_write_page` en ese MCP y con credencial del proyecto.
6. Kimi 2.9.0 se prepara con `npm install --prefix "$LAB/kimi-install"
   --ignore-scripts --no-audit --no-fund @moonshot-ai/kimi-code@2.9.0`.
   Integridad oficial: `sha512-E4S0jzSagEeaTvPXrE7VBgiZcKxo0XkXhry2hrfZVZFZ34BX0z9MFXNjGFwk0jPsENobfPzCrKhdyyvv/4lUEw==`.
   Iniciar desde un repo de prueba con `KIMI_CODE_HOME="$LAB/kimi-home"`.
   Para una clave Kimi Code autorizada, inyectar solo en el proceso
   `KIMI_MODEL_API_KEY`, `KIMI_MODEL_NAME=kimi-for-coding` y
   `KIMI_MODEL_BASE_URL=https://api.kimi.com/coding/v1`. Como alternativa
   de acceso interactivo, usar `/login` dentro del perfil desechable.
   Configurar MCP en ese home con credencial de proyecto que autorice leer
   el aprendizaje de Codex. Mantener `beta` fuera de `alpha` durante las
   comprobaciones de aislamiento. La lectura compartida para T04/T15 requiere
   un grant deliberado posterior o usar la identidad de ensayo de `alpha`.

## Variante de inferencia en la Mac

Los fixtures y el servidor de memoria permanecen en el laboratorio.
La Mac actúa solo como proveedor de inferencia de los clientes del ensayo.

- Fijar explícitamente `LOCAL_LLM_MODEL` en cada ejecución y validar
  que el ID de generación exista en el catálogo autenticado `/v1/models`.
  Si falta la variable o el ID, detener la prueba.
- Inyectar `LOCAL_LLM_BASE_URL` y `LOCAL_LLM_API_KEY` en el proceso
  desde la configuración privada. El endpoint y el token quedan fuera de Git.
- Codex usa un perfil desechable y `wire_api = "responses"`, con
  `env_key = "LOCAL_LLM_API_KEY"`. Seleccionar el modelo con
  `codex exec --ephemeral --json -m "$LOCAL_LLM_MODEL"` y el MCP
  configurado en el perfil sintético.
- Kimi usa un `KIMI_CODE_HOME` desechable y las variables
  `KIMI_MODEL_PROVIDER_TYPE=openai`,
  `KIMI_MODEL_NAME="$LOCAL_LLM_MODEL"`,
  `KIMI_MODEL_BASE_URL="$LOCAL_LLM_BASE_URL"` y
  `KIMI_MODEL_API_KEY="$LOCAL_LLM_API_KEY"`. Ejecutar
  `kimi -p "$PROMPT" --output-format stream-json`.
  Usar un segundo perfil sin MCP como control de T12.

## Repetición manual

- Memoria: en una sesión nueva de Codex, pedir `memory_write_page` en
  `default/alpha` con una palabra única y procedencia sintética. Cerrar la
  sesión. Abrir otra y buscar la palabra mediante `memory_query` en el
  mismo proyecto. Cotejar ID, contenido y procedencia.
- Continuidad: usar un perfil separado con hooks upstream revisados y
  confiados en el TUI de Codex. Crear y verificar un evento durante un
  workstream nativo mediante `ai-memory run --new phase1a-resume codex`.
  Interrumpir el proceso activo, registrar hora y confirmar ausencia de
  SessionEnd. Tras el lease, abrir el sucesor desde el mismo repo y con la
  identidad autorizada, recuperar el checkpoint y comprobar el trabajo
  pendiente contra el fixture. Confirmar que no hay dos reclamantes.
  Repetir con Kimi una vez autorizado su dispositivo.

## Rollback y publicación

Detener solo el proceso de ensayo, verificar que el puerto queda cerrado
y retirar los enlaces de autenticación del perfil desechable. Archivar
evidencia sanitizada y eliminar el runtime de ensayo cuando no sea necesario
para revisión. El rollback conserva los worktrees y perfiles ajenos.
Mantener el plan y la evidencia en Git. La publicación editorial canónica
queda sujeta al acceso de Content Agent y a la protección de CT633.

## Portabilidad de agentes y proveedores

El contrato funcional usa MCP para lectura y escritura y el ledger de
ai-memory para identidad de proyecto, checkpoints, claims y leases.
Codex y Kimi son clientes de referencia del ensayo. La selección de un
cliente o proveedor no cambia el modelo de datos ni el criterio de
aceptación.

- Compatibilidad de memoria: handshake MCP, alcance `workspace/project`,
  autenticación individual, lectura y escritura, y resultados verificables.
- Compatibilidad de continuidad: además de MCP, adaptación nativa del
  ciclo de vida e identidad de sesión, captura y checkpoint durante
  ejecución, sucesión con lease y prevención de doble ejecución.
- Un cliente con MCP y sin hooks puede operar memoria y handoffs
  explícitos. Para ofrecer recuperación gestionada debe superar sus
  propias pruebas de captura, checkpoint y reanudación.
- Evaluar futuros clientes por capacidades y por superficie concreta.
  Mantener el proveedor LLM como configuración del cliente y no exigir
  cuentas, SDK ni servicios de Codex o Kimi en el servidor de memoria.

### Puerta de continuidad portable

T06-P exige un checkpoint confirmado mientras la ejecución fuente
sigue activa. Verificarlo por interfaz soportada antes de SIGKILL.
El sucesor debe arrancar con perfil nuevo y recuperar por ID de
workstream y alcance de proyecto, manteniendo el lease, sin recibir
el transcript ni el ID de sesión del emisor. Validar estado del fixture
y ejecutar una sola vez el paso pendiente. Si upstream no expone
publicación activa, registrar el gap y llevar la decisión al propietario.

La compatibilidad se registra acumulativamente como **L1 memoria**,
**L2 handoff explícito** y **L3 continuidad gestionada**. Las pruebas
de inferencia local L05 Responses y L06 Chat Completions se validan
independientemente y mantienen selección explícita de
`LOCAL_LLM_MODEL`.
