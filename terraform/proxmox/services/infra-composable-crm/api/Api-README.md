# Composable CRM API (API-first)

## Overview
This service exposes the CRM as an API-first backend over Postgres (source of truth).  
UI clients (Budibase, custom UI) and automations (n8n) must consume this API rather than connecting directly to the DB.

- Front (Budibase): https://infra-svc01.mailerblend.com/
- API base: https://infra-svc01.mailerblend.com/api/
- Swagger: https://infra-svc01.mailerblend.com/api/docs
- OpenAPI JSON: https://infra-svc01.mailerblend.com/api/openapi.json

## Runtime Architecture
- Postgres in LAN (source of truth)
- CRM API (FastAPI) connects to Postgres using a dedicated user
- Edge-router (Nginx) terminates TLS and routes:
  - `/` -> Budibase
  - `/api/` -> CRM API

## Environment variables
Required:
- `CRM_DB_DSN` = Postgres DSN for application user
- `CRM_API_KEY` = shared secret API key (header-based)
- `CRM_BASE_PATH` = `/api` in production, empty in local dev

Example:
CRM_DB_DSN="postgresql://crm_api:***@192.168.1.118:5432/<db>?sslmode=disable"
CRM_API_KEY="change-me"
CRM_BASE_PATH="/api"

## Authentication
Header-based API key (v1 baseline):
- Header: `X-API-Key: <CRM_API_KEY>`

Later upgrade path:
- JWT for users + service accounts
- Keep `X-API-Key` for machine-to-machine (n8n, webhooks) if needed

## Health endpoints
- `GET /health` -> liveness
- `GET /ready` -> checks DB connectivity (SELECT 1)

## Core resources (v1)
- Contacts (lead/contact)
- Opportunities
- Timeline (activity log)
- Tasks
- Quotes/Invoices
- Offline conversions
- LinkedIn sourcing tables (optional)

## How to add a new table/resource
1) Add a DB migration (SQL) in `migrations/`:
   - `V2__add_<feature>.sql`
2) Run migrations via Flyway (in compose)
3) Create a router:
   - `app/routers/<resource>.py`
4) Create Pydantic schemas:
   - `app/schemas/<resource>.py`
5) Add queries in:
   - `app/db/<resource>.py`
6) Register router in `app/main.py`
7) Add endpoints to OpenAPI automatically (FastAPI)
8) Add at least:
   - list (GET)
   - create (POST)
   - get-by-id (GET)
   - patch (PATCH)

## How to expose Views / Materialized Views
Budibase can SELECT from views. The API can also read views:
- Prefer READ-only endpoints for views.
- Example: `GET /v1/analytics/<view_name>`
- Security: never allow arbitrary view names from user input (whitelist).

## n8n integration patterns
### Pattern A: n8n calls the API (recommended)
- n8n uses `HTTP Request` nodes against:
  - `POST /v1/contacts`
  - `POST /v1/contacts/{id}/timeline`
  - `POST /v1/opportunities`
- Authenticate with `X-API-Key`.

### Pattern B: Webhooks -> API -> DB (recommended for inbound)
- API provides inbound webhooks:
  - `POST /v1/webhooks/form`
  - `POST /v1/webhooks/linkedin`
- API validates signature/api-key and persists.

### Pattern C: Outbound events (for automations)
Option 1 (simple): n8n polls endpoints:
- `GET /v1/events?since=...`

Option 2 (robust): Outbox table (recommended)
- API writes business change + outbox record in same DB transaction.
- A worker delivers events to n8n webhook:
  - n8n endpoint: `POST https://<n8n-domain>/webhook/<id>`
- This avoids missed events.

## Local development
- Run compose with `CRM_BASE_PATH=""` so docs are at `/docs`
- In production behind Nginx use `CRM_BASE_PATH="/api"`

## Production deployment
- CRM API runs in the same docker network as Budibase (`nucleo_network`)
- Edge-router routes `/api/` to the CRM API service port.

## Conventions
- All endpoints are under `/v1`
- Cursor pagination: `limit` + `cursor`
- All timestamps are ISO-8601 in UTC

Documentación de Cambio de Infraestructura - 2026-02-08
Servicio: infra-svc01.mailerblend.com Acción: Migración de IP y reestructuración de rutas de API.

Cambios realizados:

• Migración de IP: El destino del Proxy Pass se cambió de la IP antigua a la nueva IP interna `192.168.1.118`.
• Nueva Ruta de API Segura: Se creó la ruta genérica `/_svc/` apuntando al puerto `18088`.
• Corrección de Conflicto: Se eliminó la ruta `/api/` del proxy original para evitar colisiones con la API interna de Budibase, que causaba errores 404 en el builder.

Justificación:

1. Seguridad por Oscuridad: El uso de `/_svc/` oculta la naturaleza del microservicio frente a escaneos comunes.
2. Estabilidad (High Availability): Se asegura que el Builder de Budibase funcione correctamente al no interceptar sus llamadas internas a `/api/`.
3. Escalabilidad: Esta estructura permite añadir más servicios bajo rutas seguras sin afectar la aplicación principal.
jainer@Jainer:~/work/mailerblend-platform-infra/terraform/proxmox$ curl -sS https://infra-svc01.mailerblend.com/_svc/health
{"status":"ok"}jainer@Jainer:~/work/mailerblend-platform-infra/terraform/proxmox$ curl -sS https://infra-svc01.mailerblend.com/_svc/ready
{"db":"ok"}jainer@Jainer:~/work/mailerblend-platform-infra/terraform/proxmox$ curl -I  https://infra-svc01.mailerblend.com/_svc/docs
HTTP/2 200 
server: nginx/1.18.0 (Ubuntu)
date: Sun, 08 Feb 2026 20:20:23 GMT
content-type: text/html; charset=utf-8
content-length: 950
jainer@Jainer:~/work/mailerblend-platform-infra/terraform/proxmox$
## Migraciones de idempotencia y contactos

1. Ejecutar `database-schemas/audit_contactos_email.sql` con acceso de solo
   lectura. El resultado contiene agregados. Si hay duplicados, dejar la
   migración 16 pendiente de revisión humana. No fusionar ni borrar contactos
   automáticamente.
2. Aplicar `15_webform_intake_receipts.sql`. Dar al rol efectivo de CRMAPI
   únicamente SELECT e INSERT sobre los recibos. Mantener el propietario de
   DDL y el futuro rol de purga separados. Validar los grants efectivos antes
   de desplegar CRMAPI.
3. Aplicar `16_contactos_email_canonico.sql` cuando el catálogo esté limpio,
   en una ventana compatible con el bloqueo de creación del índice. El
   índice protege también a los clientes SQL, importadores y versiones
   anteriores. Revisar los importadores antes de reactivarlos ante SQLSTATE
   23505. Se conservan las filas sin email y los valores históricos válidos.
4. Desplegar CRMAPI antes de Lambda y habilitar el formulario con clave
   solo después de comprobar el contrato y CORS. Revertir primero el
   formulario y Lambda. Conservar recibos y migraciones aditivas durante el
   rollback. Si el índice causa incompatibilidad, revisar la reversión del
   índice por separado y preservar los contactos.

Retención inicial aprobada de 30 días desde `created_at`. Cubre reintentos
inmediatos, incidentes operativos y reenvíos tardíos tras una interrupción.
Los recibos contienen huella y resultado con identificadores de CRM, sin
guardar el formulario original. Tras 30 días, una clave ya purgada podría
registrar otro envío, por lo que un cliente no debe reintentar fuera del
plazo. La purga aún no está habilitada. Programarla en lotes acotados solo con
la política aprobada y con un rol separado, sin DELETE para CRMAPI.

Los avisos comerciales deben salir de una outbox transaccional. Lambda omite
el SMTP directo en replays. Un fallo entre el commit y el envío directo todavía
puede perder ese correo. Resolver con R6 antes de considerar ese canal fiable.

### Auditoría del catálogo activo

La revisión de solo lectura del 01/12/2026 encontró 23 contactos, cero
duplicados canónicos, cero afectados y cero emails no canónicos. Existe
unicidad sobre el email literal. La migración 16 añade la garantía
canónica sin retirar el índice previo. Ejecutar nuevamente el preflight
de solo lectura al preparar la ventana, porque los contactos pueden
cambiar. La base admite emails ausentes, que quedan fuera del índice
canónico. La auditoría no requiere reconciliar contactos.

El catálogo activo acepta «Cloud y DevOps», plataformas GOOGLE, BING,
LINKEDIN, FACEBOOK y OTRO, y procedencia NULL. El SQL histórico base
tiene nomenclatura anterior. La corrección de etiquetas exclusiva de QA
no debe ejecutarse en producción. La tabla de recibos aún no existe y los
grants para CRMAPI dependen de aplicar la migración 15. El rol efectivo
ya puede seleccionar e insertar entregas del outbox de contactos.

### Corte de avisos con R6

La clave actual de entrega es contacto y destinatario. Al crear un
contacto, CRMAPI registra la entrega antes del commit aunque la respuesta
no llegue a Lambda. Una solicitud posterior de ese mismo contacto no
genera otra entrega. El correo comercial por formulario requiere una
entrega identificada por formulario y destinatario, creada en la misma
transacción que el recibo. Debe conservar el mensaje que requiere ventas
y mantener compatibilidad con los avisos independientes de alta manual.

La prueba de respuesta perdida confirma el recibo y la entrega del primer
contacto. No acredita un aviso comercial recuperable por cada solicitud.
El corte de SMTP directo debe seguir a una aceptación de R6 con primer
envío, segundo formulario legítimo, replay y fallo tras el commit. El
outbox garantiza un evento lógico por clave. Un fallo ambiguo después de
aceptar SMTP y antes de marcar enviado todavía puede duplicar la entrega
física. Para garantizar ese último tramo se requiere un proveedor que
deduplique de forma durable por clave o una conciliación explícita de
entregas ambiguas. Mantener el aviso directo actual hasta aprobar el
corte coordinado.

## Avisos de formulario con outbox transaccional

La migración 17 añade `crm_notifications.form_delivery`. La clave
`(formulario_id, event_type, recipient)` separa los avisos comerciales
por formulario de los avisos de alta de contacto. CRMAPI inserta el evento
dentro de la transacción que guarda formulario, historial y recibo. El
recibo conserva la confirmación de encolado. Un replay no vuelve a encolar.

El worker existente reclama eventos con `SKIP LOCKED`, conserva hasta seis
intentos y recupera un trabajo abandonado tras dos minutos. Los estados
son `pending`, `processing`, `sent` y `failed`. El número de intento
impide que una finalización antigua sobrescriba el estado de un nuevo
reclamo. Los errores se registran por clase, sin volcar datos del lead.
Para observar la cola, agrupar por estado y consultar la edad del más
antiguo pendiente o reclamado. Cada mensaje tiene un Message-ID estable.
SMTP puede aceptar un correo sin que el worker reciba la confirmación.
En ese caso, un reintento conserva el Message-ID y puede generar otra
entrega física. La unicidad lógica del evento no garantiza entrega
exactamente una vez en SMTP.

### Transición coordinada

1. Aplicar 17 con el propietario de DDL. Dar a CRMAPI SELECT e INSERT
   sobre la nueva tabla y al worker SELECT y UPDATE. Revisar los grants
   efectivos si ambos procesos usan el mismo rol. Mantener el acceso a
   formularios y contactos requerido para componer el correo.
2. Desplegar CRMAPI y Lambda compatibles con la confirmación
   `form_notification_queued`, con los flags desactivados. Verificar que
   el SMTP directo sigue operando para solicitudes nuevas sin confirmación.
3. Activar primero `CRM_FORM_NOTIFICATIONS_WORKER_ENABLED=1` en el worker.
   Habilitar `CRM_FORM_NOTIFICATIONS_ENABLED=1` en CRMAPI solo después de
   confirmar que Lambda omite su SMTP para el envío ya encolado. Conservar
   los destinatarios SMTP comerciales previos en la variable privada
   `CRM_FORM_NOTIFICATION_RECIPIENTS`, sin editar las preferencias del CRM.
4. Si hay rollback, desactivar primero el encolado en CRMAPI y mantener
   el worker activo hasta vaciar trabajos pendientes. Conservar recibos y
   filas de outbox. Mantener el código Lambda compatible mientras se
   recuperan los recibos que ya confirmaron cola.

La lista comercial se indica en `CRM_FORM_NOTIFICATION_RECIPIENTS` como
direcciones separadas por comas. Las preferencias de Configuración de
notificaciones siguen gobernando únicamente el aviso de alta de contacto.
Una lista comercial vacía o inválida deja la confirmación en falso para
conservar el SMTP directo. Antes del corte, cotejar la lista comercial
privada con `ALERT_TO` de Lambda. Los destinatarios no se escriben en Git
ni en los logs.

## Autoridad de la cualificación

La migración 18 guarda una evaluación por formulario en la misma transacción
que el resto del intake. El recibo conserva la respuesta original al repetir
un envío. Los pesos y umbrales de `commercial-v1` permanecen en
`compute_triage`.

Aplicar la migración antes de promover CRMAPI. El rol de CRMAPI requiere
SELECT e INSERT en `public.webform_qualification`. La vista
`public.latest_contact_qualification` requiere SELECT solo para consumidores
autorizados que la consulten. Revisar ACL heredadas y evitar UPDATE o DELETE
en el rol de ejecución.

El detalle `GET /v1/formulario-web/{id}` está sujeto al permiso de Formularios.
Devuelve las respuestas conservadas de esa solicitud, su evaluación y el
historial del contacto. La última evaluación usa el mismo orden por fecha e
ID que la vista. Los formularios previos a la migración se muestran sin
evaluación registrada. Un formulario nuevo no cambia la puntuación histórica
de otro formulario ni sobrescribe `contactos.lead_score`.

## Recordatorios de tareas

La migración 20 agrega el registro de entregas. El worker permanece inactivo
para recordatorios mientras `CRM_TASK_REMINDER_RECIPIENT` esté vacío. Define
un único buzón compartido del equipo para habilitarlos. El campo «Asignado a»
sigue siendo una referencia operativa. El rol del worker requiere SELECT de
Pendientes y SELECT, INSERT y UPDATE de task_reminder_delivery. Revisar
las tareas vencidas antes de activar el buzón.

Cada tarea activa y vencimiento tiene un registro de entrega. Una tarea
completada, cancelada o reprogramada sale del conjunto elegible. El worker
registra hasta seis intentos con espera creciente. El identificador de mensaje
es estable por tarea y vencimiento. Si SMTP aceptó el mensaje y se pierde la
confirmación local, una repetición de correo sigue siendo posible.
