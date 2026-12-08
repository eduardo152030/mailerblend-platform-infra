---
applyTo: "**"
description: "Complete engineering governance rules for terraform/proxmox workspace - all 16 mandatory rules from .clinerules/ with full inline content"
---

# Engineering Governance — Complete Rules Reference

This file contains the COMPLETE CONTENTS of all governance source files from `.clinerules/`. All mandatory controls, thresholds, exceptions, source references and authorization gates are available directly in this native agent context.

**Source**: `/home/jainer/work/mailerblend-platform-infra/terraform/proxmox/.clinerules/`  
**Rules included**: 16 (01-16) + 2 workflow files  
**Revision**: Current as of session creation  

---

## Rule 01 — Reglas de acción directa y control de bucles

### §1 Política de ejecución directa

Ejecutar directamente las tareas solicitadas sin pedir confirmación adicional, salvo que la regla exija autorización explícita. No detener el trabajo para preguntar si se puede continuar; continuar hasta completar o encontrar un bloqueo real.

### §2 Verificación de uso de herramientas

Antes de usar una herramienta, verificar que está disponible y es apropiada para la tarea. Si una herramienta falla, intentar alternativas antes de reportar bloqueo. No repetir la misma llamada fallida más de 2 veces sin cambio de estrategia.

### §3 Política anti-bucle

- Máximo 2 verificaciones por criterio antes de pasar al siguiente paso.
- Máximo 3 intentos por error con estrategias diferentes.
- Si tras 3 intentos el error persiste, detener y reportar con formato `[FALLO DETECTADO]`.
- Registrar decisiones en `reasoning-content/` cuando sea relevante.

### §4 Formato de reporte de fallo

Cuando se detecte un fallo persistente:
```
[FALLO DETECTADO]
Herramienta: <nombre>
Error: <mensaje exacto>
Intentos realizados: <número>
Estrategias probadas: <lista>
Bloqueo: <descripción del bloqueo>
Siguiente paso sugerido: <acción recomendada>
```

### §5 Registro de decisiones

Registrar en `reasoning-content/` las decisiones técnicas relevantes durante la ejecución, incluyendo:
- Elecciones de arquitectura o implementación
- Workarounds aplicados
- Supuestos realizados
- Desviaciones del plan original

### §6 Principio IaC-only (referencia cruzada)

Ver Rule 08 para el principio completo. Ningún comando interactivo en producción; todo cambio debe ser declarativo y versionado.

---

## Rule 02 — Evitar bucles de lecturas con read_files

### §1 Restricción principal

Evitar el uso de `read_files` o `read_file` para explorar contenido extenso. En su lugar, usar comandos de terminal como:
- `sed -n 'X,Yp' archivo` para rangos específicos
- `rg` (ripgrep) para búsquedas de patrones
- `cat` para archivos pequeños conocidos
- `git diff` para cambios

### §2 Límite de intentos

Máximo 3 intentos con estrategias diferentes antes de reportar bloqueo. Si después de 3 enfoques distintos no se obtiene la información necesaria, detener y explicar el bloqueo.

### §3 Excepciones permitidas

Se permite `read_file` únicamente cuando:
1. El usuario lo solicita explícitamente.
2. Se trata de múltiples archivos pequeños con rutas absolutas conocidas (menos de 5 archivos, cada uno menor a 100 líneas).

### §4 Estrategias alternativas recomendadas

Para explorar código o configuración:
```bash
# Buscar definiciones
rg -n "def function_name|class ClassName" --type py

# Ver contexto alrededor de una coincidencia
rg -n -C 5 "pattern" archivo.py

# Contar ocurrencias
rg -c "pattern" archivo.py

# Listar archivos que contienen un patrón
rg -l "pattern" .
```

---

## Rule 03 — Flujo Git por tarea

### §1 Requisitos obligatorios por tarea

Cada tarea requiere:
1. **Worktree dedicado** creado desde la rama base actual.
2. **Rama dedicada** con nombre descriptivo de la tarea.
3. **PR vinculado** al issue o plan correspondiente.

### §2 Comandos de inicio obligatorios

Antes de cualquier modificación, ejecutar:
```bash
git rev-parse --show-toplevel    # Confirmar raíz del repositorio
git worktree list                 # Ver worktrees existentes
git status                        # Estado actual del working tree
git fetch origin main             # Obtener última versión de main
```

### §3 Worktree dedicado obligatorio

Para cualquier escritura (edición, creación, eliminación de archivos):
- Crear un worktree nuevo: `git worktree add ../worktree-nombre -b rama-tarea`
- Trabajar exclusivamente dentro de ese worktree.
- No modificar el directorio principal mientras hay tareas activas en worktrees.

### §4 Registro previo a implementación

Antes de editar archivos, registrar:
- **Alcance**: qué se va a modificar y por qué.
- **Evidencia**: referencias al plan, issue o decisión que justifica el cambio.
- **Estado**: estado actual del componente afectado.

### §5 Validación y cierre

Tras completar los cambios:
1. Validar según Rule 06 (cierre de tarea).
2. Publicar PR con descripción completa.
3. Enlazar al issue/plan usando `Closes #N` o `Part of #N`.
4. Generar artefacto diff según Rule 10.

### §6 Revisión e integración

La revisión independiente y la integración siguen el procedimiento de Rule 06. Ninguna integración sin autorización explícita del propietario.

---

## Rule 04 — Test/command loop prevention

### §1 Salida es autoritativa, no PIDs

El resultado de un comando (stdout/stderr, código de salida) es la fuente de verdad. No confiar en detección de procesos residuales como indicador de éxito o fracaso.

### §2 Nunca hacer polling indefinido

- Máximo 2 intentos de seguimiento después de un comando que parece colgado.
- Si tras 2 verificaciones el proceso sigue activo, asumir timeout y reportar.
- El resumen de salida del test tiene precedencia sobre la detección de procesos residuales.

### §3 Detección de finalización desde logs

Leer el log de salida para determinar si el comando terminó:
```bash
# Ver últimas líneas del log
tail -50 /path/to/log.file

# Buscar indicadores de finalización
grep -E "completed|finished|error|failed|success" /path/to/log.file
```

### §4 Comandos de larga duración con timeout

Limitar comandos potencialmente largos:
```bash
timeout 300 comando_largo    # Timeout de 5 minutos
timeout --signal=TERM 600 otro_comando   # Timeout de 10 minutos
```

### §5 Procesos residuales separados del resultado

Los procesos que quedan después de un comando son independientes del resultado del test:
- Un proceso residual NO implica fracaso del test.
- La ausencia de procesos NO implica éxito del test.
- Reportar ambos por separado si son relevantes.

### §6 Falsos positivos de `pgrep -f`

Advertencia: `pgrep -f` puede coincidir con cualquier proceso que contenga el patrón en su línea de comandos, incluyendo el propio grep o scripts auxiliares. Usar con cautela y verificar manualmente las coincidencias.

### §7 Cada comando debe aportar información nueva

No repetir el mismo comando esperando resultados diferentes. Si un comando ya se ejecutó y su salida está registrada, no volver a ejecutarlo sin una razón técnica válida (cambio de estado, corrección de parámetros, etc.).

### §8 Condición de escape del bucle

En el tercer intento fallido con la misma estrategia:
1. Detener la ejecución.
2. Cambiar completamente de enfoque.
3. Si no hay enfoque alternativo viable, reportar bloqueo con formato `[FALLO DETECTADO]`.

### §9 Nunca confiar en logs obsoletos o compartidos

Verificar que el log corresponde a la ejecución actual:
- Comprobar timestamp del archivo.
- Verificar que no hay otras ejecuciones concurrentes.
- Preferir logs generados en la sesión actual.

### §10 Preferir estado de salida real

Usar `$?` o `echo $?` inmediatamente después del comando para obtener el código de salida real, en lugar de inferirlo de la presencia/ausencia de texto en stdout/stderr.

---

## Rule 05 — Implementation plans

### §1 Ubicación obligatoria

Los planes de implementación deben residir en:
```
docs/roadmap/planes/
```

### §2 Nomenclatura

Formato: `UPPER-KEBAB-CASE` con prefijo de CT o servicio.
Ejemplos:
- `CT624-CPU-MONITORING.md`
- `INFRA-AUTH-INTEGRATION.md`
- `JOURNAL-EXPORTERS-ROLLOUT.md`

### §3 Un plan por feature

No crear planes duplicados para la misma funcionalidad. Antes de crear uno nuevo, verificar si ya existe un plan aplicable:
```bash
ls docs/roadmap/planes/ | grep -i "<palabra-clave>"
rg -l "<término-relacionado>" docs/roadmap/planes/
```

### §4 Los planes no se eliminan como efecto secundario

Un plan nunca se elimina como parte de la ejecución de otra tarea. Solo se marca como completado, obsoleto o reemplazado mediante edición explícita con justificación.

### §5 Contenido mínimo obligatorio

Todo plan debe incluir:
1. **Alcance**: qué cubre y qué excluye explícitamente.
2. **Criterios de aceptación**: condiciones verificables para considerar el plan completado.
3. **Pruebas requeridas**: tipos de pruebas necesarias (unitarias, integración, E2E, manuales).
4. **Ruta y versión del plan**: referencia completa al archivo y fecha de última actualización.

### §6 Desviaciones requieren aprobación

Cualquier desviación del plan original debe:
1. Documentarse en el propio plan o en una adenda.
2. Requiere aprobación explícita del propietario antes de ejecutarla.
3. No extender la autorización a otros componentes o fases.

### §7 Tareas solo de planificación

Cuando la tarea es únicamente crear o actualizar un plan:
- Entregar el documento de plan marcado como **"propuesto"**.
- No ejecutar cambios de infraestructura derivados del plan.
- Indicar claramente que requiere aprobación antes de la ejecución.

---

## Rule 06 — Cierre de tarea: commits, PR y revisión

### §1 Pasos de implementación

1. **Confirmar worktree**: verificar que se está en el worktree correcto con `git branch --show-current` y `pwd`.
2. **Comparar alcance**: diff entre estado inicial y actual para confirmar que solo hay cambios previstos.
3. **Preparar archivos**: revisar cada archivo modificado/creado/eliminado.
4. **Crear commits**: mensajes descriptivos en español o inglés según convención del proyecto. Un commit lógico por cambio coherente.
5. **Push**: publicar la rama al remoto.
6. **Generar artefacto diff**: según Rule 10.

### §2 Mecanismos de revisión independiente

Dos mecanismos disponibles:

**A) Revisión nativa de GitHub:**
- Crear PR desde la interfaz web o CLI (`gh pr create`).
- Solicitar reviewers automáticos o manuales.
- Esperar aprobación antes de integrar.

**B) Revisión técnica asistida por IA:**
- Generar reporte de revisión con análisis de:
  - Correctitud funcional
  - Seguridad
  - Rendimiento
  - Mantenibilidad
  - Cumplimiento de reglas de gobernanza
- El reporte debe incluir nivel de riesgo y recomendaciones.

### §3 Niveles de riesgo y controles

| Nivel | Descripción | Controles requeridos |
|-------|-------------|---------------------|
| **Low** | Cambios menores, sin impacto en producción | Revisión básica, auto-aprobación permitida |
| **Standard** | Cambios moderados, posible impacto limitado | Revisión independiente obligatoria, aprobación del propietario |
| **High** | Cambios significativos, infraestructura, seguridad | Revisión completa + pruebas + autorización explícita + plan de rollback |

### §4 Procedimiento de integración autorizada

Para integrar cambios (merge a main o despliegue):

1. **Referencia de tarea**: issue/plan vinculado.
2. **Reporte APPROVED**: resultado de revisión independiente favorable.
3. **SHA actual**: commit hash exacto a integrar.
4. **Hallazgos resueltos**: todos los comentarios de revisión atendidos.
5. **Checks pasados**: CI/CD verde si aplica.
6. **Autorización del propietario**: confirmación explícita en el chat para este alcance específico.

**Ninguna integración sin los seis elementos anteriores.**

---

## Rule 07 — Ruteo de workflows: keywords de swap de LXC

### §1 Disparadores

Las siguientes frases activan el workflow de swap de LXC:
- "aumentar swap de <service>"
- "subir swap CT<id>"
- "swap alert <service>"
- "alerta de swap <service>"
- "aumentar swap"
- "swap increase"

### §2 Workflow asociado

Estas frases mapean a: `.clinerules/workflows/lxc-swap.md`

Leer ese archivo completo antes de ejecutar cualquier paso del workflow.

### §3 STOP antes de `terraform apply`

Obligatorio detenerse y solicitar confirmación explícita del propietario antes de aplicar cualquier cambio con Terraform. No asumir aprobación previa.

### §4 SSH solo lectura con opciones estrictas

Para diagnósticos, usar SSH con:
```bash
ssh -o UserKnownHostsFile=$HOME/.ssh/known_hosts \
    -o StrictHostKeyChecking=yes \
    -o BatchMode=yes \
    usuario@host "comando_solo_lectura"
```

Nunca deshabilitar verificación de host ni usar `UserKnownHostsFile=/dev/null`.

### §5 Solo terraform apply dirigido

Usar exclusivamente:
```bash
terraform apply -parallelism=1 -target=proxmox_virtual_environment_container.svc["<service>"] tfplan-swap-<CT>
```

Nunca `apply` general ni `make deploy-all`.

### §6 Swap aplicado en caliente

El aumento de swap se aplica sin reiniciar el CT. Verificar con `pct config <CT>` y `free -m` dentro del contenedor.

### §7 Ambigüedad servicio/CT

Si el servicio o CT no está claro, **preguntar antes de ejecutar**. No asumir ni deducir sin evidencia en inventario.

---

## Rule 08 — Principio IaC-only

### §1 Declarativo y versionado obligatorio

Todos los cambios de infraestructura deben ser:
- **Declarativos**: definidos en archivos Terraform, YAML o scripts versionados.
- **Versionados**: bajo control de Git con historial de cambios.
- **Reproducibles**: cualquier cambio puede recrearse desde el estado declarativo.

### §2 Comandos prohibidos en producción

Está estrictamente prohibido:
- `pct shell` — acceso interactivo al contenedor
- `ssh <service>` — conexión SSH directa a servicios (excepto diagnósticos read-only con opciones estrictas)
- `docker exec` — ejecución dentro de contenedores Docker
- `vim`, `nano`, `emacs` — editores interactivos en servidores
- `systemctl restart/stop/start` — gestión directa de servicios (debe ser vía Terraform o scripts versionados)
- `pct setcfg` — modificación directa de configuración LXC
- `qm set` imperativo — cambios directos en VMs

### §3 Mecanismos requeridos

Para cualquier cambio:
1. **Terraform declarativo**: modificar archivos `.tf` o `.tfvars`.
2. **Scripts versionados**: si se requiere automatización, el script debe estar en `scripts/` y bajo control de versiones.
3. **terraform plan antes de apply**: siempre generar y revisar el plan.
4. **Parámetros de seguridad**: `-parallelism=1 -target=<recurso-especifico>` para cambios acotados.

### §4 Excepción: diagnósticos read-only

Se permite SSH para lecturas siempre que:
- Use opciones estrictas (`UserKnownHostsFile`, `StrictHostKeyChecking=yes`, `BatchMode=yes`).
- Los comandos sean exclusivamente de lectura (`cat`, `grep`, `pct config`, `free`, `df`, etc.).
- No modifique ningún estado.

### §5 Verificación post-cambio obligatoria

Tras cualquier cambio:
1. Verificar que el recurso refleja la configuración esperada.
2. Ejecutar segundo `terraform plan` para confirmar idempotencia (sin cambios pendientes).
3. Documentar la verificación con evidencia (salida de comandos, timestamps).

---

## Rule 09 — Ruteo de workflows: keywords de documentación de LXC

### §1 Disparadores

Las siguientes frases activan el workflow de documentación de LXC:
- "documentar CT<VMID>" (ej: "documentar CT611")
- "documentar <service>"
- "crear ficha de <service>"
- "actualizar la ficha de <service>"
- "sincronizar Notes de <service>"

### §2 Workflow asociado

Estas frases mapean a: `.clinerules/workflows/lxc-docs.md`

Leer ese archivo completo antes de ejecutar cualquier paso.

### §3 Leer workflow y runbook secciones 1-2 antes de ejecutar

Antes de cualquier acción:
1. Leer `.clinerules/workflows/lxc-docs.md` completo.
2. Leer `docs/runbooks/LXC-DOCUMENTATION-PROCESS.md` secciones 1 y 2.
3. Confirmar comprensión del flujo antes de proceeding.

### §4 Si el validador devuelve BLOCKED, detener sincronización

Si algún paso de validación retorna `BLOCKED`:
- Detener inmediatamente la sincronización.
- Reportar la causa exacta del bloqueo.
- No continuar con pasos subsiguientes sin resolución.

### §5 SSH solo lectura estricto

Igual que Rule 07 §4: opciones estrictas obligatorias, comandos solo de lectura.

### §6 Aplicar solo binario acotado/validado/autorizado según §6

El script de sincronización (§6.1 del workflow) debe:
- Estar acotado a un CT específico.
- Haber pasado validación previa.
- Tener autorización explícita para su ejecución.
- Usar el informe generado por el script, no inventar resultados.

### §7 Deducir CREATE/UPDATE desde existencia de ficha

- **CREAR**: si falta `docs/inventory/<CT>-LXC-INVENTORY.md`.
- **ACTUALIZAR**: si la ficha ya existe.
- Verificar datos reales mediante §3 paso 2 del runbook antes de proceeding.

---

## Rule 10 — Diff diferencial de revisión

### §1 Artefacto diff obligatorio por tarea con cambios

Cada tarea que produzca cambios debe entregar un archivo `.diff` junto con su PR.

### §2 Registrar SHA inicial antes de editar

Antes de cualquier modificación:
```bash
git rev-parse HEAD > /tmp/start-sha-$(date +%s).txt
# O registrar en reasoning-content/
echo "SHA inicial: $(git rev-parse HEAD)" >> reasoning-content/session-notes.md
```

### §3 Generar artefacto después del último commit

```bash
git diff <sha-inicial>..HEAD > reasoning-content/Diff/<tarea>-$(date +%Y%m%d-%H%M%S).diff
```

### §4 Guardar en reasoning-content/Diff/ con nombre basado en timestamp

Formato de nombre: `<identificador-tarea>-YYYYMMDD-HHMMSS.diff`

Ejemplo: `ct624-cpu-fix-20260115-143022.diff`

### §5 Excepción sin commit: preservar baseline, limitar diff a archivos de la ronda

Si no se hizo commit (cambios solo en working tree):
- Preservar el SHA base registrado.
- Limitar el diff a los archivos modificados en esta ronda:
```bash
git diff -- <archivos-modificados> > reasoning-content/Diff/<tarea>-round.diff
```

### §6 Reporte de revisión según Rule 06

El artefacto diff se incluye como parte del reporte de revisión descrito en Rule 06. Debe estar disponible para el revisor independiente.

---

## Rule 11 — Creación y trazabilidad de issues

### §1 Lectura previa obligatoria

Antes de crear un issue:
1. Leer `AGENTS.md` (reglas del workspace).
2. Leer `docs/roadmap/ROADMAP.md` (fases y tareas).
3. Leer `docs/roadmap/CURRENT-STATUS.md` (estado vigente).

### §2 Buscar issues existentes antes de crear

```bash
gh issue list --search "<palabras-clave>" --state all
rg -i "<término-relacionado>" docs/roadmap/
```

Si ya existe un issue aplicable, comentar en él en lugar de crear uno nuevo.

### §3 Elegir tipo/prefijo/label desde taxonomía existente

Usar la taxonomía ya establecida en el repositorio:
- Prefijos: `INFRA-`, `CT<numero>-`, `SERVICE-`, etc.
- Labels: revisar issues existentes para mantener consistencia.
- Tipo: bug, feature, task, documentation (según convención del proyecto).

### §4 Crear con formulario GitHub o CLI

Opción A — Formulario web:
```
https://github.com/<owner>/<repo>/issues/new
```

Opción B — CLI:
```bash
gh issue create \
  --title "<título-descriptivo>" \
  --body "<cuerpo-del-issue>" \
  --label "<labels>" \
  --assignee "<usuario>"
```

### §5 Verificar con `gh issue view`

Tras crear, verificar:
```bash
gh issue view <número>
```

Confirmar que título, cuerpo, labels y asignados son correctos.

### §6 Plantilla de cuerpo del issue

El cuerpo debe incluir:
```markdown
## Resumen
<descripción breve>

## Contexto
<información relevante, enlaces a planes/runbooks>

## Alcance
<qué incluye y qué excluye>

## Criterios de aceptación
<condiciones verificables>

## Clasificación
<Tipo, prioridad, fase del roadmap>
```

### §7 Vinculación con `Closes #N` o `Part of #N`

- **`Closes #N`**: el PR satisface completamente el issue N. Al mergearse, cierra el issue automáticamente.
- **`Part of #N`**: el PR contribuye parcialmente al issue N. El issue permanece abierto hasta completarse totalmente.

---

## Rule 12 — Autorización expresa para recursos de AWS

### §1 Prohibición estricta sin autorización

Está **estrictamente prohibido** crear, modificar o destruir recursos de AWS sin autorización explícita y específica del propietario en el chat.

Esta prohibición aplica a **todas las rutas**:
- Terraform (`aws_*` resources)
- CLI de AWS (`aws ec2 run-instances`, `aws s3 mb`, etc.)
- SDKs (boto3, @aws-sdk/*, etc.)
- CloudFormation
- CDK
- Scripts personalizados
- Cualquier otro mecanismo

### §2 Acciones permitidas sin autorización

Las siguientes acciones NO requieren autorización:
- Leer código/configuración existente.
- `terraform plan` (solo simulación, no crea recursos).
- `terraform validate` (validación sintáctica).
- `terraform fmt` (formateo).
- Comandos AWS de solo lectura: `aws ec2 describe-*`, `aws s3 ls`, `aws sts get-caller-identity`, etc.

### §3 Gate de autorización

Antes de cualquier acción que cree/modifique/destruya recursos:
1. **Explicar**: qué recurso, en qué cuenta, región, costos estimados.
2. **Detenerse** y esperar respuesta del propietario.
3. **Esperar** la palabra "autorizo" o equivalente explícito.
4. **Solo entonces** proceeding con la acción autorizada.

### §4 Autorización acotada a la acción específica

La autorización es válida **solo para la acción descrita**. No extiende permiso a:
- Otros recursos similares.
- Otras regiones o cuentas.
- Fases posteriores del mismo proyecto.
- Acciones de rollback no mencionadas.

Cada nueva acción requiere nueva autorización explícita.

---

## Rule 13 — CT637: Official Shared QA Environment

### §1 Identificación del entorno

**CT637** (`infra-sistenovo-qa`) es el entorno oficial compartido de QA y aceptación.

**Usuarios incluidos**: propietario, desarrolladores, operadores, revisores, agentes IA, runners CI/CD.

### §2 Arquitectura

Docker Compose con los siguientes componentes:
- PostgreSQL (base de datos)
- GoTrue/JWT (autenticación — ver Rule 14)
- CRMAPI (API del CRM)
- Frontends (aplicaciones web)
- n8n (automatización/workflows)
- Redis (caché/colas)
- Workers (procesamiento en background)
- Mailpit (smtp de prueba — ver Rule 15)
- Otros servicios según proyecto

### §3 Proyectos existentes en CT637

- `sistenovo-crm-qa` — QA del CRM
- `lss-integrated-qa` — QA integrado LSS
- `lss-migration-rehearsal` — Ensayo de migración LSS
- `lxc-monitoring` — Monitoreo de LXCs

### §4 Uso por defecto para integración/E2E

CT637 es el entorno **por defecto** para:
- Pruebas de integración con componentes reales.
- Pruebas E2E end-to-end.
- Validación de flujos completos.
- Aceptación de funcionalidades.

Los proveedores externos se simulan (no conectar servicios productivos reales).

### §5 Orden de descubrimiento

Antes de trabajar en CT637:
1. **Inventario**: `inventory/services/` para identificar el CT.
2. **Runbook**: `docs/runbooks/CT637-SHARED-QA.md` para procedimientos.
3. **Docs**: documentación específica del proyecto en CT637.
4. **Acceso**: verificar credenciales y conectividad.
5. **Estado**: comprobar que los servicios están operativos.

### §6 Procedimiento estándar antes/durante/después

**Antes:**
- Verificar estado de servicios (`docker compose ps`).
- Comprobar health checks.
- Registrar estado inicial.

**Durante:**
- Ejecutar pruebas dentro del alcance autorizado.
- Documentar resultados con evidencia.
- No modificar configuración sin autorización.

**Después:**
- Restaurar estado original si se hicieron cambios.
- Verificar que no quedaron residuos.
- Documentar resultados y limpiar artefactos de prueba.

### §7 Autonomía desarrollador/agente dentro del alcance QA

Dentro de una tarea de QA explícitamente autorizada:
- Se puede ejecutar cualquier prueba necesaria.
- Se pueden crear datos de prueba sintéticos.
- Se pueden reiniciar servicios de QA si es necesario para las pruebas.
- **No** se puede modificar configuración productiva.
- **No** se puede acceder a datos reales sin autorización.

### §8 Procedimiento de incorporación de nuevo proyecto (10 pasos)

1. Definir alcance y requisitos del nuevo proyecto.
2. Crear archivo `docker-compose.<proyecto>.yml` en CT637.
3. Configurar variables de entorno y secretos.
4. Levantar servicios: `docker compose -f docker-compose.<proyecto>.yml up -d`.
5. Verificar health checks y conectividad.
6. Ejecutar pruebas de humo (smoke tests).
7. Documentar en `docs/inventory/` o runbook correspondiente.
8. Registrar en `CURRENT-STATUS.md`.
9. Notificar a interesados.
10. Marcar como disponible para uso QA.

### §9 Verificaciones de concurrencia/capacidad

Antes de agregar un nuevo proyecto a CT637:
- Verificar recursos disponibles (CPU, RAM, disco).
- Comprobar que no hay conflictos de puertos.
- Evaluar impacto en proyectos existentes.
- Documentar la evaluación.

### §10 Trazabilidad de artefactos a commit SHA

Todo artefacto generado en CT637 (logs, reportes, screenshots) debe:
- Estar asociado al commit SHA del código probado.
- Incluir timestamp y versión del entorno.
- Guardarse en ubicación trazable (`reasoning-content/` o similar).

### §11 Privacidad de datos de prueba

- **Por defecto**: datos sintéticos/ficticios.
- **Prohibido**: usar datos reales de producción sin autorización explícita.
- Si se requieren datos realistas, anonimizarlos primero.
- Documentar el origen de los datos de prueba.

---

## Rule 14 — CT639: Official Centralized Authentication

### §1 Obligatoriedad de infra-auth

**CT639** (`infra-auth`) es **obligatorio** para toda autenticación e identidad en la plataforma.

Cualquier servicio que requiera autenticación DEBE usar `infra-auth` como proveedor centralizado. No se permiten mecanismos alternativos sin autorización explícita del propietario.

### §2 Prohibiciones sin autorización

Está prohibido sin autorización expresa:
- Levantar otra instancia de GoTrue/Supabase Auth.
- Usar Keycloak, Authentik, Auth0 u otros IdP.
- Almacenamiento personalizado de contraseñas.
- Login/recuperación de contraseña independiente.
- Bases de datos de identidad duplicadas.
- Autoridades de firma JWT independientes.
- Eludir `infra-auth` mediante manipulación directa de PostgreSQL.
- Exponer endpoints de administración sin protección.

### §3 Detalles del servicio

| Campo | Valor |
|-------|-------|
| **CT** | 639 |
| **Nombre** | infra-auth |
| **IPv4** | 192.168.1.75/24 |
| **Software** | Supabase GoTrue v2.197.0 |
| **Base de datos** | PostgreSQL 16.11 |
| **HTTPS** | Vía proxy CT109 |
| **SMTP** | Vía CT632 (infra-mail) |
| **Monitoreo** | CT610 |

### §4 Requisitos de integración (10 pasos)

Para integrar un servicio nuevo con `infra-auth`:

1. **Solicitar cliente OAuth**: registrar la aplicación en GoTrue admin API.
2. **Configurar redirect URIs**: especificar URLs permitidas para callbacks.
3. **Obtener credenciales**: client_id y client_secret (almacenar seguros).
4. **Implementar flujo OAuth**: usar librería estándar (OAuth2/OIDC).
5. **Configurar verificación JWT**: validar tokens usando la clave pública de GoTrue.
6. **Manejar refresh tokens**: implementar renovación automática.
7. **Gestionar sesiones**: mantener estado de sesión del usuario.
8. **Probar flujo completo**: login, logout, refresh, error handling.
9. **Documentar integración**: actualizar runbook y documentación del servicio.
10. **Registrar en inventario**: añadir referencia a infra-auth en YAML del servicio.

### §5 Seguridad

- **Nunca exponer** secretos de firma JWT (private keys).
- **Preservar contrato de producción**: no modificar configuración existente sin autorización.
- **Separación QA**: las pruebas de autenticación se hacen en CT637 según Rule 13, no en producción.
- **Rotación de credenciales**: seguir procedimiento documentado si es necesario.

### §6 Separación QA según Rule 13

Las pruebas que involucren autenticación deben:
- Usar instancias de QA en CT637 cuando sea posible.
- No crear usuarios de prueba en producción.
- No modificar configuración de producción para pruebas.
- Limpiar datos de prueba después de cada sesión.

### §7 Consumidores existentes

Servicios que ya integran con `infra-auth`:
- **CRM UI/CRMAPI**: frontend y API del CRM.
- **EVA UI/API**: interfaz y API de EVA.
- **Outline Dex/OIDC**: preserved (configuración existente mantenida).

Cualquier nuevo consumidor debe seguir el procedimiento de integración de §4.

---

## Rule 15 — CT632: Official Centralized Email and SMTP Relay

### §1 Obligatoriedad de infra-mail

**CT632** (`infra-mail`) es **obligatorio** para todo correo saliente compatible en la plataforma.

Cualquier servicio que necesite enviar emails DEBE usar `infra-mail` como relay centralizado. No se permiten conexiones directas a proveedores externos sin autorización.

### §2 Prohibiciones sin autorización

Está prohibido sin autorización expresa:
- Levantar otro relay SMTP de producción.
- Conexiones SMTP directas a proveedores externos (SES, SendGrid, Mailgun, etc.).
- Integraciones separadas con cada proveedor.
- Duplicar credenciales SMTP en múltiples servicios.
- Relay anónimo (sin autenticación).
- Deshabilitar verificación TLS.
- Eludir restricciones de remitente.
- Exponer el relay privado a Internet.
- Enviar correos reales desde entornos de desarrollo/QA.

### §3 Detalles del servicio

| Campo | Valor |
|-------|-------|
| **CT** | 632 |
| **Nombre** | infra-mail |
| **IPv4** | 192.168.1.65 (DHCP) |
| **Puerto SMTP** | TCP 587 |
| **Seguridad** | STARTTLS obligatorio |
| **Autenticación** | Dovecot SASL PLAIN/LOGIN después de TLS |
| **CN certificado** | infra-mail |
| **CA** | Interna (certificado autofirmado o CA interna) |

### §4 Procedimiento de incorporación de consumidor

Para que un servicio nuevo use `infra-mail`:

1. **Solicitar credenciales**: generar usuario SMTP específico para el servicio.
2. **Configurar cliente SMTP**: apuntar a 192.168.1.65:587 con STARTTLS.
3. **Autenticar**: usar credenciales proporcionadas (SASL PLAIN/LOGIN).
4. **Configurar remitente**: usar dirección autorizada para el servicio.
5. **Probar envío**: enviar correo de prueba a Mailpit (QA) o destino autorizado.
6. **Manejar errores**: implementar reintentos y logging appropriately.
7. **Documentar integración**: actualizar runbook y documentación del servicio.
8. **Registrar en inventario**: añadir referencia a infra-mail en YAML del servicio.

### §5 Abstracción del proveedor upstream

Los consumidores **nunca** deben conocer detalles del proveedor upstream:
- No hardcodear dominios de SES/SendGrid/etc.
- No gestionar API keys de proveedores externos.
- No cambiar de proveedor sin pasar por infra-mail.
- La abstracción permite cambiar upstream sin impacto en consumidores.

### §6 Seguridad

- **Privilegio mínimo**: cada servicio tiene solo los permisos necesarios.
- **Identidades revocables independientemente**: cada consumidor puede ser deshabilitado sin afectar otros.
- **Referencias de credenciales privadas**: almacenar en `/etc/infra-mail/private/` (no en repositorio).
- **Rotación de credenciales**: procedimiento documentado para renovación periódica.

### §7 Semántica de entrega/reintentos

Distinguir claramente los estados:
- **Generado**: el servicio creó el email.
- **Enviado al relay**: el email fue aceptado por infra-mail.
- **En cola**: el email está en la cola de infra-mail esperando procesamiento.
- **Aceptado por upstream**: el proveedor externo aceptó el email.
- **Entregado**: el destinatario recibió el email (si hay confirmación).
- **Fallido**: occurred error en cualquier etapa.

Cada estado debe ser loggeable y monitoreable.

### §8 QA solo vía Mailpit

Para pruebas en entornos de desarrollo/QA:
- **Únicamente** usar Mailpit como destino.
- **Nunca** enviar correos reales a destinatarios externos.
- Mailpit captura los emails sin entregarlos realmente.
- Configurar el cliente SMTP para apuntar a Mailpit en lugar de infra-mail en QA.

### §9 Correo de negocio vs alertas de infraestructura

- **Correo de negocio**: transaccional, notificaciones a usuarios, recuperación de contraseña → vía `infra-mail` (CT632).
- **Alertas de infraestructura**: Prometheus → Alertmanager → Telegram → canal separado, NO pasa por infra-mail.
- Mantener separados ambos canales para evitar mezclar responsabilidades.

### §10 Relación con infra-auth (Rule 14)

`infra-mail` y `infra-auth` son servicios complementarios:
- `infra-auth` puede usar `infra-mail` para envío de correos de verificación/recuperación.
- Ambos siguen el mismo patrón de servicio centralizado obligatorio.
- Las integraciones deben coordinarse para evitar dependencias circulares.

---

## Rule 16 — Official Centralized Knowledge & Documentation Platform

### §1 Plataforma de conocimiento (CT633-635)

La plataforma de conocimiento y documentación utiliza tres contenedores:
- **CT633**: Outline (documentación colaborativa)
- **CT634**: Draw.io (diagramas)
- **CT635**: PlantUML (diagramas reproducibles desde código)

### §2 Descubrimiento

Antes de trabajar con la plataforma:
1. **QUICK-START.md**: guía rápida de uso.
2. **platform.json**: configuración de la plataforma.
3. **KNOWLEDGE-PLATFORM-AI-INTEGRATION.md**: integración con agentes IA.
4. **CONTENT-AGENT.md**: contrato del agente de contenido.

### §3 Autoridades por tipo de contenido

| Tipo de contenido | Autoridad | Ubicación |
|-------------------|-----------|-----------|
| Código/IaC | Git | Repositorio |
| Conocimiento/documentación | CT633 Outline | infra-doc.mailerblend.com |
| Diagramas visuales | CT634 Draw.io | infra-diagrams.mailerblend.com |
| Diagramas reproducibles | CT635 PlantUML | 127.0.0.1:8080/18080 |
| Inventario Proxmox | Repositorio | inventory/ |
| Notes de CTs | Repositorio | docs/inventory/ |
| Issues/PRs | GitHub | Repositorio |

### §4 Organización: workspace/colección por proyecto

En Outline:
- Cada proyecto tiene su propio **workspace** o **collection**.
- Los documentos se organizan dentro de la colección del proyecto.
- No mezclar documentación de proyectos diferentes.

### §5 Plantillas de calidad desde Content Agent

Usar las plantillas definidas en `CONTENT-AGENT.md` para:
- Estructura consistente de documentos.
- Metadatos requeridos (autor, fecha, versión, estado).
- Formato estándar para tipos específicos de documentación.

### §6 Publicación

Métodos de publicación:
- **Outline**: REST API o MCP (Model Context Protocol).
- **Draw.io**: integración nativa con Outline (embed).
- **PlantUML**: usar `publish.py` para generar y publicar diagramas.

### §7 Ciclo de vida: actualizar docs canónicas cuando cambia la implementación

Cuando se modifica la implementación:
1. Identificar qué documentación está afectada.
2. Actualizar los documentos canónicos correspondientes.
3. Marcar la actualización con fecha y versión.
4. Notificar a interesados si el cambio es significativo.

La documentación debe estar siempre sincronizada con el código.

### §8 Autonomía dentro del alcance de tarea documental autorizada

Dentro de una tarea de documentación explícitamente autorizada:
- Se puede crear, editar y organizar documentación.
- Se pueden generar diagramas.
- Se pueden estructurar colecciones en Outline.
- **No** se puede modificar código o infraestructura como efecto secundario.
- **No** se puede publicar información sensible sin revisión.

### §9 Seguridad

- **Preservar Dex OIDC**: no modificar la configuración de autenticación de Outline.
- **Cuentas de agente aprobadas**: usar solo cuentas autorizadas para publicación automatizada.
- **API keys de mínimo alcance**: las claves API deben tener solo los permisos necesarios.
- **SSH/TLS estricto**: todas las conexiones usan verificación estricta.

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

- **Reglas incluidas**: 16 (01-16)
- **Workflows incluidos**: 2 (lxc-docs, lxc-swap)
- **Secciones totales**: 19 (16 reglas + discovery + recovery + final notes)
- **Fuente**: `.clinerules/` directory
- **Formato**: Markdown con frontmatter YAML para VS Code native custom instructions

---

**End of Engineering Governance Instructions**  
*Generated from complete contents of .clinerules/ source files*  
*All mandatory controls, thresholds, exceptions, source references and authorization gates are available directly in this context.*