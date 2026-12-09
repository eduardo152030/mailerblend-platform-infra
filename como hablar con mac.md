# Cómo hablar con Mac

Guía práctica de **#312** para usar desde WSL la inferencia Qwen4 que ya se ejecuta en el Mac. `mac-ai` ofrece conversación y un coding agent local sin VS Code, entornos virtuales, contraseñas ni preparación manual diaria.

> **Transporte y seguridad:** se reutiliza el endpoint HTTP existente en la LAN, que no cifra el tráfico. Úsalo únicamente en la red local de confianza; no lo publiques, no abras puertos del router ni expongas la API a Internet. La autenticación sigue siendo obligatoria.

## 1. Qué hace

- `mac-ai chat`: conversación interactiva con streaming, contexto dentro de la sesión, prompts directos, multilínea, archivos y stdin.
- `mac-ai agent`: OpenCode ejecuta lectura, búsqueda, Git, archivos, comandos y tests **localmente en WSL** y envía únicamente inferencia al Mac.
- `mac-ai status`, `doctor`, `test` y `models`: diagnóstico y validación.
- La credencial local se reutiliza desde un archivo privado `0600`; nunca se imprime ni se guarda en Git.

## 2. Arquitectura

```text
┌──────────────────────── WSL: operaciones locales ────────────────────────┐
│ mac-ai chat / agent → archivos, Git, shell, tests y cwd actual           │
│        │                                                                 │
│        └── HTTP autenticado solo por LAN (sin cifrado)                   │
└──────────┬───────────────────────────────────────────────────────────────┘
           ▼
┌──────────────────────── Mac: solo inferencia ────────────────────────────┐
│ llama-server existente · 192.168.1.61:8080/v1 · Qwen4 · un slot          │
└───────────────────────────────────────────────────────────────────────────┘
```

No se copian repositorios al Mac, no se sincronizan workspaces y no se crean túneles, puertos ni servicios adicionales.

## 3. Hardware y modelo

- Apple M1 Pro, 32 GiB de memoria unificada.
- Modelo Qwen4-35B-A3B, cuantización UD-IQ4_XS y alias exacto `qwen4-35b-a3b-ud-iq4_xs`.
- Endpoint `http://192.168.1.61:8080/v1`; chat completions en `/v1/chat/completions`.
- Baseline congelado del 8 al 15 de diciembre de 2026: Thinking OFF, reasoning budget 0 y MTP OFF. La semana se dedica a tareas reales de ingeniería, no a más optimización de inferencia.
- Configuración del servidor: contexto 65536, batch 4096, micro-batch 1024, 8 threads, 1 slot, GPU layers 99, Flash Attention y KV q8_0/q8_0.
- El cliente limita el historial a 57 344 tokens estimados y la salida a 4096 tokens; MCA reserva 8192 tokens de contexto. No cambia los parámetros del servidor.
- El servidor declara visión habilitada. La capacidad declarada no equivale a una prueba visual ejecutada en cada cliente.

## 4. Instalación reproducible

Desde este worktree autorizado:

```bash
bash /home/jainer/work/mailerblend-platform-infra-mac-wsl-remote-ai/terraform/proxmox/scripts/mac-ai/install.sh
```

Instala `~/.local/bin/mac-ai`, el runtime OpenCode fijado en `1.19.6` y esta guía en `~/como hablar con mac.md`. No necesita `sudo`. Repetir el instalador es idempotente y conserva la configuración existente.

Si no existiera ninguna credencial autorizada, el instalador intenta reutilizar la configuración OpenAI-compatible de Cline para este mismo endpoint. Como último recurso solicita la clave **una sola vez sin mostrarla** y la guarda con modo `0600`. Nunca la pases como argumento ni la pegues en el historial o en una conversación.

Abre una terminal nueva tras una instalación que haya actualizado PATH. En la estación actual `~/.local/bin` ya está en PATH.

## 5. Primera conexión

```bash
mac-ai --version
mac-ai status
mac-ai doctor
mac-ai models
mac-ai test
```

`test` comprueba health, autenticación y modelo y realiza una inferencia real. No crea archivos de proyecto ni ejecuta herramientas del agente.

## 6. Comandos disponibles

| Comando | Función |
|---|---|
| `mac-ai chat` | Chat interactivo |
| `mac-ai chat "pregunta"` | Respuesta directa con streaming |
| `mac-ai chat --file prompt.md` | Prompt desde archivo |
| `cat prompt.md \| mac-ai chat` | Prompt desde stdin |
| `mac-ai agent` | Agente interactivo en el cwd |
| `mac-ai agent "tarea"` | Tarea directa en el cwd |
| `mac-ai agent --file task.md` | Tarea desde archivo |
| `cat task.md \| mac-ai agent` | Tarea desde stdin |
| `mac-ai agent --continue` | Continúa la sesión nativa local del directorio |
| `mac-ai agent --session SES_ID` | Reanuda una sesión nativa concreta |
| `mac-ai status` | Health, autenticación, modelos y agente |
| `mac-ai doctor` | Diagnóstico de dependencias y permisos |
| `mac-ai test` | Prueba real básica |
| `mac-ai models` | Modelos autenticados |
| `mac-ai help` | Ayuda |
| `mac-ai --version` | Versión del wrapper |

No existen comandos `connect` o `disconnect`: con HTTP directo no hay túnel que administrar.

## 7. Chat interactivo

```bash
mac-ai chat
```

Controles:

- `/multi`: inicia un prompt multilínea; `/end` en una línea nueva lo envía.
- `/reset`: borra el contexto de la conversación actual.
- `/exit` o `/quit`: termina.
- Ctrl-C durante una respuesta la cancela y conserva el contexto anterior; en el prompt cierra la sesión.

## 8. Preguntas directas

```bash
mac-ai chat "Hola Mac, ¿qué modelo estás utilizando?"
mac-ai chat "Explain Kubernetes network policies"
```

## 9. Prompts multilínea

```bash
mac-ai chat $'Analiza este diseño.\nIndica riesgos de seguridad.\nResume las acciones en una tabla.'
```

En modo interactivo:

```text
Tú> /multi
Primera línea del contexto.
Segunda línea con la pregunta.
/end
```

## 10. Archivos de prompt

```bash
printf '%s\n' 'Resume los requisitos y señala contradicciones.' > /tmp/prompt.md
mac-ai chat --file /tmp/prompt.md
mac-ai agent --file '/tmp/directorio con espacios/task.md'
```

## 11. Stdin y pipelines

```bash
cat prompt.md | mac-ai chat
printf '%s\n' 'Explica el flujo Git actual' | mac-ai agent
git diff | mac-ai chat
```

No combines un argumento directo con stdin: para enviar un archivo o pipeline como prompt, omite el argumento directo.

## 12. Coding agent interactivo

```bash
mac-ai agent
```

Ejemplos de instrucciones:

- «Lee este repositorio y explica su arquitectura».
- «Busca funciones sin tests y propón casos sintéticos».
- «Lee AGENTS.md y las .clinerules aplicables antes de trabajar».
- «Ejecuta los tests después de mi aprobación».

## 13. Desde cualquier directorio

```bash
cd ~
mac-ai chat "Hola Mac"

cd /tmp
mac-ai chat "Resume qué es WSL2"

cd '/tmp/proyecto con espacios'
mac-ai agent "Analiza el directorio actual"
```

El wrapper no contiene una ruta de proyecto fija. Archivos, Git, comandos y tests ocurren en el directorio desde el que se invoca.

## 14. Repositorios Git

```bash
cd ~/work/mailerblend-platform-infra
mac-ai agent "Lee AGENTS.md y las .clinerules aplicables; revisa git status y el diff sin modificar nada"
```

`git status` y `git diff` tienen permiso de lectura. `git push`, `git merge`, despliegues, Terraform apply/destroy y SSH están denegados por la configuración gestionada. Las reglas del repositorio y las autorizaciones del propietario siguen siendo obligatorias.

## 15. Lectura, cambios y aprobaciones

- Lecturas, glob y grep dentro del workspace están permitidos; credenciales y rutas externas están restringidas.
- Editar/crear archivos y ejecutar comandos ordinarios requiere aprobación en la interfaz interactiva.
- Una tarea directa no interactiva no ofrece un canal fiable para aprobar cambios: para escrituras o shell usa `mac-ai agent` interactivo.
- Web y accesos externos no se autorizan silenciosamente. No se habilita `--auto`, YOLO ni aprobación global.
- Los controles son de aplicación, **no un sandbox del sistema operativo**. Revisa cada comando y diff; comandos indirectos o herramientas nuevas requieren supervisión humana.
- `OPENCODE_CONFIG_CONTENT` reaplica la política gestionada con mayor precedencia. La prueba hostil confirmó que un `opencode.jsonc` de proyecto con permisos `allow` no cambia los `ask`/`deny` efectivos.

## 16. Sesiones nativas

OpenCode guarda sesiones locales con identificadores `ses_...` bajo `~/.local/share/opencode`. El evento estructurado de una ejecución muestra su `sessionID`.

```bash
mac-ai agent --continue
mac-ai agent --session ses_IDENTIFICADOR
```

`--continue` selecciona la última sesión del directorio. El chat ligero conserva contexto solo mientras está abierto y no ofrece resume persistente. Estas historias nativas son locales: no son memoria centralizada ni continuidad portable entre agentes.

## 17. Estado y diagnóstico

```bash
mac-ai status
mac-ai doctor
mac-ai models
mac-ai test
```

Un error 401 indica credencial rechazada; 429/503 suele indicar que el único slot está ocupado o el modelo no está disponible. El chat realiza reintentos breves y acotados sin aumentar slots.

## 18. Mac desconectado o suspendido

`status` mostrará `NO DISPONIBLE`; chat/agent explicarán que debes comprobar alimentación, LAN y el proceso existente de llama-server. No hay bucles de contraseñas ni prompts de autenticación. Reintenta cuando vuelva el servicio:

```bash
mac-ai status
```

## 19. Arranque y parada de inferencia

Este cliente **no arranca, para ni reinicia** el Mac. El ciclo de vida pertenece al `llm-agent.sh` ya instalado y requiere su procedimiento y autorización independientes. No ejecutes comandos en el Mac como parte del uso diario de `mac-ai`.

## 20. Conexión

La conexión se establece automáticamente en cada petición y el sistema operativo reutiliza la red según corresponda. No existe daemon, túnel ni proceso gestionado por `mac-ai`; por eso no hay operaciones manuales de arranque, parada o recuperación de túnel.

## 21. Autenticación sin exponer secretos

La estación actual reutiliza `/home/jainer/.config/mac-coding-agent/api-key` con modo `0600`. La configuración no sensible está en `~/.config/mac-ai/config.json`; OpenCode recibe una referencia `{file:...}`, no la clave como argumento. No ejecutes `cat` sobre esos archivos.

Para comprobar solo permisos:

```bash
stat -c '%a %n' ~/.config/mac-coding-agent/api-key ~/.config/mac-ai/config.json
```

## 22. Resolución de problemas

| Síntoma | Acción |
|---|---|
| `mac-ai: command not found` | Abre otra terminal y comprueba `command -v mac-ai`; debe existir `~/.local/bin` en PATH |
| HTTP 401 | Ejecuta `mac-ai doctor`; revisa la credencial local sin imprimirla y repite el instalador para renovarla |
| Mac no disponible | Comprueba LAN/energía y el servicio existente; después `mac-ai status` |
| 429/503 | Espera a que termine la otra inferencia; no aumentes slots |
| El agente pide aprobación | Revisa ruta/comando y aprueba solo la operación prevista |
| Una tarea directa no escribe | Usa el agente interactivo para autorizar la escritura |
| Contexto demasiado largo | Usa `/reset` o divide el prompt |

Diagnóstico completo:

```bash
mac-ai doctor
curl --connect-timeout 3 --max-time 5 -I http://192.168.1.61:8080/health
```

## 23. Actualización

Descarga o cambia a un commit revisado del repositorio y repite:

```bash
bash terraform/proxmox/scripts/mac-ai/install.sh
mac-ai --version
mac-ai doctor
```

El lockfile fija OpenCode. Una actualización de versión requiere cambio revisado; el wrapper desactiva la autoactualización del agente.

## 24. Desinstalación y rollback

Conservar configuración y credenciales:

```bash
bash terraform/proxmox/scripts/mac-ai/uninstall.sh
```

Eliminar además solo `~/.config/mac-ai`:

```bash
bash terraform/proxmox/scripts/mac-ai/uninstall.sh --purge
```

El desinstalador no toca `~/.config/mac-coding-agent`, Cline, proyectos, el Mac ni otras credenciales. Si el instalador tuvo que modificar Bash/Zsh, conserva una copia `~/.bashrc.mac-ai-backup-*` o `~/.zshrc.mac-ai-backup-*`; el desinstalador elimina únicamente su bloque gestionado.

Ornith-1.5 permanece disponible en el Mac como alternativa futura. Los backups y perfiles Ornith existentes se conservan como rollback; no se borran ni se reescriben sus evidencias. Volver a Ornith exige una operación de modelo autorizada y separada en el Mac: `mac-ai` nunca la ejecuta.

## 25. Limitaciones conocidas

- HTTP LAN sin cifrado: otras personas con acceso a la red podrían observar tráfico; no uses secretos en prompts.
- Un solo slot: peticiones simultáneas pueden esperar o recibir 429/503.
- Estimación local de tokens, no tokenizador exacto del modelo.
- El chat no tiene historial persistente; las sesiones OpenCode son nativas y locales.
- Los permisos del agente no sustituyen aislamiento OS, revisión humana ni gobernanza.
- Sin acceso macOS ni administración del servidor. Thinking OFF es el baseline operativo; no habilites Thinking/MTP ni ejecutes benchmarks desde este cliente.
- La evaluación operativa de siete días debe registrar resultados de ingeniería reales sin alterar el baseline congelado.

## 26. Memoria y continuidad futura

Las issues **#309** y **#311** pertenecen a la plataforma centralizada AI Memory & Continuity y quedan fuera de esta implementación. Puntos de integración futuros: ID de sesión OpenCode, cwd/proyecto, checkpoints y handoffs explícitos. No se comparte ni convierte la historia nativa, no se crean leases ni otro almacén central y no se promete continuidad entre agentes.

Fuentes técnicas y aceptación: `terraform/proxmox/docs/roadmap/planes/MAC-WSL-REMOTE-AI-PLAN.md` y `terraform/proxmox/docs/roadmap/evidence/mac-wsl-remote-ai-2026-12-07/`.
