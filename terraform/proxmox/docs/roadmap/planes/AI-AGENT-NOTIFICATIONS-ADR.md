# ADR propuesta · Notificaciones centralizadas de agentes mediante EVA

- **Issue:** #314
- **Estado:** PROPUESTA, pendiente de revisión independiente
- **Fecha:** 2026-12-07

## Contexto

Los agentes necesitan una capacidad opt-in para avisar al propietario sin conocer Telegram. n8n ofrece la entrada de automatización, pero su historial se poda y no garantiza inventario de entrega. EVA ya posee el token, el destinatario registrado, PostgreSQL y conectividad Telegram.

## Decisión propuesta

n8n publica el workflow común y actúa como gateway. EVA valida cada solicitud, persiste un outbox durable en su PostgreSQL y un worker separado entrega mediante el cliente Telegram existente. El token y el destinatario nunca salen de CT622. Las claves de agente autentican la solicitud extremo a extremo; n8n añade una credencial de gateway distinta.

## Alternativas descartadas

1. **Todo en nodos n8n:** menor código inicial, pero concurrencia, leases, recuperación, documentos y consultas durables quedarían dispersos y difíciles de probar.
2. **Token Telegram en cada agente:** rechazado por exposición y selección arbitraria de destinatarios.
3. **Tablas/worker de CRM:** acoplaría correo comercial y Telegram y violaría aislamiento de dominio.
4. **Nuevo microservicio/puerto/TLS productivo:** innecesario; ampliar EVA y aislar el worker reutiliza la frontera existente.
5. **Reutilizar directamente `EVA - Telegram Human Reminders`:** workflow inactivo y de recordatorios humanos; salvo que la auditoría demuestre lo contrario, no ofrece contrato general ni outbox.

## Consecuencias

- Una migración aditiva y un worker nuevo en el proyecto EVA; sin servicio LXC ni DNS nuevos.
- Autenticación doble y configuración privada de claves; revocación individual por agente.
- Entrega asíncrona: aceptación de cola no equivale a entrega; CLI/runbook distinguen `QUEUED`, `DELIVERED`, `RETRYING`, `FAILED` y `DELIVERY_UNKNOWN`.
- Telegram no ofrece idempotencia de envío. Los duplicados de solicitud se impiden de forma transaccional; los resultados de red ambiguos no se reenvían ciegamente.
- QA exige proyecto aislado y proveedor Telegram simulado. Las pruebas reales son una fase separada, etiquetada `TEST`.

## Revisión independiente 01

La ronda `review-01` mantiene la arquitectura y añade controles exigidos por seguridad/fiabilidad:

- Leases UUID con fencing en todas las escrituras y recuperación periódica; heartbeat operativo.
- Rate limiting serializado por advisory lock transaccional por agente.
- Retry 5xx solo con sobre Telegram inequívoco; respuestas ambiguas quedan `DELIVERY_UNKNOWN` sin exactly-once prometido.
- Streaming limitado a 2,2 MB EVA y 3 MiB n8n; respuestas de parser/corte no se confunden con entregas.
- Redacción ampliada y verificación de no persistencia n8n en runtime, sin afirmar cobertura universal ni borrado de memoria transitoria.
- Readiness DB/esquema/heartbeat y métricas/alerts integradas en Prometheus existente.
- n8n `fullResponse`, `options.responseCode` y Retry-After; errores de transporte normalizados a 503.
- Intención opt-in persistida en planes mediante bloque JSON gestionado, con compactación/handoff/parada.
- UUID y conflictos PK controlados, fragmentación lossless y AUTO/TEXT/DOCUMENT para informes extensos.
- `PUT` + paginación + backup en despliegue n8n y pin obligatorio `eva-backend:sha-<40-SHA>` al activar.

Estas decisiones quedan **propuestas para re-revisión**, no aprobadas para merge ni producción. QA `review-01`: 16/16 casos herméticos y 503 PASS; no se repitieron mensajes reales. La recepción humana del informe y los cuatro fragmentos de la ronda anterior quedó confirmada por el Product Owner.


## Reversibilidad

Desactivar workflow y worker detiene nuevas entregas conservando el outbox. La reversión de API no elimina datos. La migración no se destruye en rollback ordinario.
