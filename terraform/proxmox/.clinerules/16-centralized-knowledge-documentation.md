# 16 — Official Centralized Knowledge & Documentation Platform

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
