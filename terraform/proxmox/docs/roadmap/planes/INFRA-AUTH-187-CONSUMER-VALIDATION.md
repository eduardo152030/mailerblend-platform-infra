# Fase 7 · Validación de consumidores de infra-auth (#187)

[Issue #187](https://github.com/eduardo152030/mailerblend-platform-infra/issues/187) ·
[Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183) ·
[Auditoría y matriz](INFRA-AUTH-EXTRACTION-AUDIT.md)

Estado IN PROGRESS. Aceptación técnica y de propietarios registrada, pendiente de integrar el PR de evidencia. Worktree `/tmp/infra-auth-consumers-187`, rama
`test/infra-auth-consumers-187`, base `dad5a41aae87404c34d14560cf24fb2dc63d36b0`.
#185 y #186 cerrados. El límite de ejecución es CT639 y el laboratorio
sintético. Las comprobaciones externas de Dex y Outline son de lectura.

## Evidencia del 3 y 4 de diciembre de 2026, Europe/Madrid

| Criterio | Resultado observado |
|---|---|
| GoTrue en CT639 | Login correcto e incorrecto, registro cerrado, JWT con audiencia y rol `authenticated`, issuer interno, continuidad del UUID y claims, rotación, revocación y rechazo natural del token caducado PASS. El alta duplicada se rechazó y el login mantuvo el UUID original. |
| CRMAPI, ownership y grants | El validador real aceptó los JWT de CT639 y rechazó caducidad e issuer incorrecto (401) y escritura fuera del rol (403). Los dos ciclos del harness #186 reutilizaron una base de negocio sintética separada y el router real de gastos. Verificaron UUID/propiedad, 200/401/403, rol de solo lectura y denegación de escritura. Suite LinkedIn local: 13 PASS. En CT618, una transacción de solo lectura con el rol real observó cero tablas de auth con SELECT, sin USAGE en auth y dos vistas públicas seleccionables. |
| Proxy candidato | Nginx 1.22.1 temporal en loopback CT639, TLS verificado con CA efímera. Se probaron las cinco rutas y los métodos permitidos/rechazados, recuperación y regreso a `/restablecer`. Health, discovery y JWKS del origen CRM devolvieron 404. La configuración de CT109 quedó fuera del ensayo. |
| Recuperación y SMTP | Mailpit recibió el mensaje sintético por su API interna. Se verificaron enlace, cambio de contraseña, rechazo de la anterior, login con la nueva y denegación de redirect ajeno. Desde CT639, CT632 aceptó TCP 587, STARTTLS con CA y hostname existentes, autenticación y MAIL FROM. El mapa Postfix autorizó la identidad configurada; la sesión se canceló antes de RCPT. Entrega externa **NOT VERIFIED**. #69 confirma una entrega histórica a Hotmail pero el registro consultado no identifica un destinatario reutilizable aprobado. |
| Dex y Outline | Dex discovery y JWKS devolvieron 200 por TLS y conservaron el issuer; Blackbox 1 en ambos casos. El navegador completó OIDC como agente sintético no administrador, abrió el documento de prueba existente y su sesión conservó el mismo principal y acceso tras recargar. |
| Observabilidad | Dos targets UP y Grafana Fleet y Details. La sonda real de Nginx en CT639 observó 1 → 0 → 1, con el proceso temporal detenido en la ventana de fallo. Prometheus → Alertmanager → Telegram registró un envío FIRING y uno RESOLVED, cero fallos. Regla y métrica temporales retiradas, targets anteriores preservados. El propietario confirmó la recepción humana de ambos avisos. También pasó el rollback simulado de una activación de monitorización. |

[Dos ensayos aislados del harness #186](https://github.com/eduardo152030/mailerblend-platform-infra/actions/runs/47185340822) ·
[Aceptación histórica de relay #69](https://github.com/eduardo152030/mailerblend-platform-infra/issues/69)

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

El ensayo de proxy usa `consumer-proxy.py <nginx-extraído> <directorio-de-los-bloques-nginx>`
dentro de CT639. `--probe-window` activa una prueba temporal que requiere
coordinación con la regla acotada de CT610. Solo el proxy de ensayo se detiene.
El script bloquea ejecuciones concurrentes y limpia proceso, certificado,
cuenta y métrica al salir, también al recibir TERM o HUP. Tras un SIGKILL
o pérdida del invitado, comprobar ausencia de procesos de la prueba,
fichero `ct639-consumer-187.prom` y regla temporal CT610. Si queda una
cuenta, identificarla por su prefijo de ensayo y hora de alta antes de
retirar solo esa cuenta sintética.

## Cierre

El propietario aceptó los consumidores CRM y Outline y confirmó ambos
avisos de la sonda funcional de #187. La entrega SMTP externa queda
NOT VERIFIED por decisión de alcance del propietario. El cierre se prepara
con la integración del PR #258 tras revisar el SHA vigente.
[Solicitud de autorización de #188](INFRA-AUTH-188-AUTHORIZATION.md).
