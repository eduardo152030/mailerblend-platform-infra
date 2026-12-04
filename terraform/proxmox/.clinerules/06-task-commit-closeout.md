# 06 — Cierre de tarea: commits, PR y revisión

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
