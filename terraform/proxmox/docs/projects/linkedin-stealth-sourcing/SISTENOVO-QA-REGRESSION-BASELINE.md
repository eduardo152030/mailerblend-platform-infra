# Sistenovo QA — contrato de regresión antes/después de LSS

Estado: baseline estático capturado; baseline funcional vivo **NO EJECUTADO** en esta tarea de solo lectura. Ejecutar en ventana autorizada con datos exclusivamente sintéticos.

## Referencia inmutable

Usar `CT637-PRESERVATION-MANIFEST.json`: 2 proyectos, 11 contenedores, 8 imágenes en ejecución, redes/volúmenes/mounts/puertos, revisiones, base/tablas/constraints, rutas `qa-web.mailerblend.com` y `qa-crm.mailerblend.com`, y targets CT610 UP. Las propiedades estáticas se comparan byte a byte; salud, latencia y recursos son funcionales/dinámicos. La expansión Profile B solo cambia recursos top-level tras Gate C y exige nuevo baseline posterior.

## Matriz funcional

| ID | Prueba | Evidencia sanitizada |
|---|---|---|
| SIS-01 | CRM login, logout, JWT issuer/audience y sesión | Resultado/status, sin tokens |
| SIS-02 | Permisos viewer/editor/admin y cross-project | Matriz allow/deny, sin usuarios reales |
| SIS-03 | API `/health`/`/ready`, UI y rutas privadas | Código/latencia, sin payload |
| SIS-04 | Web lead → gateway → contacto/formulario/oportunidad/outbox | UUID sintético y conteos del fixture |
| SIS-05 | Consent v2, atribución first/last/paid, expiración/revocation | IDs de caso y assertions |
| SIS-06 | Google/Microsoft offline conversion sintética | Elegibilidad/export/replay/importe; cero provider real |
| SIS-07 | Notificación a Mailpit, una entrega esperada y cero SMTP externo | Message-ID sintético y contador |
| SIS-08 | DNS/TLS de ambos dominios y CA privada | handshake/status, sin claves |
| SIS-09 | Node Exporter/cAdvisor y métricas CPU/RAM/disco | UP, query/rango y ausencia de PII |
| SIS-10 | Base `sistenovo_qa`, volumen e imágenes/containers | Identidad completa del manifiesto |

## Procedimiento

1. Revisar y autorizar la escritura sintética; capturar backup/restore Gate B y manifiesto previo. No usar cuentas/datos reales.
2. Ejecutar la suite CRM local completa sin skips y los tests específicos #246; la evidencia actual de integración temporal es 60 passed/0 skipped, pero no sustituye el QA vivo.
3. Usar los runners existentes `runtime/test-form.py` y `runtime/test-equivalence.py` con estado/secretos protegidos, orígenes `qa-*` y evidence privado. Sus escritas deben limitarse al endpoint del fixture y a Mailpit; revisar argumentos reales en la ventana.
4. Ejecutar la matriz y guardar resultado/duración por caso, disponibilidad, CPU/RAM/swap/disco y errores redacted. No exportar tokens, cookies, payloads o direcciones reales.
5. Repetir los mismos casos después de cada fase LSS: recursos, aislamiento, DB, aplicaciones, E2E, observabilidad y rollback. Comparar IDs de imágenes/containers/base/volumen y revisiones.
6. Clasificar `new failures`, `unexpected state`, `availability difference`, `resource difference` y cambios estáticos. Cualquier regresión = HALT y rollback LSS-only; no arreglar stable QA sin otra autorización.

## Aceptación

PASS exige todos los casos aplicables antes/después, cero regresiones y estabilidad de recursos acordada. Health/metadata solos no son PASS funcional. Si no se ejecuta un caso obligatorio, marcar BLOCKED y no avanzar Gate E.
