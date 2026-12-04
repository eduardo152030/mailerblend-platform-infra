# Sistenovo · Lead Attribution & Offline Conversions V1

01/12/2026, Europe/Madrid. Fase 0 del producto, seguimiento en Fase 7 del roadmap
de infraestructura. Estado IN PROGRESS hasta revisión. Solo auditoría de repositorios
y documentación. Plan de ejecución propuesto. Ronda implementation,
rama `docs/sistenovo-attribution-v1-phase-0`, checkout aislado
`/tmp/mailerblend-attribution-v1`, base `86b15e4b776ebc4a91e2e04357ac437fe391195b`.
[PR borrador #158](https://github.com/eduardo152030/mailerblend-platform-infra/pull/158) ·
[Epic #153](https://github.com/eduardo152030/mailerblend-platform-infra/issues/153).
El siguiente paso es revisar Fase 0 y autorizar explícitamente la implementación.
Plan relacionado: [remediación Sistenovo](SISTENOVO-REMEDIATION-PLAN.md).

Ronda `review-02`, base revisada `474e2b3d92c05bfb72d6a2dcf76b742a7c0187ea`.
Alcance: reconciliar CT637, R6, producción de conversiones, revocación y gates.
Validación de esta ronda: contrato estructural y enlaces en local. L3 y L4 pendientes.

Cierre documental de Review 02, base efectiva
`f680007838c3bb44bda7bbe1d54bd2a929778510`. El checkpoint revisado
`474e2b3d92c05bfb72d6a2dcf76b742a7c0187ea` es su ancestro. Alcance:
ADR-01–15, contrato no publicado, fixtures y puertas de aceptación.

## ADR · Aprobado por el propietario el 01/12/2026

| ID | Decisión |
|---|---|
| ADR-01 | Primer toque elegible en el ciclo consentido y último toque no directo. ADR-11 incorpora el último pagado. Directo, navegación interna y reload conservan toques válidos. |
| ADR-02 | localStorage first-party y consentimiento existente. Máximo 90 días independientes desde captured_at. Sin renovación artificial ni almacenamiento alternativo. |
| ADR-03 | Permiso denegado, desconocido o fuera de finalidad impide persistir y enviar Ads o derivar identificadores personales. El formulario comercial sigue disponible y su aceptación GDPR queda separada. |
| ADR-04 | Venta es oportunidad ganada o contrato confirmado en el flujo comercial existente. |
| ADR-05 | Valor neto real sin IVA con decimal exacto, sin aritmética de coma flotante. |
| ADR-06 | Máximo una plataforma: último candidato pagado observado, sujeto a elegibilidad y bloqueo por ambigüedad. No duplicar ingresos. |
| ADR-07 | Optimizar primero Qualified Lead. Closed Won requiere autorización del propietario basada en volumen, calidad y ventas. Formulario permanece como métrica secundaria. |
| ADR-08 | Google prioriza Enhanced Conversions for Leads. Derivar SHA-256 solo en CRM desde identidad original, ad_user_data concedido en el envío, autorización vigente sin retirada ni supresión, evidencia de adquisición Google y canal compatible. Teléfono opcional con las mismas guardas. Identificadores Google complementarios según canal. |
| ADR-09 | Diseñar para Google Ads Data Manager y Data Manager API. Desde 15/06/2026 las nuevas integraciones usan Data Manager API. Cualquier excepción legacy debe verificarse y autorizarse. Sin llamadas Ads en Fase 0. |
| ADR-10 | 4a manual: vista restringida, elegibilidad, preview y CSV Google/Microsoft sobre registros y UI existentes, pending/exported/excluded, motivo, idempotencia y evidencia mínima. 4b es diseño futuro de APIs, confirmación, rechazo, reconciliación y ajustes. |
| ADR-11 | first_touch, last_touch y last_paid_touch tienen funciones y vencimientos independientes. Orgánico conserva el último pagado. Un proveedor no soportado no transfiere atribución. No hay fallback histórico. Modelo acotado. |
| ADR-12 | Retención CRM por toque: menor plazo aprobado entre 90 días desde captured_at, finalidad y ventana efectiva. Propagar a copias y restauración. Retención comercial separada. |
| ADR-13 | Una adquisición contradictoria bloquea exportación automática hasta adquisición pagada legítima posterior o resolución expresamente aprobada. Conservar el pago previo sin reutilizarlo como fallback. |
| ADR-14 | Qualified Lead inicia con valor sin asignar. NULL, cero real e ingreso confirmado tienen semánticas distintas. |
| ADR-15 | Recurrente: importe neto comprometido y confirmado, con descuentos y ajustes contractuales. Si es indeterminable, requiere resolución. Excluir renovaciones, extensiones y ventas futuras no comprometidas. |

## Auditoría de código

Los enlaces fijan los SHA de `main` consultados el 01/12/2026. Estos SHA
identifican código fuente. Las revisiones efectivas de Amplify, API Gateway,
Lambda y CT618, y los catálogos y datos PostgreSQL efectivos quedan por cotejar
mediante metadatos de despliegue y consultas de solo lectura con salida agregada.

| Hallazgo | Evidencia verificable |
|---|---|
| Web toma UTMs e IDs de la URL actual y manda la query completa. Navegar a una URL de contacto sin query elimina esa fuente. | [Contacto.tsx:198–217](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/src/pages/Contacto.tsx#L198-L217) |
| El envío Web incluye `Idempotency-Key`. | [Contacto.tsx:237](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/src/pages/Contacto.tsx#L237) |
| Lambda conoce gclid, msclkid, li_fat_id y fbclid y prioriza valores de query sobre los planos. El adaptador carece de gbraid, wbraid, ttclid y pares first/last; el payload de entrada no implementa v1. | [crm.adapter.ts:97–120](https://github.com/eduardo152030/nucleotecnologico-leads-backend/blob/f42c1a999cc3d1e31ef701b6791d296931563a49/leads-backend-Form/lambda/handler/adapters/crm.adapter.ts#L97-L120), [crm.adapter.ts:161–201](https://github.com/eduardo152030/nucleotecnologico-leads-backend/blob/f42c1a999cc3d1e31ef701b6791d296931563a49/leads-backend-Form/lambda/handler/adapters/crm.adapter.ts#L161-L201), [types.ts:45–72](https://github.com/eduardo152030/nucleotecnologico-leads-backend/blob/f42c1a999cc3d1e31ef701b6791d296931563a49/leads-backend-Form/lambda/handler/types.ts#L45-L72) |
| Lambda y CDK declaran origen comodín y permiten Idempotency-Key. El handler propaga la clave y valida UUID v4. El adaptador registra campos comerciales en debug y algunas excepciones se registran como objetos. Pendiente cotejar stage, errores de Gateway y retención efectiva; reemplazar los logs del flujo por códigos y contadores. | [index.ts:32–43](https://github.com/eduardo152030/nucleotecnologico-leads-backend/blob/f42c1a999cc3d1e31ef701b6791d296931563a49/leads-backend-Form/lambda/handler/index.ts#L32-L43), [index.ts:75](https://github.com/eduardo152030/nucleotecnologico-leads-backend/blob/f42c1a999cc3d1e31ef701b6791d296931563a49/leads-backend-Form/lambda/handler/index.ts#L75), [CDK:85–105](https://github.com/eduardo152030/nucleotecnologico-leads-backend/blob/f42c1a999cc3d1e31ef701b6791d296931563a49/leads-backend-Form/lib/leads-backend-form-stack.ts#L85-L105), [crm.adapter.ts:204–210](https://github.com/eduardo152030/nucleotecnologico-leads-backend/blob/f42c1a999cc3d1e31ef701b6791d296931563a49/leads-backend-Form/lambda/handler/adapters/crm.adapter.ts#L204-L210), [index.ts:116–124](https://github.com/eduardo152030/nucleotecnologico-leads-backend/blob/f42c1a999cc3d1e31ef701b6791d296931563a49/leads-backend-Form/lambda/handler/index.ts#L116-L124) |
| CRM busca UTMs por contacto y combinación de IDs y puede actualizar la fila previa. La UI lee las UTMs relacionadas con el contacto. La oportunidad conserva formulario y atribución parcial. | [intake.py:419–445](https://github.com/eduardo152030/mailerblend-platform-infra/blob/86b15e4b776ebc4a91e2e04357ac437fe391195b/terraform/proxmox/services/infra-composable-crm/api/app/routers/v1/intake.py#L419-L445), [ContactosPage.tsx:268](https://github.com/eduardo152030/mailerblend-platform-infra/blob/86b15e4b776ebc4a91e2e04357ac437fe391195b/terraform/proxmox/services/infra-composable-crm/compose/crm-ui/crm-core-main/src/pages/ContactosPage.tsx#L268), [intake.py:603–659](https://github.com/eduardo152030/mailerblend-platform-infra/blob/86b15e4b776ebc4a91e2e04357ac437fe391195b/terraform/proxmox/services/infra-composable-crm/api/app/routers/v1/intake.py#L603-L659) |
| Intake bloquea por clave dentro de la transacción, compara huella, devuelve replay o 409 y registra el recibo. | [intake.py:325–340](https://github.com/eduardo152030/mailerblend-platform-infra/blob/86b15e4b776ebc4a91e2e04357ac437fe391195b/terraform/proxmox/services/infra-composable-crm/api/app/routers/v1/intake.py#L325-L340), [intake.py:728–735](https://github.com/eduardo152030/mailerblend-platform-infra/blob/86b15e4b776ebc4a91e2e04357ac437fe391195b/terraform/proxmox/services/infra-composable-crm/api/app/routers/v1/intake.py#L728-L735) |
| Límite versionado de 255 para click ID de oportunidad. Separar snapshot v1 del campo histórico y evitar truncar. | [19_opportunity_attribution.sql:3–10](https://github.com/eduardo152030/mailerblend-platform-infra/blob/86b15e4b776ebc4a91e2e04357ac437fe391195b/terraform/proxmox/services/infra-composable-crm/database-schemas/19_opportunity_attribution.sql#L3-L10) |
| Existe registro de conversiones y UI. El hook usa valores fijos 300/900 y consulta antes de insertar. Hay que conciliar escritores, concurrencia y datos históricos. | [oportunidades.py:110–153](https://github.com/eduardo152030/mailerblend-platform-infra/blob/86b15e4b776ebc4a91e2e04357ac437fe391195b/terraform/proxmox/services/infra-composable-crm/api/app/routers/v1/oportunidades.py#L110-L153), [oportunidades.py:394–430](https://github.com/eduardo152030/mailerblend-platform-infra/blob/86b15e4b776ebc4a91e2e04357ac437fe391195b/terraform/proxmox/services/infra-composable-crm/api/app/routers/v1/oportunidades.py#L394-L430) |

El resultado histórico 0/2 continúa sin reproducción independiente. La
verificación queda pendiente de una consulta agregada de solo lectura que
declare cohorte, ventana, denominador y cobertura de campos, sin devolver
identificadores ni datos comerciales. Revisar también constraints, índices,
tipos monetarios y migraciones aplicadas reales antes de diseñar el DDL.

### Evidencia operativa de solo lectura · 01/12/2026

- `main` remoto: Web `c9cfca02f366025b3c509e2965e59165cff14f7b`,
  Lambda `f42c1a999cc3d1e31ef701b6791d296931563a49`,
  Infra `86b15e4b776ebc4a91e2e04357ac437fe391195b`.
- Proxmox con SSH estricto: CT637 y CT618 running. CT637 reportó diez
  servicios QA activos, PostgreSQL y Mailpit saludables. CT618 reportó
  CRMAPI con etiqueta `22852020d950aae946f95ebf4059e8455429dfb5`
  y CRM UI `e80a69bc0ff1654b87abef24f7a8f9a653e0ae66`.
  La etiqueta no acredita digest ni catálogo. El código de la revisión
  citada de CRMAPI conserva el INSERT sin email de formulario y 300/900.
  [Intake:563](https://github.com/eduardo152030/mailerblend-platform-infra/blob/22852020d950aae946f95ebf4059e8455429dfb5/terraform/proxmox/services/infra-composable-crm/api/app/routers/v1/intake.py#L563-L583)
  · [Productor:398](https://github.com/eduardo152030/mailerblend-platform-infra/blob/22852020d950aae946f95ebf4059e8455429dfb5/terraform/proxmox/services/infra-composable-crm/api/app/routers/v1/oportunidades.py#L398-L430).
- OPTIONS sin datos desde el origen Web previsto devolvió HTTP 204,
  origen comodín, POST/OPTIONS y cabeceras Content-Type, Authorization,
  X-Request-Id e Idempotency-Key. No se envió POST. Quedan pendientes
  revisiones efectivas Amplify/Lambda, logs efectivos, reglas de otros
  orígenes, digest de imágenes y catálogo PostgreSQL. No se usaron
  credenciales de DB ni se consultaron filas.

## Sistema de conversiones existente y frontera con R6

Evidencia estática de Infra `86b15e4b776ebc4a91e2e04357ac437fe391195b`.
Las rutas siguientes son relativas a `services/infra-composable-crm/`.
El catálogo y los registros efectivos requieren preflight de solo lectura.

| Superficie | Hallazgo y cambio propuesto |
|---|---|
| `api/app/routers/v1/intake.py:260–263, 555–603, 607–660, 704–718` | Intake puede clasificar Qualified al crear la oportunidad y persiste triage y aviso; ese camino no pasa por el hook de transiciones. El INSERT de `formulario_web` guarda `contacto_id` y datos del formulario, sin email original. La huella idempotente no permite recuperarlo. |
| `api/app/routers/v1/oportunidades.py:110–153, 394–442` | El productor visible inserta en `conversiones_offline` al cambiar etiqueta a Qualified o estado a Ganado; usa atribución previa, consulta antes de insertar, y valores fijos 300/900. Entrar de nuevo en el estado puede volver a invocar el hook. No se halló retractación en ese hook. Confirmar otros escritores, triggers y workers efectivos. |
| `api/app/routers/v1/conversiones_offline.py:15–80` y `compose/crm-ui/crm-core-main/src/pages/ConversionesOfflinePage.tsx:1–33` | API de lectura, filtros, agregados y detalle. La UI presenta dashboard, cola e historial. Extender estas superficies y preservar lecturas legacy. |
| `database-schemas/19_opportunity_attribution.sql:3–10` y `00_crm_schema_v2_robusto.sql:709–757` | Atribución de oportunidad con cuatro plataformas y click ID de hasta 255; la tabla de conversiones exige click ID, tiene decimal y estados legacy, y los índices listados no imponen unicidad por oportunidad y acción. Verificar migraciones aplicadas, índices y filas históricas antes de elegir DDL aditivo para habilitar Google sin click ID. |

El [epic #153](https://github.com/eduardo152030/mailerblend-platform-infra/issues/153)
es dueño del contrato, captura consentida, snapshot por envío, productor
comercial, elegibilidad y CSV. [R6 #113](https://github.com/eduardo152030/mailerblend-platform-infra/issues/113)
conserva notificaciones, SMTP, outbox, dedupe y evidencia Mailpit. Son
seguimientos relacionados con aceptación independiente. Mantener el outbox
de avisos y la tabla, productor y módulo de conversiones existentes como
puntos de extensión. No crear una segunda cola, worker o módulo. El cierre
del epic no cierra R6.

Propuesta: servir Qualified inicial y por transición, Ganado y contrato
confirmado desde un productor común y transaccional sobre
`conversiones_offline`. Sustituir el check-then-insert por unicidad SQL
compatible con registros legacy y operación atómica por oportunidad y acción
dentro del ámbito del tenant. Resolver duplicados históricos con conciliación
previa, conservando valores, tiempos, estados y procedencia históricos.
Excluir filas legacy del CSV v1 si falta evidencia de origen o permiso. Mantener el contrato de lectura histórico, aun cuando la extensión aditiva permita click_id nulo para ECL; no escribir en el campo legacy de 255 caracteres IDs que excedan su límite.
Closed Won toma el neto contractual sin IVA en decimal y moneda de origen;
si falta un neto autorizado, excluir con motivo. Qualified queda sin valor monetario asignado (NULL), según ADR-14.
Para cancelación, pérdida o reapertura antes de exportar, propuesta de
reevaluación y exclusión de candidatos inválidos. Si el CSV ya salió,
registrar la incidencia y reconciliarla con el operador, manteniendo la
identidad original. El propietario debe aprobar reglas de corrección y
reapertura antes de su activación.

## Contrato y consentimiento

[JSON Schema v1](SISTENOVO-ATTRIBUTION-SCHEMA-V1.json) y
[fixtures sintéticos](SISTENOVO-ATTRIBUTION-FIXTURES-V1.json) son canónicos en
Infra. Cada consumidor fijará por SHA ambos artefactos, verificará su digest
y ejecutará los mismos casos en CI. Si se vendorizan, comparar bytes contra el
origen. Un cambio incompatible requiere otra versión y pruebas cruzadas.

El esquema valida el valor de `attribution`. Después de normalizar en
runtime, descartar claves desconocidas recursivamente y validar el esquema.
Limitar el objeto serializado UTF-8 a 32 768 bytes antes de reenviar. Probar
límites en caracteres Unicode en los tres runtimes y constraints efectivos.
IDs inválidos se descartan enteros, preservando bytes y capitalización de los
válidos. Solo rutas públicas permitidas, sin query, fragmento, credenciales ni
parámetros de ruta con datos personales. Referrer reducido a origen HTTP(S).
Validar fechas con offset, evitar reloj futuro fuera de tolerancia por acordar.
`captured_at` expresa llegada observada y no acredita tiempo de clic.
`first_visit_at` se limita al ciclo consentido observado, o queda nulo.

La fuente de verdad es el flujo del banner de PR #7. El motor lee
`localStorage["sistenovo_consent"]` mediante el lector existente y se suscribe
al evento `dataLayer` `consent_update` para releerlo. No crear un almacén
paralelo de consentimiento. El evento carece de payload de permisos. El
registro contiene `version`, `value` y `savedAt`. El lector descarta
versiones inválidas, fechas futuras y estados vencidos tras seis meses
calendario. Revalidar también antes del submit y ante el evento de storage
en otra pestaña. Usar `savedAt` como fecha observada y mapear la versión
existente a una revisión de política documentada. Los campos se asignan
según el mapeo explícito de PR #7, que emite el valor del banner a
`ad_user_data` por separado de `ad_storage`. Solo una lectura válida y ese
mapeo permiten obtener `ad_user_data=granted`. Si el almacenamiento falla
durante la retirada, invalidar en memoria y cerrar la captura hasta
confirmar el estado, incluso si queda un valor antiguo legible.
[Web index.html:17–52](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/index.html#L17-L52),
[index.html:76–95](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/index.html#L76-L95).
GDPR comercial, Google Consent Mode v2, UET y Clarity
conservan su semántica. Propuesta conservadora pendiente: capturar datos de
Google con `ad_storage=granted`, de Microsoft con
`microsoft_ad_storage=granted`, y exigir permiso explícito aplicable a cada
otro proveedor antes de capturar sus IDs. El contrato admite los siete IDs.
La enmienda ADR-19 delimita el alcance de producción de PR #7 a Google y Microsoft. Para exportar exigir permiso vigente aplicable
al proveedor y, para Google, `ad_user_data=granted`. Analytics y
personalización se registran como señales separadas. Unknown y denied cierran
la vía publicitaria para su finalidad. Si el almacenamiento falla, enviar el
formulario comercial sin atribución persistida. Ninguna caída de atribución
impide un lead válido.

### Evidencia operativa de consentimiento y retirada

- **Snapshot del envío.** Evidencia inmutable de permisos declarados, fecha y
  política para ese formulario, sujeta a eliminación legítima.
- **Estado posterior.** Propuesta: registrar en CRM por envío y finalidad
  cada confirmación, retirada o estado desconocido, con fecha, procedencia
  y operador o referencia verificada. Un snapshot previo no prueba vigencia.
- **Retirada correlacionada.** Propuesta: solicitud autenticada o canal de
  privacidad operado con verificación de identidad, que localice formularios
  en CRM y registre la retirada para los afectados. Desde el navegador,
  borrar atribución y candidatos pendientes, incluso entre pestañas, sin
  identificadores nuevos, fingerprinting ni persistencia alternativa. Una
  retirada anónima puede no asociarse a envíos previos; no inferir identidad.
- **Expiración.** Distinguir caducidad de toque, vigencia de la autorización
  operativa y ventana de destino. Cualquiera que venza bloquea su uso.
- **Evidencia de exportación.** Antes de generar y descargar, comprobar
  concesión explícita en snapshot y evidencia operativa vigente, alcance del
  proveedor y ausencia de revocación conocida. Registrar referencias y
  códigos de decisión, sin hashes ni PII. Sin verificación suficiente,
  bloquear exportación real y excluir con motivo. Reconciliar copias ya
  entregadas con el custodio.

PR #7 acredita señales Google, Microsoft y Clarity, con un valor de banner
compartido que se mapea a campos explícitos. El alcance comercial y legal
para matching de Google y Microsoft requiere revisión de política y
configuración. Meta, LinkedIn y TikTok requieren autorización específica
acreditada antes de persistir sus señales; el permiso Google no la concede.

## Política de atribución y ambigüedad

| Entrada | Actualización y resultado |
|---|---|
| Directa, reload, navegación interna | No crear ni renovar toques. Limpiar los vencidos. |
| Orgánica observada | Clasificar mediante referrer externo HTTP(S) de buscador reconocido, sin señal de campaña pagada contradictoria. Actualizar último no directo, conservando el último pagado y bloqueo previo. Referrer externo no acreditado como buscador se clasifica referral. Las visitas sin señal verificable no se clasifican como pagadas. |
| Campaña pagada acreditada | Proveedor por ID opaco autorizado o por configuración de campaña pagada auditada, con correspondencia exacta y versionada de UTMs. UTMs aisladas y email no acreditan plataforma. Una nueva adquisición pagada autorizada y consistente actualiza last_paid_touch; puede reemplazar un candidato por un proveedor sin export soportado, que queda excluido. |
| Repeticiones | Valores idénticos repetidos se colapsan sin alterar el ID. Reobservar el mismo clic no renueva timestamps. Distintos valores no vacíos del mismo parámetro de ID se descartan enteros y generan bloqueo. Una UTM repetida con valores discordantes se descarta; si de ella depende identificar el pago, aplicar bloqueo. |
| IDs y UTMs contradictorios | IDs de proveedores distintos o contradicción con campaña configurada generan last_touch con `acquisition=ambiguous_paid`, proveedor null y sin IDs/UTMs publicitarios, y marcador `paid_ambiguity_at`. Registrar solo la señal mínima dentro de un ciclo con permiso aplicable; sin permiso omitir objetos publicitarios. No existe prioridad de proveedor. gclid/gbraid/wbraid del mismo proveedor son complementos compatibles a nivel de adquisición; el importador valida la combinación efectiva. |
| Bloqueo | Preservar el anterior last_paid_touch. Si existe paid_ambiguity_at, excluir automáticamente como AMBIGUOUS_PLATFORM aunque cambie last_touch por orgánico. Solo una nueva adquisición pagada autorizada, inequívoca y estrictamente posterior, o una resolución autorizada y trazable, borra el bloqueo. En empate gana el bloqueo. Al vencer el marcador, el candidato previo ya ha vencido con el mismo límite máximo; eliminar ambos en una operación. |
| Independencia | Cada toque vence cuando ahora ≥ captured_at + 90 días. Si first vence, permanece nulo hasta observar adquisición nueva elegible; una adquisición ambigua nunca inicializa first. Ejemplo Google día 1 → Microsoft día 5 → orgánico día 10: first Google, last orgánico, paid Microsoft. Conversión día 20 tiene como único candidato Microsoft. |
| Sin candidato, vencido, no soportado o sin identificador | Resultado sin plataforma y motivo. No retroceder a first_touch ni a campañas anteriores. Modelo acotado, sin reconstrucción de clics ni historial completo de campañas. El hash Google solo es elegible con evidencia independiente de adquisición Google. |
| Varios envíos y retries | Snapshot por formulario y oportunidad vinculada. Misma intención, clave y cuerpo congelado con permiso equivalente. Si el primer POST no ha salido, retirar Ads antes de enviar. Tras resultado incierto, suspender reenvío del cuerpo anterior y resolver con recibo autenticado/reconciliación autorizada. Sin canal, informar y no emitir nueva clave que duplique el lead. |

**Contrato y runtime.** Los toques tienen `acquisition` y `provider` cerrados.
`last_paid_touch` solo admite un toque paid o null. El marcador es un
RFC 3339 con zona o null y no contiene IDs. `consent.provider_permissions`
registra explícitamente google, microsoft, meta, linkedin y tiktok. Para Google
y Microsoft se combina el permiso por finalidad aprobado con sus señales
respectivas. Los otros proveedores quedan unknown hasta acreditación. No
inferir permisos de una clasificación de campaña. Draft 7 valida tipos,
allowlist, tamaño en caracteres, formatos y combinaciones estructurales.
Runtime valida evidencia de clasificación, orden (first_visit ≤ first ≤ last
cuando existan; paid ≤ last), duplicados, expiración, rutas públicas,
tolerancia de reloj, 32 768 bytes UTF-8 y consentimiento. Timestamps
posteriores fuera de tolerancia se omiten, sin inventar una fecha.
La tolerancia debe coincidir entre consumidores y probarse antes de activar.
Con opt-out retirar toques y marcador según alcance, sin habilitar un
candidato anterior por efecto de purga.

## Retención y eliminación

Navegador: 90 días máximo por toque y borrado inmediato al retirar permiso.
Eliminar físicamente al siguiente acceso si estaba cerrado. CRM: plazo
independiente por toque = mínimo de 90 días desde captured_at, finalidad
autorizada y ventana efectiva del proveedor. Envío, inserción, creación,
cierre, CSV, retry y restauración nunca reinician el reloj. Aplicar
vencimiento lógico antes de lectura publicitaria, generación y descarga.
Inventario de borrado: snapshots, UTMs/IDs legacy, atribución de oportunidad,
conversiones, identidades derivadas, staging, cachés y ficheros. Preservar
datos comerciales conforme a su retención y agregados sin identificadores.
Evidencia mínima: política, hora, motivo, resultado y conteos agregados.

Diseño del job: rol segregado y horario autorizado, dry-run por tabla y
motivo con conteos, expurgo transaccional por lotes idempotentes, y nueva
validación de remanentes. Al fallar, bloquear export de afectados, alertar
con códigos y reintentar sin exponer payload. Inventariar backups cifrados
con acceso y expiración propios. Restaurar aislado, reconciliar escrituras,
reaplicar retiradas, supresiones y expiraciones con lista restringida y probar
recibos de idempotencia, avisos y conversiones antes de abrir tráfico.
Revocación tras entrega de CSV exige invalidar la descarga y notificar al
custodio autorizado para borrar copias no importadas o reconciliar el envío.

## Compatibilidad y dependencias

| Web | Lambda | CRM | Resultado previsto en rollout |
|---|---|---|---|
| Legacy | Legacy | Legacy o compatible | Camino preexistente. Revisar exposición raw antes de activar v1; mantener forma de respuesta y UI histórica. |
| Legacy | Compatible | Compatible | Procesar allowlist plana bajo política explícita por cliente. Una negativa explícita prevalece. Sistenovo sin permiso demostrable omite datos publicitarios; acordar ventana de compatibilidad para otros clientes antes de cambiar defaults. |
| V1 | Compatible | Compatible | Snapshot estructurado prevalece. Si es inválido, ausente de permiso o versión desconocida explícita, omitir atribución sin fallback a query. Lead válido continúa. |
| V1 | Cualquiera | Legacy | Combinación bloqueada con flag web apagado. Cualquier proyección a legacy será opcional, consentida y sin truncar. |
| V1 | Legacy | Compatible | Bloqueada hasta que Lambda acepte v1 y preserve el permiso y el snapshot. |
| Ambos formatos en lectura CRM | Compatible | Compatible | Leer snapshot cuando exista y exponer legado como histórico. No reconstruir fechas, no backfill publicitario ni reasignar oportunidades. |

```mermaid
flowchart LR
  B["PR #7 implementado · sistenovo_consent y consent_update"] --> W["Fase 1 · Attribution Engine"]
  P0["Fase 0 · contrato y revisión"] --> W
  P0 --> L["Fase 2 · Lambda"]
  P0 --> C["Fase 3 · snapshot CRM por formulario"]
  W --> E["E2E aislado"]
  L --> E
  C --> E
  E --> O["Fase 4a · productor y CSV"]
  O --> L3["L3 completo en CT637"]
  L3 --> L4["L4 · preflight y smoke autorizados"]
  C --> R["Orden de release"]
  R --> RL["Lambda compatible"]
  RL --> RW["Web compatible con flag apagado"]
```

## Fases y cambios por archivo

Cada fase requiere aprobación y rama/PR borrador propios por repositorio.
Las rutas nuevas y nombres de flags son propuestas. Conservar GTM-PCTN89RW, GTM-K6ZHRH5P, data.sistenovo.es, GA4 G-FKPFKERYV8, Clarity zmc4ruy37e y eventos existentes. Web usa
`amplify.yml` para el build y `.github/workflows/indexnow.yml` para
publicación de URLs al integrar. Lambda carece de workflows GitHub versionados
en el SHA auditado, y documenta CDK y smoke scripts con destinos reales. Esos
smokes quedan fuera de estas pruebas. Verificar reglas de rama y vínculos
de despliegue externos antes de empezar. Infra filtra `crm-security.yml` por el árbol del CRM. Esta
ronda se limita a docs y queda fuera de ese filtro.

| Fase | Archivos y alcance | Aceptación |
|---|---|---|
| 0 | Infra `docs/roadmap/planes/SISTENOVO-ATTRIBUTION-*`, estado y decisiones del roadmap | ADR, contrato, fixtures y auditoría con SHA, matriz y rollback revisados. Resolver explícitamente los gaps antes de los pasos dependientes. |
| [1 Web #154](https://github.com/eduardo152030/mailerblend-platform-infra/issues/154) | `src/pages/Contacto.tsx` cambia a snapshot y conserva eventos; `src/App.tsx` alberga captura global; módulo nuevo `src/lib/attribution.ts` y puente a `src/components/shared/CookieBanner.tsx`; `tests/attribution.spec.ts` sintético. | Siete IDs, seis UTMs, decisión por permiso, navegación, TTL, revocación y retry demostrados en Chromium. Mantener GTM, sGTM, GA4, UET y Clarity y sus señales vigentes. |
| [2 Lambda #156](https://github.com/eduardo152030/mailerblend-platform-infra/issues/156) | En `leads-backend-Form/`: `lambda/handler/index.ts` valida sin romper el lead y conserva errores, `types.ts` tipa v1, `adapters/crm.adapter.ts` proyecta contrato, módulo validador nuevo. Revisar `lib/leads-backend-form-stack.ts` y ampliar `lambda/handler/test/crm-adapter.test.mjs` con tests aislados de handler y adaptador. | Paridad de fixtures, precedencia, abstención con negativa explícita, OPTIONS y POST, errores/retry y logs redacted. Acreditar configuraciones de stage y orígenes permitidos. |
| [3 CRM #157](https://github.com/eduardo152030/mailerblend-platform-infra/issues/157) | En `services/infra-composable-crm/`: migración versionada up/down en `database-schemas/`; `api/app/routers/v1/intake.py` y modelo aplicable persisten snapshot por `formulario_id` en la misma transacción; `ContactosPage.tsx` y `OportunidadesPage.tsx` enseñan atribución por envío con permisos; tests API y restauración. | Preservar scoring, históricos, receipts, FK y rollback; concurrencia crea una fila por envío, versiones anteriores siguen leyendo. Sin click ID el lead y su oportunidad siguen disponibles. Vincular el dato comercial del envío original para derivación CRM de SHA-256 solo con permiso. |
| [4a Offline #155](https://github.com/eduardo152030/mailerblend-platform-infra/issues/155) | Reusar `api/app/routers/v1/oportunidades.py`, `conversiones_offline.py`, `ConversionesOfflinePage.tsx` y tabla actual. Añadir migración reversible con vista SQL y unicidad, derivación de hash en CRM y un export CSV por destino con vista previa y motivo de exclusión. | Importe neto exacto, proveedor único, permiso y ventana revalidados, CSV probados con datos sintéticos, estados pending/exported/excluded y generación idempotente por oportunidad y acción. |
| 4b · futura | Diseñar evolución del registro y adaptadores de 4a hacia lotes, `confirmed`/`rejected`, reconciliación y llamadas a Data Manager API y Microsoft Advertising. | Solo diseño sin fecha. Cualquier implementación y llamada a Ads requiere autorización posterior. |

### Fase 4a · vista SQL y CSV para carga manual

Inventariar todas las rutas que asignan Qualified, incluida cualificación
inicial, y reconciliar contratos confirmados con la oportunidad ganada.
Usar `NUMERIC`/Decimal, moneda ISO y fecha del evento comercial. El neto
procede de una fuente autorizada. Mantener diferenciadas la cualificación
y la venta: Qualified se guarda NULL, cero real conserva su significado y
Won usa `NUMERIC`/Decimal. Fuente de autoridad: contrato confirmado o
importe de oportunidad conciliado con ese contrato en flujo autorizado.
Registrar referencia a revisión, moneda, plazo mínimo, descuentos,
ajustes y fecha de confirmación. 500 EUR/mes por 12 meses garantizados
son 6000 EUR netos antes de descuentos. Sin mínimo, incluir únicamente el
importe exigible confirmado. Si no puede determinarse, excluir como
MISSING_COMMITTED_NET_VALUE con resolución comercial. No reescribir los
importes 300/900 históricos: identificarlos como legacy y excluir del
export V1 cuando carezcan de fuente, permiso o identidad verificables.

La vista SQL restringida expone la decisión operativa, con referencia al
envío y rol de exportación separado. La tabla existente, con extensión aditiva y restricción
única por tenant, oportunidad y acción mantiene proveedor ganador,
`pending`, `exported` o `excluded`, motivo y referencia opaca a evidencia.
Previsualizar no consume la identidad. Revalidar permiso, ventana y versión
de mapeo antes de emitir. Transacción y claim por identidad evitan emisiones
concurrentes. `exported` significa que el archivo quedó emitido, con
checksum y operador, sin resultado del proveedor. Una descarga fallida se
reconcilia con el mismo artefacto si el permiso sigue vigente. La retirada
bloquea nuevas descargas y exige reconciliar copias ya entregadas. Definir
política de reapertura y correcciones sin generar una identidad nueva.

### Evaluación ordenada y artefacto

Primer fallo determina el motivo: comprobar oportunidad, formulario y
snapshot. Con snapshot, comprobar retirada, supresión y permiso general
si se conocen, luego bloqueo y candidato (AMBIGUOUS_PLATFORM o
NO_PAID_TOUCH según corresponda),
clasificación y destino (UNSUPPORTED_PLATFORM), permiso específico al
envío (CONSENT_DENIED o CONSENT_UNKNOWN), revocación/supresión
(CONSENT_REVOKED), vigencia o falta de prueba (CONSENT_EXPIRED o
CONSENT_NOT_VERIFIABLE), caducidad del toque (EXPIRED_ATTRIBUTION), evento
y fecha válidos (INVALID_COMMERCIAL_EVENT o INVALID_CONVERSION_TIMESTAMP),
ventanas de evento y carga (OUTSIDE_CONVERSION_WINDOW u
OUTSIDE_UPLOAD_WINDOW), identificador/matching requerido
(MISSING_REQUIRED_IDENTIFIER), valor y moneda para venta
(MISSING_COMMITTED_NET_VALUE), acción configurada (ACTION_NOT_CONFIGURED)
y estado idempotente (ALREADY_EXPORTED). Evaluar el bloqueo antes de
comprobar la ausencia de candidato. Las ventanas usan reglas del canal
confirmado y captured_at es una llegada observada, no hora certificada de
clic. No reutilizar un identificador anterior ni afectar la venta comercial.

Previsualizar con rol restringido y motivos, sin PII ni claims. Revalidar al
hacer claim, inmediatamente antes de generar y antes de entregar. Unicidad
por tenant+oportunidad+acción, bloqueo de filas y estado persistido en la
cola existente. Guardar CSV temporal cifrado, restringido y con caducidad
y checksum. Registrar actor, fecha, referencia opaca, versión de mapeo,
conteos y resultado. Expiración, retirada o pérdida de prueba invalidan
la entrega. Excluded conserva motivo y discriminante reevaluable o
definitivo; un gate transitorio satisfecho puede devolver la misma identidad
a pending. Un retry del CSV emitido no crea otra identidad ni confirma
aceptación. Cancelación tras exportación requiere gestión del operador;
ajustes por API quedan en 4b.

Para Qualified, mapear ausencia: Google omite valor si el mapeo lo admite.
Microsoft solo omite valor y moneda si el valor por defecto del objetivo
está explícitamente configurado y autorizado sin atribuir ingresos ficticios.
Si el canal exige un número o aplica valor no aprobado, excluir con
VALUE_MAPPING_UNSUPPORTED. Nunca introducir un cero en sustitución silenciosa.
Usar un serializador CSV con campos tipados y rechazar fórmulas en texto
libre. El escapado CSV por sí solo no neutraliza fórmulas.

**Derivación Google en CRM.** Justo al preparar las filas elegibles, consultar
el email del envío consentido original, evitando sustituirlo por el email
actual del contacto. El INSERT versionado de `formulario_web` no conserva email original.
Cotejar el catálogo efectivo y repositorios autorizados en preflight.
Si no existe un dato recuperable por envío, proponer referencia a identidad
original inmutable o registro cifrado y acotado por `formulario_id`, con
rol segregado y purga; requiere decisión de privacidad. Sin identidad
original verificable el caso queda excluido. Hash y CSV son datos personales
seudonimizados, sujetos a acceso y retención. Solo si el snapshot contiene
`ad_user_data=granted` y el permiso sigue vigente, validar y normalizar el
email, derivar SHA-256 sobre UTF-8 y serializar en hexadecimal de 64
caracteres. Recortar espacios y pasar a minúsculas. Conforme a Data Manager
API, eliminar espacios residuales y, para gmail.com/googlemail.com, quitar
los puntos y el sufijo que comienza con `+` del local-part. En otros
dominios conservar puntos y sufijo. Opcionalmente normalizar el teléfono a
E.164 con país verificable y hashearlo con SHA-256. No inferir el permiso de
GDPR ni de `ad_storage`. No incluir email, teléfono ni hashes en el contrato
Web/Lambda, UI, logs o telemetría de diagnóstico. Derivar en memoria, sin
columna de hashes persistente; el archivo autorizado se protege como dato
personal y caduca. No generar ni almacenar hashes sin el permiso explícito. Para matching ECL sin GCLID, Google requiere que el tag capture datos proporcionados por el usuario conforme a configuración y consentimiento. Verificar con operador de Ads y prueba autorizada que el identificador original normalizado corresponde a la señal de alta y que acción y conexión coinciden. Fase 0 no cambia etiquetas ni expone identificadores.
[Normalización Data Manager API](https://developers.google.com/data-manager/api/devguides/concepts/formatting).

| Destino | Mapeo 4a y validación previa a activar |
|---|---|
| Google Ads Data Manager | Fuente local CSV con cabecera y mapeo en la interfaz para Enhanced Conversions for Leads. Validar hora del evento con zona, acción/destino, origen web, importe y moneda donde apliquen, email SHA-256 y teléfono opcional, e ID estable si el canal lo admite. Preservar gclid/gbraid/wbraid como complementos del modelo; mapear solo los que la conexión admita. Data Manager documenta GCLID opcional cuando el tag está configurado para User-Provided Data. Verificar esa configuración, términos y mapeo de hashes sin contaminación de tracking. Si exige GCLID y el envío carece de él, excluir el caso hasta resolver el requisito del canal. No activar ni cambiar el tag desde Fase 0. [Carga local](https://support.google.com/google-ads-data-manager/answer/18830071) · [Esquema de importación](https://support.google.com/google-ads-data-manager/answer/14184381?hl=en) |
| Microsoft Advertising | Descargar la plantilla vigente y comprobar `Microsoft Click ID`, `Conversion Name`, `Conversion Time`, `Conversion Value` y `Conversion Currency`; validar zona, nombre exacto de objetivo y ventana. Mantener MSCLKID exacto y no incluir hashes Google. [Importación offline Microsoft](https://help.ads.microsoft.com/apex/index/3/en-ca/56710) |

Verificar las plantillas y conexiones de destino antes de congelar
cabeceras con fixtures CSV. La identidad interna es estable incluso si el
proveedor carece de columna para ella. Ninguna prueba carga conversiones
reales ni ejecuta llamadas Ads. Para la vía 4b diseñar los mapeos a evento,
destino, identidad, consentimiento y diagnóstico de Data Manager API,
revalidando requisitos de identificadores por ruta y cuenta antes de
implementar. [Eventos offline Data Manager API](https://developers.google.com/data-manager/api/devguides/events/google-ads/offline/send-events)
· [Retirada de UploadClickConversions para nuevos integradores](https://developers.google.com/google-ads/api/docs/conversions/upload-offline).

## QA oficial y niveles de evidencia

CT637 `infra-sistenovo-qa` es el entorno oficial integrado. El
[inventario versionado](../../../inventory/services/infra-sistenovo-qa.yml)
declara VMID 637, 3 vCPU, 3 GiB de RAM, 1 GiB de swap, 15 GiB y HTTPS por
proxy privado. Sus notas pendientes no sustituyen la evidencia de cierre y
reconstrucción del [PR #130 integrado](https://github.com/eduardo152030/mailerblend-platform-infra/pull/130).
Merge de #130: `2f8fc838723ad760b44f485d433a9961f6fd0259`. El [plan maestro](SISTENOVO-REMEDIATION-PLAN.md) acredita 79 envíos QA,
76 oportunidades, 79 avisos y cinco negativos sin persistencia. Son
resultados históricos de R2. Los planes [QA](SISTENOVO-R2-QA-PLAN.md) y
[ciclo de vida](SISTENOVO-R2-LIFECYCLE-PLAN.md) documentan el ensayo previo
con CT103/AWS QA. Para V1 rige el [runtime reproducible de CT637](../../../services/infra-sistenovo-qa/runtime/README.md)
y el empaquetado por revisiones de #130. La [evidencia operativa de monitorización](CT637-MONITORING-PLAN.md) acredita salud histórica de CT637 al 01/12/2026. Preservar CT618, CT9618, CT103,
servicios, volúmenes y datos sintéticos existentes en CT637, GoTrue y
Mailpit. No crear otro CT ni stack permanente.

| Nivel | Evidencia exigida |
|---|---|
| L1 · Unitario | Reloj fijo, decisiones del motor, normalización, persistencia y elegibilidad. |
| L2 · Contrato e integración aislada | Fixtures estructurales del esquema y pruebas semánticas Web/Lambda/CRM por separado. Chromium intercepta el POST productivo y bloquea tracking. Las pruebas PostgreSQL de transacciones y restore usan una copia desechable aislada. |
| L3 · E2E real CT637 | Chromium → Web QA → gateway privado → handler Lambda real empaquetado y ejecutado en Node → CRMAPI → PostgreSQL aislado → CRM UI autenticada → Qualified y Ganado → registro de conversión → CSV sintético. Registrar SHA/digests, IDs sintéticos y contadores por paso, con tracking externo bloqueado, correo solo en Mailpit y ninguna carga Ads. |
| L4 · Preflight y smoke productivo | Metadatos de despliegue y catálogo efectivo, CORS y logs saneados, IAM y configuración de stage, restore acreditado y smoke de alcance autorizado. L2 no sustituye L3. L3 no acredita el runtime AWS. |

El adaptador HTTP QA construye eventos REST API Gateway v1, conserva headers
y query y aplica su propio rate limit. El handler de negocio es el bundle
real con secretos QA. Este camino no verifica IAM, CloudFormation, stages,
CORS efectivo, cuotas, cold starts ni observabilidad de Lambda real. Antes de L3, demostrar aislamiento con allowlist de red y navegador, DNS y
configuración de endpoints privados, base sintética, SMTP solo Mailpit y
registros redacted de solicitudes bloqueadas a Ads y producción. No sustituir
respuestas del handler en L3. El
POST interceptado L2 debe bloquear
`https://exnixipxv8.execute-api.eu-west-1.amazonaws.com/prod/api/leads/submit`.
Ningún nivel ejecutado en esta ronda salió a producción.

## Matriz de pruebas

Los fixtures JSON prueban la forma, formatos y límites por campo. Los
controles de negocio, orden temporal, 32 KiB y permiso pertenecen a runtime
y E2E. Validación de cierre: metaesquema Draft 7 y 35 fixtures estructurales (14 válidos, 21 inválidos), incluida comprobación explícita de fecha real con zona. Se especificaron 78 vectores semánticos; su ejecución queda pendiente.
L1–L4 de la implementación permanecen pendientes.

| Prueba | Oráculo |
|---|---|
| Permiso concedido, rechazado, desconocido, granular y retirado; pestañas y storage bloqueado | Sin permiso aplicable no hay ID persistido ni enviado. Lead válido continúa. Señales Consent Mode v2, UET, Clarity y eventos `form_submit`, `generate_lead`, `conversion` se conservan sin tracking real. |
| Landing, navegar a contacto, reload, regreso, segunda campaña, acceso orgánico | Snapshot conserva primer toque y último no directo según política. Reload no mueve timestamps ni expiración. |
| 89/90 días, expiración independiente, IDs repetidos y conflicto | Solo campos vigentes son candidatos. Reloj fijo, unicidad y motivos reproducibles. |
| Campos malformados y desconocidos, tamaños, UTF-8, protocolos, query y fragmento | Contrato estricto después de proyectar allowlist, valores válidos exactos, URL saneada y lead aceptado. |
| V1 con raw, v1 inválido, legacy sin/ con ID, cabeceras CORS | V1 precede sin reintroducir descartes. OPTIONS y POST preservan Idempotency-Key y comportamiento previsto de error. |
| Retries idénticos, payload distinto, error de red, retirada y alta concurrente | Replay consistente, 409 para conflicto, conciliación segura y una transacción por clave. |
| Mismo contacto con dos envíos, oportunidades distintas y sin formulario | Snapshots independientes y oportunidades enlazadas; lectura legacy intacta. |
| Qualified inicial y por transición, Won y contrato confirmado | Un evento lógico por oportunidad y tipo; valor neto exacto, divisa y tiempos verificables. |
| Último orgánico, plataforma no soportada, conflicto, ventana y revocación | Solo un proveedor elegible. Verificar motivo de exclusión y revalidación en entrega. |
| Hash Google por envío y mapeo CSV | Vectores sintéticos de Gmail/Googlemail con puntos y alias, dominio no Gmail, espacios, E.164 válido/inválido y hex SHA-256. Con denied/unknown y con revocación no se deriva hash. Probar email editado después del envío, CSV sin PII en claro y ruta sin GCLID solo cuando el mapeo la admite. |
| Vista previa, descarga concurrente, reintento y reconciliación | pending/exported/excluded y motivo verificables; una emisión por oportunidad y acción, ambos CSV contrastados con plantillas, sin envío Ads. |
| Migración up/down y restore aislado | Conteos agregados, FK, esquema y flujos comerciales preservados; reaplicar con datos pre-v1. |

| Nivel adicional | Casos y aceptación |
|---|---|
| L1/L2 · Semántica | Permiso granular por proveedor, denied/unknown, expiración y retirada. TTL exactamente antes, en y después de 90 días. Orden de first/last/first_visit, mismos timestamps, futuros dentro/fuera de tolerancia aprobada. Parámetros duplicados idénticos o divergentes, IDs cruzados, Unicode con astrales y límites por carácter y UTF-8 en ambos bordes, y objetos justo por debajo, en y encima de 32 KiB en todos los runtimes. |
| L2 · Base aislada | Cambio de email del contacto conserva identidad original por formulario; concurrencia de productor, reentrada y export conserva una identidad; restore y repetición reaplican borrado de privacidad, incluidas proyecciones y lotes. |
| L2/L3 · CSV | Rechazar valores capaces de ejecutar fórmulas (`=`, `+`, `-`, `@`, tabuladores o saltos de línea en campos libres, incluso tras espacios) y verificar escaping de comillas, separadores y CR/LF. Tratar números y fechas como tipos y validar identificadores exactos. Probar compatibilidad de plantillas sin mutar IDs. |
| L3 · Aceptación comercial | Casos separados de Qualified inicial, transición, Ganado, cancelación y reapertura. CRM UI y SQL reflejan exactamente una conversión por acción, neto y moneda exactos o motivo de exclusión. Probar click ID ausente, email original frente a contacto editado, revocación y bloqueo de descarga concurrente. |

### Vectores semánticos sintéticos por ejecutar

Cada fila define entrada y estado inicial (vacío si no se indica), permiso
aplicable (concedido y verificable por finalidad si no se indica), reloj
(2026-12-01T10:00:00Z fijo, salvo desplazamiento indicado), salida
normalizada, decisión y motivo de elegibilidad. «Candidato» significa
elegible por atribución con las demás puertas del caso satisfechas.
«Sin export» indica inelegibilidad o ausencia de evento comercial.
Usar IDs TEST del fixture, fechas derivadas del reloj fijo, dominio
`example.test` para identidades ficticias, y protecciones de egress L2/L3.
Estas especificaciones son oráculos de implementación y no resultados.

| Caso | Entrada / estado | Salida, decisión y elegibilidad esperadas |
|---|---|---|
| A01 | Landing gclid | First, last, paid Google; candidato Google. |
| A02 | Landing msclkid | First, last, paid Microsoft; candidato Microsoft. |
| A03 | Cada ID por separado: gclid, gbraid, wbraid, msclkid, fbclid, li_fat_id, ttclid | Siete variantes: valor exacto, proveedor correcto. Google/Microsoft candidatos según canal; Meta/LinkedIn/TikTok excluidos UNSUPPORTED_PLATFORM. |
| A04 | Seis UTMs permitidas en campaña autorizada | Seis campos, sin datos fuera de allowlist; candidato del mapeo auditado. |
| A05 | Navegación interna con adquisición previa | Tiempos y candidato intactos. |
| A06 | Reload con mismo ID | Identidad y caducidad intactas. |
| A07 | Retorno directo | Conservar tres toques, mismo candidato. |
| A08 | Adquisición no directa nueva | First válido permanece; last cambia; paid solo cambia si pagada inequívoca. |
| A09 | Google → Microsoft → orgánico | First Google, last orgánico, paid Microsoft; solo Microsoft candidato. |
| A10 | Pagado → orgánico → directo | Last orgánico, paid intacto; candidato anterior permanece vigente. |
| A11 | first día 0, paid día 4, last día 9; reloj día 90, 94, 99 | Vencen respectivamente; tras día 94 EXPIRED_ATTRIBUTION si hay evidencia, en otro caso NO_PAID_TOUCH. |
| A12 | Toque a 89 d exactos, 90 d −1 ms, 90 d exactos y +1 ms | Vigente en primeros dos; expirar los otros sin renovar. |
| A13 | Storage inaccesible o JSON corrupto | Dos variantes: comercial válido, estado limpio y sin Ads; CONSENT_NOT_VERIFIABLE. |
| B01 | Grant vigente | Señales y permisos explícitos; solo proveedor autorizado candidato. |
| B02 | Denied | Sin IDs, UTMs Ads o hash; CONSENT_DENIED. |
| B03 | Unknown | Mismo resultado comercial; CONSENT_UNKNOWN. |
| B04 | Cierre de seis meses calendario de PR #7 | Registro vencido, CONSENT_EXPIRED cuando se conoce el vencimiento; sin Ads. |
| B05 | Google concedido / Microsoft denegado | Landing Microsoft descartada; CONSENT_DENIED para Microsoft. |
| B06 | Meta, LinkedIn o TikTok desconocido | Tres variantes, omitir ID respectivo, CONSENT_UNKNOWN. |
| B07 | ad_storage granted, ad_user_data denied | Nunca derivar hash; ruta ECL inelegible por CONSENT_DENIED. |
| B08 | Retirada antes de enviar | Limpiar local y enviar comercial sin Ads; CONSENT_REVOKED. |
| B09 | Retirada correlacionada después de enviar | Suprimir snapshot publicitario y candidatos; CONSENT_REVOKED. |
| B10 | Retirada antes de export | Bloquear claim y descarga; CONSENT_REVOKED. |
| B11 | Retirada en otra pestaña | Invalidar caché y cuerpo pendiente; CONSENT_REVOKED. |
| B12 | Falla persistir retirada | Cachear denegación operativa en memoria y cerrar captura; CONSENT_NOT_VERIFIABLE si el registro no se confirma. |
| B13 | Snapshot antiguo sin prueba vigente o retirada anónima | Sin inferir identidad ni grant actual; CONSENT_NOT_VERIFIABLE. |
| C01 | gclid y msclkid | Marcador con hora, last ambiguo sin IDs; AMBIGUOUS_PLATFORM. |
| C02 | Google y LinkedIn, con permisos aplicables | Igual bloqueo; ninguna prioridad. |
| C03 | Paid previo → ambiguo → orgánico → pagado posterior legítimo | Preservar paid anterior bloqueado tras orgánico; solo tras pago posterior limpiar el marcador y evaluar nuevo candidato. |
| C04 | Dos valores distintos del mismo ID | Descartar clave, registrar marcador; AMBIGUOUS_PLATFORM. |
| C05 | Mismo ID repetido en URL y luego en reload | Colapsar sin truncamiento ni renovación. |
| C06 | Tres tipos de ID Google | Mismo proveedor, respetar restricciones del canal; MISSING_REQUIRED_IDENTIFIER si ninguna combinación admitida. |
| C07 | UTM configurada contradice ID | Marcador, AMBIGUOUS_PLATFORM. |
| C08 | Meta autorizado después de Google | Paid Meta reemplaza Google; UNSUPPORTED_PLATFORM. |
| C09 | Vence el marcador posterior a pago anterior | Eliminar ambos sin fallback; EXPIRED_ATTRIBUTION si hay evidencia admisible. |
| D01 | Campo desconocido | Proyección cerrada; campo omitido en runtime y rechaza el objeto crudo en schema. |
| D02 | ID de 1024/1025 puntos de código | Límite exacto admitido según canal; exceso descarta ID completo. |
| D03 | URL inválida o protocolo no HTTP(S) | Dos variantes; eliminar URL inválida, conservar comercial. |
| D04 | URL con credenciales, query o fragmento | Rechazar credenciales; limpiar query/fragmento sin guardar raw. |
| D05 | Ruta fuera de allowlist, referrer inválido | No transmitir URL privada; referrer válido únicamente origen. |
| D06 | Fecha inválida o sin offset | Rechazar toque completo, sin fecha sintética. |
| D07 | Fecha futura hasta tolerancia acordada y posteriormente | Dentro de tolerancia según gate; fuera descartar. |
| D08 | first_visit > first o paid > last | Invalidar relación y su candidato, sin reordenar para inventar historia. |
| D09 | Unicode astral, 32767/32768/32769 bytes serializados | Paridad JS/Python/DB, incluidos escapes y caracteres multibyte; último omite atribución. |
| E01 | Mismo contacto y dos formularios | Dos snapshots independientes; cada oportunidad toma su formulario. |
| E02 | Dos oportunidades vinculadas a envíos distintos | Identidades por oportunidad/acción y candidato propio. |
| E03 | Replay simultáneo, mismo cuerpo y clave | Un recibo y una escritura; respuesta reproducible. |
| E04 | Misma clave, payload diferente | 409 compatible, sin otra oportunidad. |
| E05 | Respuesta perdida tras commit | Recuperar recibo con canal autorizado; sin duplicados. |
| E06 | Retirada tras resultado incierto | Suspender replay publicitario, reconciliar sin nueva clave, CONSENT_REVOKED si correlacionada. |
| E07 | Contacto editado después del envío | Usar la identidad original elegible; sin evidencia, MISSING_REQUIRED_IDENTIFIER. |
| E08 | Fallo de escritura de snapshot/recibo | Rollback transaccional, ningún candidato parcial. |
| E09 | Cliente y filas legacy | Campos y semántica legacy según matriz; excluir histórico del CSV V1 sin evidencia. |
| F01 | Qualified desde intake | Un evento en registro compartido, valor nulo. |
| F02 | Transición Qualified, incluida reentrada | Misma semántica y unicidad de acción, valor nulo. |
| F03 | Qualified nulo frente a venta real cero | Dominios distintos; canal que exige número no autorizado excluye VALUE_MAPPING_UNSUPPORTED. |
| F04 | Ganado con neto factual de 123.45 EUR | 123.45 decimal, moneda exacta; una plataforma. |
| F05 | 500 EUR/mes por 12 meses garantizados | 6000 EUR netos antes de descuentos. |
| F06 | 500 EUR/mes sin mínimo futuro | Solo importe exigible documentado; nunca extrapolar 12 meses. |
| F07 | Compromiso 6000 menos descuento contractual 125.25 | 5874.75 EUR netos, sin IVA añadido. |
| F08 | Compromiso neto indeterminable | MISSING_COMMITTED_NET_VALUE; venta comercial intacta. |
| F09 | Reapertura y contrato cancelado, antes/después de export | Cuatro variantes: reevaluar misma identidad; excluir antes o reconciliar después, sin duplicados. |
| F10 | Dos productores concurrentes y dos señales de plataforma | Una fila por acción; ganador único cuando inequívoco, AMBIGUOUS_PLATFORM si conflicto. |
| F11 | Paid ineligible con first Google elegible antiguo | Excluir con motivo del paid actual, sin fallback. |
| G01 | Google gclid, gbraid y wbraid por canal | Tres variantes, preservar ID exacto y confrontar plantilla; excluir si canal no admite matching. |
| G02 | ECL original, teléfono opcional e identidad editada | Hash original normalizado por CRM, alias Gmail y dominio no Gmail; solo con permiso, evidencia y canal. |
| G03 | MSCLKID válido y acción exacta | CSV Microsoft, fecha con zona, moneda e importe solo según mapeo aprobado. |
| G04 | Plantilla Google sin GCLID, combinaciones y falta de autorización | Solo si tag User-Provided Data y mapeo de cuenta lo admiten; sin prueba, no exportar. |
| G05 | Campos con fórmula, prefijo tras espacio, separador, comillas y CR/LF | Rechazar fórmula, serializar valores permitidos sin alterar IDs; motivo de exportación si campo requerido invalida fila. |
| G06 | Claim concurrente y petición repetida | Solo un artefacto lógico; ALREADY_EXPORTED en nueva emisión; reconciliar misma referencia. |
| G07 | Toque vencido, ventana de conversión o carga vencida | Tres variantes: EXPIRED_ATTRIBUTION, OUTSIDE_CONVERSION_WINDOW, OUTSIDE_UPLOAD_WINDOW. |
| G08 | Retirada entre preview, generación y descarga | Bloquear entrega y retirar artefacto; CONSENT_REVOKED. |
| G09 | Purga dry-run, fallo y reintento | Conteos sin IDs; bloquear afectados, expurgo idempotente. |
| G10 | Restore con revocaciones/expiraciones posteriores | Reaplicar purgas y recibos, nunca resucitar datos; sin egress Ads. |
| H01 | Formulario, form_submit, generate_lead y conversion | Conservados y sin tráfico externo en QA. |
| H02 | Consent Mode v2, UET, Clarity consentv2 | Señales existentes y retirada conservadas. |
| H03 | Scoring, lifecycle, SMTP/outbox | Pesos intactos, una notificación en Mailpit según R6 y ciclo comercial intacto. |
| H04 | Roles CRM y procedimientos de recuperación | Acceso segregado, restauración aislada sin afectar CT618, CT9618 ni CT103. |

## Despliegue y rollback propuestos

1. Solo tras aprobación. Identificar hashes efectivos Web/Lambda/CRM,
   catálogo real, permisos, CORS y orígenes. Asegurar backup cifrado y
   restore funcional aislado conforme a [recuperación CRM](../../../services/infra-composable-crm/recovery/RECOVERY.md).
   Medir ventana y reconciliación de nuevas escrituras.
   Confirmar triggers Amplify/IndexNow de Web, CDK y canal de release
   Lambda, workflow por rutas y mecanismo real de release CRM. Verificar
   egress de tracking y correo en CT637, restore y L3 completo antes de
   aprobación productiva. L4 preflight primero; smoke solo con permiso de
   ejecución y alcance acotado tras desplegar.
2. Migración aditiva compatible y CRM, luego Lambda, luego Web. Mantener
   captura y export apagados. Conservar releases previos, imágenes y flags.
3. Smoke aislado aprobado, fixtures, trazas saneadas y métricas de intake,
   4xx/5xx, regeneración de payload, atribución omitida, colas y duplicados.
   Activar v1 por sitio cuando los tres componentes acrediten compatibilidad.
   La activación de export 4a es independiente y exige pruebas y autorización.
4. Si hay altas duplicadas, pérdida comercial, filtraciones o regresión,
   apagar export y captura, revertir Web, Lambda y CRM en ese orden según
   compatibilidad y preservar snapshots, recibos y lotes. Ensayar down en
   copia. En producción, evitar down destructivo con datos v1. Si se requiere
   restaurar, reconciliar escrituras posteriores y reaplicar purgas antes de
   abrir tráfico. Revalidar purgas de publicidad, consentimientos, recibos idempotentes, avisos y conversiones.

## Registro de riesgos y gates

| Fase | Responsable / severidad | Evidencia y efecto |
|---|---|---|
| 0 | Arquitectura y Product Owner / alta | Contrato y fixtures validados, revisión independiente y decisión sobre el HEAD final. Aceptación documental solamente. |
| 1 | Web, privacidad / alta | L1/L2, política y rutas aprobadas, fallos de storage y sincronización entre pestañas; autorización Phase 1. Captura por proveedor bloqueada hasta verificar finalidad. |
| 2 | Backend/DevSecOps / alta | Contrato por digest y pruebas de Unicode, CORS efectivo, versionado Lambda, IAM/CDK y logs saneados. Activación bloqueada con terceros legacy incompatibles. |
| 3 | CRM/DBA y privacidad / alta | Catálogo real, migraciones, constraint legacy 255, referencia original protegida, evidencia operativa, supresión y purga reproducible. Retener v1 solo tras autorización y restore aislado. |
| 4a | CRM comercial, Ads y QA / alta | Fuente contractual y revisión, reglas de cancelación/corrección, ventanas, acciones, mapeos de cuenta, prueba de matching, CSV sintético y L3 completo. Bloquear export real sin L4, controles de privacidad aceptados y autorización independiente. |
| 4b | Producto y Ads / futura | APIs, ajustes, confirmación y reconciliación quedan en diseño. Requiere aprobación posterior. |
| L4 | Operaciones/DBA / alta | Efectivos de Amplify/AWS/CT618, CORS, logs, catálogo, triggers, backup y restore, aislamiento tracking/correo L3. Acceso de lectura a estado de CT y OPTIONS verificado; catálogo y releases AWS pendientes. El histórico 0/2 continúa sin reproducción y no es evidencia V1. |

Para una lectura agregada 0/2 futura, fijar el identificador de cohorte
operativa autorizado y ventana documentada, contar formularios de esa
cohorte como denominador y cobertura por campo publicitario en snapshot,
UTM y oportunidad, sin unir filas de otro envío como si fueran propias.
Registrar fecha, permisos, SHA de procedimiento, definición y contadores,
sin devolver PII ni click IDs. Si cohorte o ventana histórica no se pueden
reconstruir, declarar el resultado no reproducible.

### Matriz de responsabilidades

| Referencia | Responsabilidad y dependencia |
|---|---|
| [#109](https://github.com/eduardo152030/mailerblend-platform-infra/issues/109) | R2, QA reproducible CT637. |
| [#112](https://github.com/eduardo152030/mailerblend-platform-infra/issues/112) | R5, scoring y cualificación existentes. |
| [#113](https://github.com/eduardo152030/mailerblend-platform-infra/issues/113) | R6, avisos, SMTP, outbox, dedupe y reconciliación de notificaciones. Aceptación independiente. |
| [#153](https://github.com/eduardo152030/mailerblend-platform-infra/issues/153) | Contrato y aceptación transversal de #154 Web, #156 Lambda, #157 snapshots/retención e identidad CRM, #155 productor/valoración/elegibilidad/CSV. |

La aprobación de ADR-01–15 no autoriza ejecutar estas fases.


## Enmienda ADR-19 · 02/12/2026

El Product Owner confirma PR Web #7 como fuente V1. La decisión
compartida se registra como snapshot validado de navegador por formulario.
Se sustituye la obligatoriedad del emisor independiente en producción.
Se conservan versión, finalidad, fecha, capability, revocación,
supresión y retención. El registro central y un módulo extraído para
otros proyectos quedan como mejoras futuras. Esta decisión técnica
no certifica cumplimiento RGPD.
[Auditoría y contrato actualizado](SISTENOVO-L4-RELEASE.md#captación-y-consentimiento--enmienda-adr-19).
