# n8n → CRM authenticated service import contract

**Estado:** contrato implementado en PR #289, pendiente de revisión/integración y
despliegue OCI. La revisión QA anterior `9a803d57` no contiene este contrato. El
`deployed_source_revision` se actualizará en este documento después de la
aceptación runtime. No usar este documento como evidencia de despliegue actual.

## Endpoint y seguridad

- **URL interna n8n/Compose:** `http://crm-api:8080/v1/linkedin-sourcing/leads/import/service`
- **Método:** `POST`.
- **Autenticación:** token de servicio en `X-LinkedIn-Import-Token`.
- **Referencia de credencial:** `LSS_CRM_LINKEDIN_IMPORT_SECRET`, independiente del
  secreto genérico `LSS_CRM_INGEST_SECRET`. Compose la expone a CRMAPI como
  `CRM_LINKEDIN_IMPORT_TOKEN`.
- **Nunca** incluir el valor en workflows, logs, issues, PRs o ejemplos.
- **Actor persistido:** `service:linkedin-import`.
- **No es una ruta humana ni permite acciones externas en LinkedIn.**

## Headers obligatorios

```http
Content-Type: application/json
X-LinkedIn-Import-Token: <secret from LSS_CRM_LINKEDIN_IMPORT_SECRET>
Idempotency-Key: <unique execution key, 8–128 characters>
```

Una clave idempotente debe ser estable para una ejecución lógica. Una ejecución
nueva debe usar otra clave. La misma clave con payload diferente devuelve 409.

## Request schema

```json
{
  "auto_classify": false,
  "leads": [
    {
      "linkedin_url": "https://www.linkedin.com/in/synthetic-guardian",
      "full_name": "Synthetic Guardian QA",
      "title": "CTO",
      "company": "Sistenovo QA Synthetic",
      "location": "Madrid",
      "pack_candidate": "GUARDIAN",
      "segment": "synthetic-qa-v1"
    }
  ]
}
```

`leads` admite 1–100 objetos. `full_name` y `linkedin_url` son obligatorios.
La URL debe ser HTTP(S) LinkedIn con perfil `/in/<slug>`. Esquema, host, mayúsculas,
query/fragment y trailing slash se canonicalizan. No se aceptan hosts ajenos.

## Response 200

```json
{
  "batch_id": "<uuid>",
  "contract": "ALL_OR_NOTHING",
  "atomic": true,
  "total_imported": 1,
  "successful": 1,
  "failed": 0,
  "duplicates": 0,
  "errors": [],
  "imported_ids": ["<lead-uuid>"],
  "items": [
    {
      "index": 0,
      "outcome": "IMPORTED",
      "lead_id": "<lead-uuid>",
      "canonical_url": "https://www.linkedin.com/in/synthetic-guardian"
    }
  ],
  "replay": false
}
```

Una identidad existente devuelve `outcome: "DUPLICATE"` y el mismo `lead_id`, sin
duplicarla. `successful` cuenta solo nuevos leads. Cada batch/item conserva actor,
request/payload hashes, canonical identity y `created_import_batch_id` del lead.

## Idempotencia, concurrencia y errores

- Misma clave + mismo payload canónico: devuelve el **mismo `batch_id` y resultados**
  con `replay: true`; no duplica escrituras.
- Misma clave + payload distinto o batch incompleto: **409**.
- Misma identidad canónica + payload distinto: **409**, sin escrituras parciales.
- Requests concurrentes se serializan por clave y por identidad canónica.
- **400:** batch vacío, >100 items o item inválido; sin escrituras.
- **401:** token ausente/inválido/configuración ausente; antes de importar.
- **409:** idempotency key o contenido conflictivo.
- **422:** `Idempotency-Key` ausente o fuera de límites.
- **500:** fallo transaccional; rollback completo, sin leads/batches parciales.

Ningún camino crea `INVITE`, `COMPLETED`, conversaciones ni eventos de entrega.
La aprobación comercial posterior y la acción manual son contratos separados.

## Registro de despliegue

- `deployed_source_revision`: **PENDING — actualmente sin desplegar #289**.
- `migration_30`: pendiente de backup/apply/no-op verification en QA integrado.
- `acceptance`: pendiente de auth, replay, conflicto, atomicidad, concurrencia,
  provenance y browser. La evidencia desechable actual es 25/25 PostgreSQL tests.

## Descubrimiento híbrido QA (#433)

`POST /v1/linkedin-sourcing/service/hybrid-discover/{pack}` (mismo token `X-LinkedIn-Import-Token`) consume la caché validada por `hybrid_discovery.py --refresh` en el host de CT637 (systemd timer `lss-hybrid-discovery.timer` cada 6 h, tope 12 consultas Brave/día y 3 Places/día). El nodo `Hybrid Discovery` de `Lss3Packs416v1` se ejecuta tras `CRM pilot status` cuando el slot inicial del pack ya está ocupado, importa como máximo 3 profesionales nuevos/día y genera la plantilla A/B/C preaprobada sin enviar invitaciones. Detalles y costes en [LSS-HYBRID-DISCOVERY-PLAN.md](../../roadmap/planes/LSS-HYBRID-DISCOVERY-PLAN.md).

## Lead Enrichment & Conversation QA (#416 Fase 2)

Workflow independiente `LssLeadEnrich416v1` (`2. Lead Enrichment & Conversation (QA)`), recuperado del grafo histórico `2. Lead Enrichment` y `LSS — Commercial Discovery and Research`. Se ejecuta cada 15 minutos de 09:00 a 11:00 y de 15:00 a 18:00 (Europe/Madrid, lunes a viernes), sin esperas largas.

- `GET /v1/linkedin-sourcing/service/enrichment-queue`: solo devuelve leads con aceptación verificada (par `USER_REPORTED_SENT` → `ACCEPTED` sin correcciones), `accepted_at` no nulo y sin investigación previa, junto con las pautas `VALUE_PROPS` y `SERVICES` de Knowledge Base.
- Tras la aceptación ejecuta Places, PageSpeed y Gemma CT630, y guarda el primer mensaje comercial como borrador pendiente de revisión humana (`AWAITING_MANUAL_ACTION`).
- `POST /v1/linkedin-sourcing/service/conversation-check`: exige aceptación vigente, aplica detención por desinterés (`STOPPED`), espera mínima de 5 minutos usando `MAX(sent_at)` de `linkedin_conversations`, ventanas comerciales Madrid y detección de intención de compra/reunión (`notify_owner`) para avisar al propietario vía EVA.
