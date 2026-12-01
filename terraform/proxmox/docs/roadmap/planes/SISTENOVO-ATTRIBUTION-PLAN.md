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

La fuente de permiso es el banner y su estado por finalidad, con política y
fecha observadas. GDPR comercial, Google Consent Mode v2, UET y Clarity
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
| [3 CRM #157](https://github.com/eduardo152030/mailerblend-platform-infra/issues/157) | En `services/infra-composable-crm/`: migración versionada up/down en `database-schemas/`; `api/app/routers/v1/intake.py` y modelo aplicable persisten snapshot por `formulario_id` en la misma transacción; `ContactosPage.tsx` y `OportunidadesPage.tsx` enseñan atribución por envío con permisos; tests API y restauración. | Preservar scoring, históricos, receipts, FK y rollback; concurrencia crea una fila por envío, versiones anteriores siguen leyendo. Sin click ID el lead y su oportunidad siguen disponibles. |
| [4 Offline #155](https://github.com/eduardo152030/mailerblend-platform-infra/issues/155) | Reusar `api/app/routers/v1/oportunidades.py`, `conversiones_offline.py`, `ConversionesOfflinePage.tsx` y tabla actual. Añadir migración y servicio de elegibilidad/lotes, adaptadores de formato Google/Microsoft sin llamadas externas, tests de transición y export. | Una plataforma e identidad por evento, snapshot verificable, consentimiento y ventana revalidados, decimal exacto, lotes deduplicados y dry-run auditable. |

En Fase 4 inventariar todas las rutas que asignan Qualified, incluida
cualificación inicial y transiciones, y reconciliar contratos confirmados con
una oportunidad ganada. Propuesta de clave única por tenant, oportunidad y
tipo de conversión; resolver reapertura y correcciones sin reexportar una
identidad nueva. Usar NUMERIC/Decimal, moneda ISO y fecha del evento
comercial. Importe neto de origen autorizado, sin inferir IVA fijo ni
inventar un valor de cualificación. Configurar ventanas por destino y
registrar motivo de inelegibilidad, manteniendo compra y cualificación como
eventos diferenciados. Diseñar batch idempotente con unicidad SQL y
transacción, roles de previsualización y descarga, auditoría sin valores
identificables y distinción entre preparado, descargado e importación
confirmada externamente. No añadir clientes Ads.

Revalidar canal admitido, mapeo, identificadores, ventana y deduplicación
contra documentación oficial en Fase 4. La documentación de Google dirige
nuevas integraciones a Data Manager y distingue formatos según canal.
[Google Ads](https://developers.google.com/google-ads/api/docs/conversions/upload-offline).
Microsoft: verificar plantilla y elegibilidad de MSCLKID contra el canal elegido
antes de fijar formato. [Microsoft Advertising](https://learn.microsoft.com/en-us/advertising/campaign-management-service/offlineconversion?view=bingads-13).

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
| Vista previa, descargas concurrentes, reintento y conciliación | Sin duplicados ni cambio de identidad; destinos simulados y sin envío Ads. |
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
   Activación export es independiente y exige pruebas y autorización.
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
  de servidor y ficheros, desempate y semántica de último toque elegible.
- Fuente autorizada de neto/moneda y contrato confirmado, transición de
  Qualified, reaperturas, reintento con revocación e idempotencia histórica.
- Compatibilidad con otros clientes y límites 1024/128/512/2048/32 KiB.
  El campo histórico de 255 no admite el máximo propuesto.
- Documentar CDK/preflight y configuraciones de build y ramas al inicio
  de la fase correspondiente. No se verificaron configuraciones externas de
  Amplify, Lambda, API Gateway ni de CT618 en esta ronda.
