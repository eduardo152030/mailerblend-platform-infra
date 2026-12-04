# 13 — CT637: entorno oficial compartido de desarrollo, integración y aceptación QA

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
