# Sistenovo · Plan maestro de remediación

30/11/2026, Europe/Madrid. Fase 7, IaC Reliability, Security & Disaster Recovery. Estado IN PROGRESS. Rama docs/sistenovo-remediation, worktree /tmp/sistenovo-remediation, ronda implementation, base c02626b4b564b83c8f7eaccd78b1e260b3fd59ba.

[PR del plan maestro](https://github.com/eduardo152030/mailerblend-platform-infra/pull/117).

## Alcance y fuentes

Conservar el flujo existente sitio → API Gateway → Lambda → CRMAPI → PostgreSQL → CRM. El repositorio [mailerblend-platform-infra](https://github.com/eduardo152030/mailerblend-platform-infra) gestiona CT 618, CRMAPI, UI CRM, GoTrue, PostgreSQL y worker SMTP. El repositorio [nucleotecnologico-leads-backend](https://github.com/eduardo152030/nucleotecnologico-leads-backend) gestiona API Gateway/Lambda por CDK. El frontend público sale de [p-ginas-encantadoras-276855f0](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0), main, edba19055122770ee78273ee29695764d1a0ce53. Amplify eu-west-1 app d1uix0v45g82sm, job 81, build y despliegue automáticos. El ZIP de build tiene SHA-256 fc07d05bebf0c50907bc599d18ee924fc7105035db03d480d56c731a37b231e9. `amplify.yml` publica `dist/` de Vite y prerender. El HTML raíz y el JS servido coinciden byte a byte con el ZIP. En /contacto se sirve index.html por la regla Amplify 200, aunque el ZIP contiene contacto.html. La discrepancia del HTML inicial debe reproducirse en R4 para aislar WEB-01.

La fuente de UI desplegada es services/infra-composable-crm/compose/crm-ui/crm-core-main, importada en [PR #19](https://github.com/eduardo152030/mailerblend-platform-infra/pull/19) y gestionada desde infraestructura. CT 618 ejecuta la imagen crm-ui:e7193974 basada en e71939744d2350cb915f317a2b541e92989df2d8, ID sha256:2c62aab8965861e54f451d3cc205a43601e4d34094e2c8044cb6bc5c07e7ee9b. El repositorio [crm-core](https://github.com/eduardo152030/crm-core) en 507f8b078bedc36369ffe4db1b53931242358f34 corresponde al proyecto Lovable de origen y no es el repositorio del release activo. Mantenerlo separado.

Evidencia local en terraform/sistenovo-auditoria del checkout original. El ZIP contiene 25 artefactos y su SHA-256 es 7bc27ab1d7a15efe07e5af21b1a0244c87c61f2ee5cb32dbac19677f32ea149e. Informe, matriz de 86 ejecuciones (76 casos y 10 repeticiones), 76 replays, navegador, capturas, diagrama y comprobaciones activas de CT 618. Las pruebas de la auditoría aislaron las escrituras. El E2E real y la auditoría autenticada quedan pendientes.

## Fases e independientes de revisión

Abrir un issue por entrega y una PR por cambio verificable. Cada PR enlaza el issue, conserva su propio worktree y evidencia, y parte de la rama de integración actualizada. Un cambio que cruza repositorios se divide en PR coordinadas con compatibilidad durante el despliegue. El propietario revisa e integra.

### R1 · Conciliar Lambda y fijar contrato de referencia

[Issue R1](https://github.com/eduardo152030/nucleotecnologico-leads-backend/issues/1).

- **Problema y evidencia.** Git remoto 39f6634 concatena urgencia al mensaje y Lambda activa la envía en form.urgencia. El árbol de trabajo de aws-workshop tiene ediciones previas, entre ellas el adaptador y sus tipos.
- **Componentes y solución.** Backend y CDK. Inventariar paquete y configuración desplegada mediante hashes y valores permitidos. Comparar Git, árbol de trabajo y bundle. Recuperar solo comportamiento acreditado, con pruebas de las seis ramas y caso sin servicio, urgencia, empleados, procedencia, consentimiento, UTM/click ID, alias y errores. Mantener cambios del propietario en el servidor.
- **Dependencias.** Acceso al Git remoto y artefacto activo. Independiente de credenciales CRM.
- **Aceptación y pruebas.** Matriz de diferencias con destino de cada una, fixtures comparados contra handler activo y candidato, build limpio y diff CDK antes de tramitar despliegue. Revisar mapa de servicio, precedencias UTM, configuración, errores y correo además de urgencia.
- **Rollback.** Conservar artefacto, configuración y versión anteriores. La PR inicial de conciliación se valida localmente.

**Resultado R1.** [PR #2](https://github.com/eduardo152030/nucleotecnologico-leads-backend/pull/2).
SSH estricto verificado con la clave pública del CT 103 obtenida por Proxmox.
El hash activo coincide con la auditoría y la configuración de Lambda con la
plantilla CloudFormation. Catálogo PostgreSQL de CT 618 en solo lectura confirma
mayúsculas para plataforma y procedencia nula permitida. Nueve fixtures en
PostgreSQL 16 aislado, diez tests de contrato y 76 replays del navegador.
CDK diff estricto sin change set muestra cambio de asset y descripciones,
sin altas, bajas ni stage nuevo. [Avisos npm #3](https://github.com/eduardo152030/nucleotecnologico-leads-backend/issues/3).
R1 continúa abierta hasta la ejecución con CRMAPI real en QA. Sin deploy.

### R2 · Entorno E2E y evidencia de persistencia

[Issue R2](https://github.com/eduardo152030/mailerblend-platform-infra/issues/109) · [Diseño QA PR #121](https://github.com/eduardo152030/mailerblend-platform-infra/pull/121).

- **Problema y evidencia.** Las respuestas HTTP simuladas ocultan el resultado de la ingesta. Ambos canales de avisos están activos.
- **Estrategia aprobada el 30/11/2026.** Sistenovo QA íntegramente en Proxmox. La ronda 4 queda como referencia histórica con 79 envíos reales, 76 oportunidades, 79 avisos del CRM y cinco casos negativos sin persistencia.
- **Infraestructura.** CT dedicado `infra-sistenovo-qa` mediante Terraform, inventario y Docker Compose. El inventario vivo del 30/11 deja al 637 como candidato. Revalidar VMID, red y capacidad al aplicar. Dimensionamiento inicial de 3 vCPU, 3 GiB de RAM, 1 GiB de swap y 15 GiB en `local-lvm`. Reusar migraciones, fixtures, usuarios sintéticos, Mailpit y Playwright de CT103. Aprovisionar una base vacía y preservar CT618, CT9618 y otros servicios de CT103.
- **Runtime y acceso.** Ejecutar el handler real del backend en Node con un adaptador HTTP a eventos REST API Gateway v1. Mantener CORS, autenticación QA y red privada, 5 solicitudes/s con ráfaga de 10, plazo de 15 s, política de reintentos, códigos y correlación. Servir el build prerenderizado del sitio con Nginx, CSP hacia QA, noindex/nofollow, analítica aislada e integraciones comerciales desactivadas. Resolver DNS y TLS privados con los servicios existentes. Configurar secretos fuera de Git y aprovechar Prometheus/Grafana y el destino central de logs si está disponible.
- **Aceptación.** Repetir en navegador real los tres casos iniciales, la matriz de 76 y los cinco negativos con UUID nuevos. Comparar clasificación, puntuación, preguntas dinámicas, UTM, historial, consentimiento y próximas acciones. Confirmar registros y avisos en PostgreSQL, CRM y Mailpit. Documentar diferencias con AWS y conservar las pruebas específicas de IAM, API Gateway, CloudFormation y runtime AWS en el ciclo de release productivo.
- **Cierre funcional.** CT637 operativo y aislado. La matriz real reprodujo 79 envíos, 76 oportunidades y 79 avisos. Cinco negativos quedaron sin persistencia y la procedencia ausente persistió como NULL. El entorno temporal anterior fue retirado con su volumen conservado.
- **Reconstrucción.** La receta de #130 separa el aprovisionamiento Terraform, el paquete por revisiones, los secretos y el ciclo de vida Compose. El ensayo desde un volumen vacío arrancó los diez servicios y comprobó salud, prerender y permisos del recibo. La excepción AppArmor se limita al CT637 autorizado y conserva un respaldo para reversión.
- **Entrega.** Preparar la integración de #130. Mantener el relay y API Gateway AWS de QA solo en las evidencias históricas. La monitorización detallada en Grafana queda como mejora independiente del cierre funcional.

### R3 · Integridad, idempotencia y contrato de errores

[Issue R3](https://github.com/eduardo152030/mailerblend-platform-infra/issues/110).

- **Problema y evidencia.** Intake con SELECT seguido de INSERT, escritura de nulos y sin clave única de envío. Tiempo Lambda de referencia menor que la suma potencial de intentos.
- **Componentes y solución.** CRMAPI, migración PostgreSQL, Lambda/CDK y cliente. Reservar en la transacción una clave generada una vez por envío, diferenciada del identificador de traza. Guardar huella canónica y IDs resultantes. Replay concurrente devuelve el mismo resultado, reutilización con datos distintos devuelve conflicto. Un nuevo envío legítimo del mismo contacto lleva otra clave. Usar unicidad y actualización atómica de contactos. Los nulos omitidos preservan datos y los cambios de consentimiento tienen semántica explícita. Concordar validación y errores por campo. Propagar IDs sin datos de contacto en logs. Ajustar deadline de retries, abortar antes del timeout total y preservar claves al reintentar.
- **Dependencias.** R1 y PostgreSQL de QA. Orden aditivo BD/API → Lambda → cliente, con compatibilidad probada por versión.
- **Aceptación y pruebas.** Dos envíos simultáneos con la misma clave, replay tras commit sin respuesta, conflicto, fallo parcial con rollback, dos claves legítimas para el mismo correo, ausencia/null y consentimiento. Comprobar las cantidades y los IDs de todos los efectos, incluida outbox. Probar presupuesto de tiempo y API legacy.
- **Rollback.** Volver a las versiones anteriores de forma coordinada. Mantener columnas, índices y registros aditivos para proteger reintentos durante la reversión.

### R4 · Formulario público, navegador y privacidad

[Issue R4](https://github.com/eduardo152030/mailerblend-platform-infra/issues/111).

- **Problema y evidencia.** WEB-01 hidratación, WEB-02 procedencia sin asterisco, WEB-03 pérdida de detalle y borrador. Referencias en Informe y capturas.
- **Componentes y solución.** Fuente del frontend. Estabilizar HTML inicial y primer render de suma y cookies. Verificar dependencias de procedencia y preferir admitir vacío si backend, persistencia y reporting lo soportan. Conservar valores por rama. Evaluar borrador efímero en sesión, con caducidad y borrado al enviar, y excluir contacto, consentimiento y texto libre de persistencia sin justificación. Revisar email, teléfono, texto, toast, selectores y preferencias.
- **Dependencias.** Identificar fuente y canal de despliegue. R1/R3 para cambios de contrato y R2 para aceptación integrada.
- **Aceptación y pruebas.** Tres incidencias reproducibles pasan en ambos perfiles, consola sin hidratación, cookie aceptar/rechazar persistente, regreso desde historial, foco y feedback móvil visibles, selectores legibles y datos de ramas correctos. Conservar diseño.
- **Rollback.** Artefacto web previo, compatibilidad con contrato anterior y borradores ignorables al revertir.

### R5 · Evidencia de scoring y autoridad del dato

[Issue R5](https://github.com/eduardo152030/mailerblend-platform-infra/issues/112).

- **Problema y evidencia.** Score del intake en historial no coincide por diseño con contactos.lead_score. Evento de calificación para Unqualified y breakdown sin JSON interoperable.
- **Componentes y solución.** CRMAPI y PostgreSQL. Fijar fixtures de las cinco etiquetas, 19/20, 34/35, 54/55, longitudes 79/80, 199/200 y 249/250, click ID y prioridad/urgencia. Propuesta de autoridad: snapshot inmutable por envío con versión y breakdown estructurado. Diferenciar campo de contacto, definir su semántica con negocio y preservar consumidores históricos. Emitir evento que describa el triage realizado, con lectura compatible de eventos previos.
- **Dependencias.** R3 para transacción y correlación. Las pruebas unitarias de reglas se pueden preparar antes. Los pesos y las probabilidades actuales se conservan.
- **Aceptación y pruebas.** Paridad con reglas activas, persistencia JSON, comparación con fixtures y compatibilidad histórica. Documentar aparte cargo, tamaño, intención, presupuesto, urgencia y publicidad como decisiones comerciales.
- **Rollback.** Volver a escritores compatibles, conservar snapshots y lectura de eventos existentes.

### R6 · Avisos y conversiones offline

[Issue R6](https://github.com/eduardo152030/mailerblend-platform-infra/issues/113).

- **Problema y evidencia.** Lambda SMTP y outbox CRM activos. Las transiciones de oportunidad producen conversiones pendientes con click ID; la cualificación inicial sigue otro flujo. Se observó una omisión histórica y cero conversiones.
- **Componentes y solución.** Lambda, worker, CRMAPI, base y exportador por localizar. Definir aviso de alta y aviso de cada formulario con sus propietarios y clave de dedupe. Contrastar transición a Qualified/Ganado, Qualified de intake, plataforma y click IDs, valoración, dedupe, registro de fallos y entrega. Proponer outbox como responsable de envío, conservando la intención de negocio de cada aviso. Someter la activación de nuevos disparadores a decisión comercial.
- **Dependencias.** R2 y R3, y R5 para el significado del evento.
- **Aceptación y pruebas.** Buzón de QA acredita un correo lógico por evento y semántica acordada. Outbox y exportación a destino de QA acreditan efectos sin campañas reales. Auditar estados pendientes, enviados y fallidos, fallback y observabilidad.
- **Rollback.** Configuraciones independientes por productor, reactivar transporte anterior cuando corresponda, conservar cola y dedupe.

### R7 · Auditoría autenticada de los once módulos

[Issue R7](https://github.com/eduardo152030/mailerblend-platform-infra/issues/114).

- **Problema y evidencia.** La auditoría anterior combinó código, rutas y agregados; la vista autenticada quedó pendiente.
- **Componentes y solución.** CRM UI, GoTrue y API. Comparar capacidades visibles y endpoints, navegación, rol y casos vacíos. Revisar edición de presupuestos, productores de facturas, detalle de formulación, oportunidades y pendientes, conversión y métricas con más de 200 registros.
- **Dependencias.** Sesiones QA autorizadas y datos sintéticos en R2 para mutaciones. Puede empezar en lectura con una sesión autorizada.
- **Aceptación y pruebas.** Matriz por módulo, rol, operación y fuente, evidencias sin PII y hallazgos ordenados. Verificar regresión de otros espacios.
- **Rollback.** Cerrar sesión, retirar fixtures según política QA. Los cambios de módulos se tramitan en PR propias.

### R8 · Marca visible de Sistenovo CRM

[Issue R8](https://github.com/eduardo152030/mailerblend-platform-infra/issues/115).

- **Problema y evidencia.** Nombre antiguo en login y layout, título y metadata NovaTech.
- **Componentes y solución.** Login, sidebar, selector activo, título y metadata según espacio. Mantener form_entries, rutas, roles, tablas y contratos. Conservar identidad de los otros espacios. Evaluar marca en correo en PR separada del backend.
- **Dependencias.** R7 para verificar UI y regresiones por rol. Implementación local independiente en PR propia.
- **Aceptación y pruebas.** Pantallas de acceso y CRM muestran Sistenovo CRM, ambos roles navegan tras recarga, los otros espacios conservan sus etiquetas y títulos, permisos e integraciones se mantienen.
- **Rollback.** Volver al artefacto CRM UI previo.

**Resultado R8.** [PR de marca](https://github.com/eduardo152030/mailerblend-platform-infra/pull/118).
Vitest, build y Chromium local en ambos perfiles verifican login, metadata,
selector activo, recarga y los otros espacios. La prueba se ejecutó en el
preview sin GoTrue. UAT con roles autorizados y release pendientes.
El check crm-security de GitHub falló durante el checkout por un gitlink
heredado sin entrada en .gitmodules. Gitleaks con el binario y checksum
del workflow y la comprobación de rutas same-origin pasaron localmente.
La [corrección independiente #120](https://github.com/eduardo152030/mailerblend-platform-infra/pull/120) retira solo la entrada accidental. La PR de marca sigue pendiente de integrar la corrección y obtener un check remoto válido.

### R9 · Manual «Cómo funciona»

[Issue R9](https://github.com/eduardo152030/mailerblend-platform-infra/issues/116).

- **Problema y evidencia.** La lógica quedó dispersa entre código, auditoría y procedimientos.
- **Componentes y solución.** CRMPrivateLayout, espacio form_entries, /como-funciona y CircleHelp al final del sidebar. Componentes existentes, índice, acordeones, diagramas, tablas y enlaces. Cubrir arquitectura, ciclo, formulario, scoring, módulos, tareas, presupuestos, facturas, atribución, conversiones, avisos, ejemplos, FAQ y limitaciones. Etiquetar automatismos, sugerencias y pasos comerciales manuales.
- **Diagramas.** Usar [CT 634 / Draw.io](../../../inventory/services/infra-diagrams.yml)
  para editar flujos comerciales y [CT 635 / PlantUML](../../../inventory/services/infra-modeling.yml)
  para renderizar secuencias de ingesta, cualificación y notificaciones. Versionar
  fuentes editables y exportaciones revisadas junto al manual. Servir las
  exportaciones desde la propia UI, con texto alternativo y prueba móvil. Los
  lectores del CRM pueden consultar las figuras sin acceso de red a los CT.
  Usar datos sintéticos en las fuentes y cotejar cada flujo con R2 y R5–R7.
- **Dependencias.** Cerrar evidencia R2 y R5–R7. Coordinar R8.
- **Aceptación y pruebas.** Página autenticada, móvil/escritorio, acceso directo y permisos, enlaces vivos, ejemplos reproducibles y contenidos cotejados con el sistema verificado.
- **Rollback.** Revertir el release UI de manual sin migración de datos.

## Condiciones de cierre

Evidencia reproducible por fase y estado de checks, revisión del propietario, riesgo y rollback documentados. Los despliegues requieren autorización vigente para el destino y el workflow IaC correspondiente. No se fusionan PR con criterios sin acreditar. El plan de trabajo y el orden de las PR no constituyen aceptación de cambios comerciales.

## Ronda de implementación R2 · 30/11/2026

#117, #120 y #121 integradas con los SHA autorizados. Commits de squash
69878e4daab3f32d1c7a2c826f36e0d68c7b2824,
68fa017d15f850c359b7f92a962fb97f4ada1f55 y
e5873a619ba22b68d592c8abfa1d068c0954e0c4 respectivamente.
#118 actualizada desde main; crm-security pasó. Chromium con GoTrue y
PostgreSQL sintéticos en Compose real acreditó login de operador y admin,
consulta dashboard/Contactos HTTP 200, acceso administrativo diferenciado,
cambio a Gestión inteligente como admin y logout. La recarga vuelve al login con persistSession:false. GoTrue aceptó la
solicitud de recuperación iniciada en navegador y Mailpit recibió el correo.
Queda pendiente seguir el enlace con el origen TLS final.

CT103 medido: 3 CPU, 4276 MiB de RAM disponible, 21 GiB libres. El smoke
del Compose R2-B creó PostgreSQL vacío y verificó readiness CRMAPI y
GoTrue. PostgreSQL y Mailpit no tienen puertos publicados.

- R2-A · [AWS QA #4](https://github.com/eduardo152030/nucleotecnologico-leads-backend/pull/4),
  pila separada, CORS de origen único, logs propios y referencia a secreto dedicado.
- R2-B · [CRM QA #122](https://github.com/eduardo152030/mailerblend-platform-infra/pull/122),
  Compose privado, proxy loopback y migraciones del repositorio.
- R2-C · [Preview #1](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/pull/1),
  build protegido, sin GTM y validación de URL de Gateway QA.
- R2-D · [Ciclo de vida #123](https://github.com/eduardo152030/mailerblend-platform-infra/pull/123),
  operaciones de proyecto, dos cuentas, evidencia de salud y reset protegido.

R4: Chromium reprodujo #418/#423 con index.html en acceso directo y recarga.
Servir contacto.html con el mismo JS eliminó ambos errores. En navegación
interna ambos funcionaron; el title, canonical y H1 del HTML inicial eran
de Home con el fallback. No se cambiaron rewrites de producción.

R1 y R2 continúan abiertas. Falta publicar la ruta HTTPS exclusiva de QA
y conectar Gateway y Lambda a CRMAPI QA, con secreto y preview propios.
Después ejecutar la matriz real y registrar SQL, CRM autenticado y Mailpit.

R5: [fixtures #125](https://github.com/eduardo152030/mailerblend-platform-infra/pull/125) de las reglas vigentes, cuatro grupos PASS en Python 3.12 sin red. Sin cambios de scoring.

## Ronda 4 · Aceptación R2 en HTTPS

Se integraron #124, #125, #122 y #123 con los SHA autorizados. La [entrada
HTTPS QA #126](https://github.com/eduardo152030/mailerblend-platform-infra/pull/126)
está desplegada en CT103 con relay dedicado. Gateway y Lambda de QA usan
[#4](https://github.com/eduardo152030/nucleotecnologico-leads-backend/pull/4)
sobre #2. La preview usa la rama QA del repositorio confirmado y el build
spec QA servido por Nginx. Los change sets y las huellas de producción
confirman que las pilas productivas conservaron sus artefactos.

Aceptación: 79 envíos reales correlacionados (3 probes y 76 casos), 5
negativos sin persistencia. Evidencia por UUID en la carpeta local
sistenovo-auditoria/remediacion/ronda-4. #109 sigue abierta para revisión
del flujo reproducible. #2 y #4 permanecen independientes. #118 conservó
el CI verde y pasó recuperación HTTPS, aunque el dashboard del operador
todavía consulta módulos ajenos a su grant. Seguimiento en #114.
WEB-01 se validó en la preview y conserva una PR independiente; las reglas
de Amplify productivo permanecen intactas.
## Release productivo del CRM · 01/12/2026

Las seis PR del candidato de CT637 se integraron mediante squash en el
orden #133, #134, #135, #136, #137 y #131. El árbol resultante de
`c51598d62eb5b73bc0986e53d68dd995b2bff06a` coincide con el árbol
`4fb02e1aa3541041e86eea5b44a28f8c5e30382e` probado en QA.

CT618 pasó preflight, backup lógico verificable y corte aditivo. Migración
18 aplicada con SELECT e INSERT del rol de ejecución. CRMAPI y CRM UI
promovidas y verificadas por HTTP. Se preservaron los recibos y los
servicios de captación. El registro sintético de la ronda 11 conserva
contacto, formulario, oportunidad, historial y recibo. Tratándose de un
formulario anterior a la migración, carece de evaluación estructurada.
El propietario confirmó la comprobación de visibilidad solicitada.
La revisión de permisos por ambos roles en producción se registra aparte.

R1, R2, R3, R4 y R8 constan cerradas. R5 y R9 están desplegadas, con
evidencia de ambos roles en CT637. R6 continúa abierta. Las conversiones
se guardan en la cola y la atribución puede seleccionar una campaña
posterior del mismo contacto. Ocho transiciones concurrentes dieron una
fila en el caso probado. Se conserva pendiente la garantía transaccional
y la verificación de exportación, consentimiento y reintentos.
R7 tiene auditoría funcional de los once módulos. Presupuestos y
persistencia de perfiles se trataron en PR separadas del release.
Recordatorios y procedencia de Facturas tienen seguimiento independiente.

## Cierre de la iniciativa · 01/12/2026

El propietario dio por finalizada la iniciativa principal tras la ronda 18.
El CRM queda operativo para captación y gestión comercial. R1, R2, R3, R4,
R7 como auditoría, R8 y R9 están cerradas. Presupuestos dispone de alta y
edición por rol. Contactos conserva los campos editables y «Cómo funciona»
quedó aceptado en producción con el enlace al final del menú. El hotfix
#146 conserva la caché, la revisión pública y la verificación de siete rutas.

### Revisiones productivas

| Componente | Revisión y evidencia |
|---|---|
| Web pública · Amplify | Build 83 `SUCCEED` para `7cfbbcb3a00b8fae7cc14581ee6c05f340f486b6`. El build 82 `196f403a4635e23142373f2b4c35b49f4d6800ce` fue el del smoke, con los rewrites verificados en la ronda 11. |
| CRM UI · CT618 | `e80a69bc0ff1654b87abef24f7a8f9a653e0ae66`, imagen `sha256:e77e51358bdabd9b3affccbfd16cd90c33dd2462b1d030adfb643410395d4325`. |
| CRMAPI · CT618 | #144, squash `22852020d950aae946f95ebf4059e8455429dfb5`, imagen `sha256:55fb91480e408d0aa9ffdd9e1876de7f52fd41225664053d3ed8c051ae9afea9`. |
| Worker CRM · CT618 | #145, squash `e486d321e6687f14836ba4a53fe3cf4186d5b574`, imagen `sha256:13d5b79381efafa7803e4161643c821a59c87b2373737774940a1062c2ca1a85`. Recordatorios desactivados, con destinatario ausente. |
| Lambda y API Gateway | Candidato backend `abb1e491ddfcce9f0ae3cbcc603edf64c2113fb8`, integrado como `f42c1a999cc3d1e31ef701b6791d296931563a49`. Change Set `sistenovo-release-20261201-abb1e49`, Deployment `12njau`, stage `prod`. SHA-256 de `index.mjs` `5fa1519b6fd2f8fac8adad8a7f3ce83cceb3915e44f9ce47a64fe5d345318228`. |

Los SHA de CT618 y la revisión pública de la UI se comprobaron en lectura al
cierre. Las revisiones AWS corresponden a la evidencia de promoción de la
ronda 11. La revisión de main de cada repositorio se registra por separado.

### Migraciones PostgreSQL aplicadas en esta iniciativa

| Migración | Resultado |
|---|---|
| [15](../../../services/infra-composable-crm/database-schemas/15_webform_intake_receipts.sql) | Recibos de idempotencia. |
| [16](../../../services/infra-composable-crm/database-schemas/16_contactos_email_canonico.sql) | Unicidad canónica de correo. |
| [17](../../../services/infra-composable-crm/database-schemas/17_form_notifications.sql) | Outbox de avisos de formulario. |
| [18](../../../services/infra-composable-crm/database-schemas/18_form_qualification.sql) | Cualificación por formulario y última del contacto, sin backfill. |
| [19](../../../services/infra-composable-crm/database-schemas/19_opportunity_attribution.sql) | Captura de atribución de origen por oportunidad. |
| [20](../../../services/infra-composable-crm/database-schemas/20_task_reminders.sql) | Registro de entregas programadas por tarea y vencimiento. |

### Continuidad operativa

- **Producción.** CT109 conserva el proxy del CRM y cabeceras de #146.
  CT618 aloja GoTrue, CRMAPI, UI, PostgreSQL y el worker. Los avisos de
  captación trabajan con su lista independiente. La migración 20 y el worker
  están desplegados; el recordatorio permanece inactivo sin
  `CRM_TASK_REMINDER_RECIPIENT`. La cola publicitaria se conserva local.
- **Reconstrucción.** Fijar primero el commit de esta tabla y su digest de
  imagen. Recuperar la configuración privada del servicio por el cauce
  operativo, con GoTrue y su emisor vigentes. Para ensayos y datos
  sintéticos, usar el [runtime QA de CT637](../../../services/infra-sistenovo-qa/runtime/README.md).
  Conservar las fuentes editables de los diagramas junto a sus exportaciones
  en `compose/crm-ui/crm-core-main/src/assets/manual/`.
- **Despliegue.** Usar el [procedimiento CRM](../../../services/infra-composable-crm/scripts/promote-sistenovo-crm.py),
  el [procedimiento de UI](../../../services/infra-composable-crm/scripts/promote-sistenovo-ui.py)
  o el [procedimiento independiente de API y worker](../../../services/infra-composable-crm/scripts/promote-sistenovo-independent.py),
  según alcance. El último conserva la copia exacta utilizada en ronda 18.
  Usar el [verificador de UI](../../../services/infra-composable-crm/scripts/verify-sistenovo-ui.py)
  y mantener HTML y revisión con no-store, recursos con hash immutable,
  API y GoTrue con private, no-store, CSP y HSTS.
- **Rollback.** Las configuraciones privadas y backups de CRM del release
  comercial se conservan en CT618 bajo
  `/opt/sistenovo-crm-release/<commit>`. Ronda 18 conserva copias por
  servicio en `/opt/sistenovo-independent/<commit>`. Restaurar imagen y
  configuración del servicio afectado; en un corte coordinado revertir
  primero UI y después CRMAPI si procede. Conservar las migraciones
  aditivas y las escrituras. Para Lambda, Gateway y Amplify, consultar
  artefactos, orden y reversión en ronda 10 y ronda 11.
- **Evidencias.** El archivo local `terraform/sistenovo-auditoria/` conserva
  las 18 rondas. Punto de entrada `remediacion/ronda-18/INVENTARIO-FINAL.md`.
  La evidencia original de la primera ronda está en la raíz de la auditoría.
  Los informes, diffs, fuentes y logs históricos permanecen en sus rutas.
  El manifiesto de cierre permite comprobar la integridad. Mantener el
  archivo local y las copias privadas fuera de los cambios publicados.

### Seguimiento fuera del cierre principal

| Issue | Condición pendiente |
|---|---|
| [#112](https://github.com/eduardo152030/mailerblend-platform-infra/issues/112) | Verificar la siguiente evaluación estructurada de un lead real. |
| [#113](https://github.com/eduardo152030/mailerblend-platform-infra/issues/113) | Seleccionar plataformas publicitarias y autorizar una integración específica. |
| [#141](https://github.com/eduardo152030/mailerblend-platform-infra/issues/141) | Confirmar el buzón compartido antes de activar recordatorios. |
| [#142](https://github.com/eduardo152030/mailerblend-platform-infra/issues/142) | Definir responsable y origen de Facturas. El módulo permanece en consulta. |

Las PR históricas de QA conservan sus ramas. La #126 de infraestructura,
#1 y #4 de frontend y #4 de backend siguen abiertas en GitHub. El cierre
productivo no requiere integrarlas ni reactivar QA en AWS.
