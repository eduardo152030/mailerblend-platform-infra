# Fase 7 · Persistencia LSS desde n8n

5 de diciembre de 2026 (Europe/Madrid). [Epic #173](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173).
[PR #303](https://github.com/eduardo152030/mailerblend-platform-infra/pull/303).
Rama `feat/lss-n8n-crm-173`, worktree `/tmp/mailerblend-lss-n8n-crm-173`,
inicio `cb89b6f3bfb91aacfef1389802dce4dc7a73cab7`.

La ronda prepara el grafo contra un mock desechable y verifica el contrato
de [#289](https://github.com/eduardo152030/mailerblend-platform-infra/pull/289).
Entrada histórica SUPERSEDED por execution 8: tras READY_FOR_E2E se vinculó
el secreto dedicado en n8n, se validó el candidato y se ejecutó bajo lock CT637.

## Mock desechable

El [servidor de prueba](../../../tests/crm/fixtures/lss_crm_import_mock.cjs)
se puede arrancar con Node en una estación desechable. Inyectar un valor
generado para esa sesión en `LSS_CRM_IMPORT_MOCK_TOKEN` mediante el entorno
del proceso y ejecutar `node tests/crm/fixtures/lss_crm_import_mock.cjs`
desde el módulo. Escucha solo en loopback. En una instancia local de n8n,
usar una copia del grafo con destino `127.0.0.1:8080` y una credencial
Header Auth separada con ese token. El mock conserva sus IDs en memoria
hasta reiniciar el proceso y solo acepta identidades sintéticas de LSS.
El endpoint compartido y su secreto quedan reservados para READY_FOR_E2E.

## Resultado local

El [grafo candidato](../../../services/infra-sistenovo-qa/lss/workflows/commercial-discovery-crm-mock-qa.json)
queda inactivo y usa un host reservado al mock. El [test de contrato](../../../tests/crm/lss_n8n_import_contract.test.cjs)
ejecuta los nodos Code con un servidor HTTP desechable de loopback.
Verifica alta, replay con los mismos IDs, duplicado con otro lote, 409,
401, fallo recuperable y recibo inválido. El test no ejecuta el motor n8n.

Cada pack cuenta con una identidad sintética y una clave estable de fixture.
El hash de Places, la salida de Gemma y el ID de ejecución quedan fuera
del cuerpo de importación. Una corrección de datos de una identidad ya
importada requiere reconciliación, porque una clave nueva no permite
sobrescribir un lead con hash diferente. No hay reintentos automáticos.
Tras un fallo transitorio o una respuesta incierta, repetir la misma
operación conserva la clave y el cuerpo. Ante conflicto o rechazo de
autenticación, corregir la causa antes de repetir.

Procedimiento histórico ya superado por execution 8: antes del PASS se revisó
la definición contra el contrato desplegado y se cambió el destino a `http://crm-api:8080/v1/linkedin-sourcing/leads/import/service`.
Vincular una credencial n8n **HTTP Header Auth** con cabecera
`X-LinkedIn-Import-Token` y valor provisionado desde
`LSS_CRM_LINKEDIN_IMPORT_SECRET`. Conservar la clave lógica, retirar la
marca `MOCK` del recibo y verificar IDs en el navegador. La prueba
desechable usa un token generado para esa ejecución.

## Paridad funcional

El 5 de diciembre se comprobó CT619 por SSH estricto y PostgreSQL en
transacción de solo lectura. CT619 registra 11 workflows, 0 activos, 7
archivados y 0 ejecuciones. Los dos grafos del
[inventario versionado](../../../services/infra-sistenovo-qa/lss/workflows/ct619-historical-graphs.json)
coinciden con el origen en ID, nombre, estado, versión de nodos y conexiones
principales. Se consultaron 42 nodos de Search & Invite y 10 de Lead
Enrichment, sin leer parámetros ni credenciales.

| Capacidad | Grafo histórico | QA y brecha |
| --- | --- | --- |
| Descubrimiento y pack | `1. LinkedIn Search & Invite - 3 PACKS` · Set All Packs → Get Knowledge Base → Extract Queries → LinkedIn Search People | Select Fixture Pack → Synthetic Discovery → Attach Search Context. GUARDIAN es el fixture por defecto; consultas comerciales pendientes. |
| Enriquecimiento | `2. Lead Enrichment` · Get Unenriched Leads → Enrich with Places; decisión Score >= 70? | Signals Worker y Places sintético validados en ejecución 4; el análisis queda pendiente de revisión humana. |
| Investigación y recomendaciones | Los grafos inventariados contienen enriquecimiento y plantillas; no acreditan el análisis de Gemma. | Prepare Review Evidence → Analyze Evidence with CT630 → Validate CT630 Analysis. Ejecución 4, Gemma 40,641 s, REPUTATION_REVIEW, sin pack ni borrador. |
| Persistencia y trazabilidad | `1. LinkedIn Search & Invite - 3 PACKS` · Import Leads, Track Stats y Log Activity | Map CRM Lead Import → Send CRM Import → Validate CRM Import Receipt. Clave, IDs y replay verificados con mock. Faltan persistencia real, detalle CRM y almacenamiento de investigación. |
| Seguimiento humano | `1. LinkedIn Search & Invite - 3 PACKS` contiene Send Invite y Update Lead | Acciones LinkedIn manuales. La comprobación de detalle y evidencia está pendiente del candidato CRM en QA. |

El [handoff de CT630](LSS-CT630-TRANSPORT-PLAN.md) documenta la ejecución
4 y el control de capacidad vigente. **BLOCKED_PO** para carga autónoma:
el relay exige una ventana temporal gestionada por el operador y un
modelo previamente cargado. Una nueva operación de carga/descarga en
CT630 requiere aprobación del alcance, respetar el lock de inferencia y
el umbral medido en PVE, y acreditar recuperación ante timeout y cierre.
La ronda conserva el transporte cifrado vigente. El alcance propuesto para
aprobación es una operación fija de Gemma QA con la credencial y el comando
forzado existentes. El control de PVE debe conceder una reserva exclusiva
con al menos 22.020.096 KiB disponibles y caducidad verificable. CT630
denegaría peticiones si la reserva falta, está ocupada o no se puede validar.
La operación compartiría el lock global de carga e inferencia, impondría un
presupuesto total de tiempo y descargaría Gemma solo si esa operación lo
cargó. Antes de activar, demostrar rechazo por capacidad, segunda solicitud
ocupada, recuperación de una ejecución interrumpida y preservación de un
modelo previamente cargado por otro consumidor. La reversión recupera el
relay actual y retira la nueva concesión tras drenar conexiones.

El runner pre-30 de #289 fue corregido. La revisión independiente del SHA
`4f6a578883f4823d56c06a863692607cc92cf688` reprodujo un duplicado al
importar la forma normalizada de un perfil histórico con tabulación.
[Hallazgo y evidencia](https://github.com/eduardo152030/mailerblend-platform-infra/pull/289#issuecomment-7427111809). La aceptación E2E requiere READY_FOR_E2E, lock exclusivo de
CT637, capacidad reservada para CT630 y verificación Chromium. #294
depende de #288 y de la decisión comercial del propietario. #234 queda
fuera de esta ronda.

## Consolidación y siguientes gates

5 de diciembre de 2026 (Europe/Madrid). [Epic #173](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173).
Rama documental `docs/lss-consolidation-173`, worktree
`/tmp/mailerblend-lss-consolidation-173`, inicio
`7398db986d70b8d5f8750621afcdb02f1fa610c2`.

| PR | HEAD revisado | Merge verificado |
| --- | --- | --- |
| #287 | `13c94c970ebb445c58faa7f95cdf678992806a79` | `237692c4d885917816e44f703a5185128b3ab96d` |
| #303 | `189473433dbcea5494535470d315f15a9df49b84` | `43025a090f081e60f559eefdd8a8512988c62c6f` |
| #288 | `48ba882f9dbf7aed630d7820e4611034eb29a476` | `7398db986d70b8d5f8750621afcdb02f1fa610c2` |
| #289 | `4ccfe1d736070f55a11debaff58235be7d3bc380` | `293fc60eda39a4b62d70b9f87b7253da2b5e4dcb` |
| #307 | `72b8119989f3d6b4e88c91d99d8d30b36bde6f1b` | `80c2acad4a64b150464feb56a24cf644317a80df` |
| #294 | `fe52d7735bbee81b747a07ad1d77c373978d43ef` | `052a2b5fe3c3c7ffd47873f41d39cc059bc5d542` |
| #304 | `e2bb75cdcefe4964d85620b0827b413d5d2b0aa5` | `655733fe00c006bd075a649d6994fc3c09c89158` |

#294 integró ADR-002 con packs NEEDS_PO y sin activar parámetros. #304 integró
la configuración versionada VALIDATION_ONLY/PENDING_PO tras 48 pruebas combinadas;
no aprueba ofertas, precios, SLA, claims, scoring ni despliegue comercial.
#307 corrigió la identidad de restore y quedó verificada antes de migración 30.

Migración 30 aplicada en CT637 con backup/restauración y segunda pasada no-op.
El primer E2E real n8n→CRM terminó en execution 8 `success`, con Gemma real,
lead `b2413708-f13f-45d2-a4a8-65667971386c`, batch
`db005c44-c539-4796-8979-29c00f42bb64` y replay=true sin duplicar el lead.
El workflow permanece inactivo y la ventana CT630 se cerró tras drenar.
#308 prepara evidencia research y ya tiene 40 pruebas PostgreSQL reales,
backup/restauración/no-op en rehearsal; queda pendiente revisión independiente.
#306 conserva activación autónoma HOLD por exclusión de consumidores.

La [solicitud CT630](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173#issuecomment-7431715439)
describe el supervisor con una reserva de capacidad PVE por perfil fijo,
el alcance de las credenciales, límites, gestión de fallos y rollback.
La implementación de la carga automática queda propuesta. El piloto
requiere el SHA final revisado y la aceptación del alcance de ejecución.
