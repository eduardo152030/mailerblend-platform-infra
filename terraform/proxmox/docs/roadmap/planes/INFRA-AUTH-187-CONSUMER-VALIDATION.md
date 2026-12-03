# Fase 7 · Validación de consumidores de infra-auth (#187)

[Issue #187](https://github.com/eduardo152030/mailerblend-platform-infra/issues/187) ·
[Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183) ·
[Auditoría y matriz](INFRA-AUTH-EXTRACTION-AUDIT.md)

Estado IN PROGRESS. Worktree `/tmp/infra-auth-consumers-187`, rama
`test/infra-auth-consumers-187`, base `dad5a41aae87404c34d14560cf24fb2dc63d36b0`.
#185 y #186 cerrados. El límite de ejecución es CT639 y el laboratorio
sintético. Las comprobaciones externas de Dex y Outline son de lectura.

## Evidencia del 3 de diciembre de 2026, Europe/Madrid

| Criterio | Resultado observado |
|---|---|
| GoTrue en CT639 | Login correcto e incorrecto, registro cerrado, JWT con audiencia y rol `authenticated`, issuer interno, continuidad del UUID y claims, rotación, revocación y rechazo natural del token caducado PASS. |
| CRMAPI | El validador real aceptó los JWT firmados de CT639. Rechazó el token caducado y el issuer incorrecto (401) y la escritura de LinkedIn con rol viewer (403), conservando el permiso editor de formularios. Suite LinkedIn con PostgreSQL desechable local: 13 PASS, incluidos duplicados y concurrencia. |
| Recuperación | Mailpit recibió el mensaje sintético. Se verificaron `/auth/v1/verify`, `/restablecer`, cambio de contraseña, rechazo de la anterior y login con la nueva. Un redirect a un origen ajeno volvió al sitio aislado permitido. El relay externo sigue pendiente: la red Compose de CT639 es interna y el perfil activo solo usa Mailpit. |
| Superficie CRM | En el origen público existente, health, discovery y JWKS devolvieron 404 sobre TLS verificado. La prueba viva de las cinco rutas bajo el proxy candidato sigue pendiente. |
| Dex y Outline | Discovery y JWKS de Dex devolvieron 200 por TLS y conservaron el issuer. Outline inició authorization code con cliente `outline-knowledge` y callback documentado. Blackbox existente devolvió `probe_success=1` para discovery y JWKS. Falta completar el intercambio, logout y comprobar propiedad con un sujeto sintético autorizado. |
| Observabilidad | Fleet y Details reverificados con dos targets UP y cuatro contenedores. Se reutiliza evidencia #185 de entrega humana FIRING/RESOLVED. Simulación local de fallo de un target previo tras recarga: el activador estándar restauró los catálogos y retiró la regla del candidato. La prueba no cambia CT610. Falta observar una alerta ligada a una sonda del consumidor en el entorno de compatibilidad. |
| Ownership y rol SQL | El UUID se conserva en CT639. El ownership persistido de cuentas del CRM y los grants del rol SQL de negocio requieren una prueba de integración con un conjunto sintético representativo. |

## Reproducción

`consumer-compatibility.py` reutiliza los helpers de recuperación y smoke y
el módulo `api/app/core/crm_access.py` del mismo checkout. Ejecutar dentro
del invitado CT639 por SSH estricto, con las dependencias de CRMAPI
fijadas en `api/requirements.txt` y el directorio de `crm_access.py`
en `PYTHONPATH`. Ejecutar sin argumentos y leer la clave sintética
desde el fichero del invitado por stdin. El script comprueba el hostname,
resuelve el contenedor GoTrue en su red Docker y usa HTTP directo sin
proxies ni redirecciones. Elimina su cuenta temporal y publica solo resultados.

Para el rollback aislado, ejecutar
`python3 -m pytest -q tests/provisioning/test_consumer_monitoring_rollback.py`.

## Cierre

Siguen pendientes las pruebas de integración de la matriz y la aceptación
de los propietarios de consumidores. #188 requiere autorización explícita.
