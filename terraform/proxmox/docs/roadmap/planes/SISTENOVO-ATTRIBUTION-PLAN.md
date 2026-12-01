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

## ADR · Aprobado por el propietario el 01/12/2026

| ID | Decisión |
|---|---|
| ADR-01 | Registrar primer toque y último toque no directo. |
| ADR-02 | `localStorage` first-party con caducidad máxima de 90 días por toque. Reload y navegación interna no renuevan el plazo. |
| ADR-03 | Sin publicidad autorizada, omitir persistencia y envío al CRM de IDs publicitarios y UTMs publicitarias. Sin almacenamiento alternativo. Sigue disponible el formulario comercial con sus validaciones existentes. |
| ADR-04 | Venta equivale a oportunidad ganada o contrato confirmado. |
| ADR-05 | Valor de venta neto de IVA, con precisión monetaria exacta. |
| ADR-06 | Una plataforma ganadora por conversión según último toque elegible. Primer toque disponible para reporting. |
| ADR-07 | Optimizar primero por lead cualificado. Evolucionar a ventas ganadas cuando el propietario confirme volumen y calidad suficientes. |
| ADR-08 | Google usa Enhanced Conversions for Leads como vía principal. gclid, gbraid y wbraid complementan el matching según el canal. El CRM deriva por envío email normalizado y SHA-256; teléfono E.164 hasheado opcional. Exigir `consent.ad_user_data=granted` en el snapshot y permiso vigente. |
| ADR-09 | Diseñar para Google Ads Data Manager y Data Manager API. Desde el 15/06/2026, las nuevas integraciones de conversiones offline usan Data Manager API; Sistenovo queda fuera del camino `UploadClickConversions` (`CUSTOMER_NOT_ALLOWLISTED_FOR_THIS_FEATURE`). |
| ADR-10 | Fase 4a primero: vista SQL y CSV de carga manual Google/Microsoft, estados pending/exported/excluded, motivo e idempotencia por oportunidad y acción. Fase 4b futura sin fecha: lotes, confirmed/rejected y APIs, únicamente en el plan. |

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
El banner actual debe acreditar el alcance de cada permiso antes de activar
captura para esos proveedores. Para exportar exigir permiso vigente aplicable
al proveedor y, para Google, `ad_user_data=granted`. Analytics y
personalización se registran como señales separadas. Unknown y denied cierran
la vía publicitaria para su finalidad. Si el almacenamiento falla, enviar el
formulario comercial sin atribución persistida. Ninguna caída de atribución
impide un lead válido.

Propuesta para la retirada: borrar inmediatamente la clave de atribución,
invalidar snapshots aún sin enviar en todas las pestañas y bloquear lote y
descarga al verificar revocaciones en CRM. Antes del primer export, definir
un mecanismo aprobado para asociar la retirada a los envíos previos
(p. ej., solicitud autenticada o referencia opaca con autorización) y
establecer quién opera la cola y en qué plazo. Una retirada anónima puede no
correlacionarse con un lead anterior. El estado sin verificar bloquea export.

## Política de atribución propuesta

| Caso | Resultado determinista o puerta de decisión |
|---|---|
| Directa, reload, navegación interna | Mantener ambos toques vigentes. Sin adquisición nueva, no actualizar timestamps ni caducidad. Capturar al llegar desde fuente externa o campaña observada. |
| Campaña no directa nueva | Primer toque vigente permanece. Último no directo pasa al nuevo toque. Capturar tarde solo si hay consentimiento y los datos siguen en la landing, usando la hora real observada en esa página, sin recuperar datos de páginas anteriores. |
| Caducidad | Cada toque vence cuando `ahora >= captured_at + 90 días`. Eliminar al leer, antes de enviar y al actualizar. Primer toque vencido permanece nulo hasta observar una adquisición nueva. |
| ID duplicado | Igual tipo y valor exactos para la misma campaña: no renovar. IDs distintos se preservan solo si están autorizados. Valores distintos y repetidos para la misma clave en URL: descartar la clave. |
| IDs de plataformas distintas | Marcar toque ambiguo en evaluación, excluirlo de export hasta decisión del propietario. No desempatar por prioridad implícita de Lambda legacy. |
| Último orgánico o plataforma no exportable tras pago | Propuesta conservadora: conservar el último toque no directo observado y usarlo como candidato de export. Si no es elegible, no exportar. ADR-06 deja por definir si corresponde rastrear un tercer toque pagado elegible o usar first touch como fallback. Requiere decisión antes de activar. |
| Varios formularios u oportunidades | Idempotencia por intención de envío. Cada envío nuevo genera su snapshot y cada oportunidad se vincula al formulario que la originó. Una oportunidad creada sin formulario queda sin atribución hasta contar con una relación verificable aprobada. |
| Retry y cambio de permiso | Con permiso equivalente, congelar bytes y clave por intento lógico. Antes del primer POST se puede regenerar el cuerpo sin ads. Si hubo un POST de resultado incierto, suspender reenvío del cuerpo anterior y resolver estado con un canal de reconciliación autorizado. Caso sin canal: informar y evitar alta duplicada con una clave nueva. Reconciliación compatible con huella existente es puerta de Fases 1–3. |
| Revocación previa a export | Reevaluar al preparar y entregar el archivo. Excluir y anular filas pendientes, conservar solo datos mínimos operativos tras borrado autorizado. Un fichero entregado requiere reconciliación con su custodio. |

## Retención y eliminación

Navegador: 90 días máximo por toque y borrado inmediato al retirar permiso.
Vencimiento lógico incluso si el sitio permanece cerrado, con eliminación
física al siguiente acceso. Propuesta para CRM: limitar identificadores de
marketing al mínimo entre la ventana aprobada de reporting/export y el
límite operativo propuesto de 90 días desde llegada. Mantener el dato
comercial con su política existente. Los importes, estado y métricas
agregadas se conservan según finalidad comercial sin retener el ID de clic.
Definir con privacidad y operaciones plazos de lotes, logs, backups,
reclamaciones y prueba mínima de cumplimiento antes de almacenamiento real.
Purga por job reproducible y trazable, incluyendo snapshots, derivados de
export, vistas y cachés. Aplicar revocaciones y expurgos antes de reabrir
servicio tras restaurar un backup. Restringir acceso a IDs y ficheros por
rol, cifrado y expiración. Registrar solo códigos, contadores y correlación
técnica sin payload, URL original, tokens ni PII.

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
  P0["Fase 0 · contrato y revisión"] --> W["Fase 1 · Web"]
  P0 --> L["Fase 2 · Lambda"]
  P0 --> C["Fase 3 · CRM"]
  W --> E["E2E aislado"]
  L --> E
  C --> E
  E --> O["Fase 4 · conversiones"]
  C --> R["Orden de release"]
  R --> RL["Lambda compatible"]
  RL --> RW["Web compatible con flag apagado"]
```

## Fases y cambios por archivo

Cada fase requiere aprobación y rama/PR borrador propios por repositorio.
Las rutas nuevas y nombres de flags son propuestas. Web usa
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
y la venta, y aprobar el tratamiento del valor de cualificación.

La vista SQL restringida expone la decisión operativa, con referencia al
envío y rol de exportación separado. Un registro persistente con restricción
única por tenant, oportunidad y acción mantiene proveedor ganador,
`pending`, `exported` o `excluded`, motivo y referencia opaca a evidencia.
Previsualizar no consume la identidad. Revalidar permiso, ventana y versión
de mapeo antes de emitir. Transacción y claim por identidad evitan emisiones
concurrentes. `exported` significa que el archivo quedó emitido, con
checksum y operador, sin resultado del proveedor. Una descarga fallida se
reconcilia con el mismo artefacto si el permiso sigue vigente. La retirada
bloquea nuevas descargas y exige reconciliar copias ya entregadas. Definir
política de reapertura y correcciones sin generar una identidad nueva.

**Derivación Google en CRM.** Justo al preparar las filas elegibles, consultar
el email del envío consentido original, evitando sustituirlo por el email
actual del contacto. Verificar dónde se conserva hoy esa identidad y su
retención antes de diseñar el DDL. Solo si el snapshot contiene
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
personal y caduca. No generar ni almacenar hashes sin el permiso explícito.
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

## Matriz de pruebas

Bloquear tracking externo por defecto en Chromium/Playwright y fallar si
alguna petición sale al endpoint real. Interceptar explícitamente el POST a
`https://exnixipxv8.execute-api.eu-west-1.amazonaws.com/prod/api/leads/submit`
y responder en navegador. Full-chain con API Gateway/Lambda simulados o
entorno aislado, PostgreSQL local y proveedores simulados, sin correo real.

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

## Despliegue y rollback propuestos

1. Solo tras aprobación. Identificar hashes efectivos Web/Lambda/CRM,
   catálogo real, permisos, CORS y orígenes. Asegurar backup cifrado y
   restore funcional aislado conforme a [recuperación CRM](../../../services/infra-composable-crm/recovery/RECOVERY.md).
   Medir ventana y reconciliación de nuevas escrituras.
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
   abrir tráfico. Revalidar eventos, consentimientos y estado comercial.

## Riesgos y puertas pendientes

- Revisión de configuración real, CORS y logs, inventario de migraciones e
  índices, y reproducción agregada del dato histórico 0/2.
- Aprobación de granularidad de permisos y retirada correlacionada, retención
  de servidor y ficheros, desempate y semántica de último toque elegible. El
  hash Google no constituye por sí solo evidencia de adquisición Google.
- Fuente autorizada de neto/moneda y contrato confirmado, transición de
  Qualified, reaperturas, reintento con revocación e idempotencia histórica.
- Compatibilidad con otros clientes y límites 1024/128/512/2048/32 KiB.
  El campo histórico de 255 no admite el máximo propuesto.
- Documentar CDK/preflight y configuraciones de build y ramas al inicio
  de la fase correspondiente. No se verificaron configuraciones externas de
  Amplify, Lambda, API Gateway ni de CT618 en esta ronda.
