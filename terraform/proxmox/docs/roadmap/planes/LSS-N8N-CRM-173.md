# Fase 7 · Persistencia LSS desde n8n

5 de diciembre de 2026 (Europe/Madrid). [Epic #173](https://github.com/eduardo152030/mailerblend-platform-infra/issues/173).
Rama `feat/lss-n8n-crm-173`, worktree `/tmp/mailerblend-lss-n8n-crm-173`,
inicio `cb89b6f3bfb91aacfef1389802dce4dc7a73cab7`.

La ronda prepara el grafo contra un mock desechable y verifica el contrato
de [#289](https://github.com/eduardo152030/mailerblend-platform-infra/pull/289).
El siguiente paso tras READY_FOR_E2E es vincular el secreto dedicado en
n8n, validar el candidato desplegado y ejecutar bajo el lock de CT637.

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

Para READY_FOR_E2E, revisar la definición contra el contrato desplegado
y cambiar el destino a `http://crm-api:8080/v1/linkedin-sourcing/leads/import/service`.
Vincular una credencial n8n **HTTP Header Auth** con cabecera
`X-LinkedIn-Import-Token` y valor provisionado desde
`LSS_CRM_LINKEDIN_IMPORT_SECRET`. Conservar la clave lógica, retirar la
marca `MOCK` del recibo y verificar IDs en el navegador. La prueba
desechable usa un token generado para esa ejecución.

## Paridad funcional

Base histórica de solo lectura en el [inventario de grafos CT619](../../../services/infra-sistenovo-qa/lss/workflows/ct619-historical-graphs.json).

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
La ronda conserva el transporte cifrado vigente.

El PR #289 queda pendiente de corrección y revisión del primer apply
pre-30. La aceptación E2E requiere READY_FOR_E2E, lock exclusivo de
CT637, capacidad reservada para CT630 y verificación Chromium. #294
depende de #288 y de la decisión comercial del propietario. #234 queda
fuera de esta ronda.
