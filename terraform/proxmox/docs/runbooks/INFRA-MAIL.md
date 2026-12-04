# INFRA-MAIL · integración oficial con CT632

Estado: runbook oficial derivado de la decisión arquitectónica del propietario y
de la [regla 15](../../.clinerules/15-centralized-email.md). Seguimiento:
[#276](https://github.com/eduardo152030/mailerblend-platform-infra/issues/276).
Este documento no autoriza cambios productivos, altas, envíos ni despliegues.

## 1. Propósito y arquitectura

CT632 `infra-mail` centraliza la entrega SMTP saliente de aplicaciones compatibles.
Las aplicaciones generan sus plantillas y contenido; el relay aplica autenticación,
remitentes permitidos, cuotas y entrega al proveedor upstream existente.

```text
Aplicación / infra-auth
      │ TCP 587 · STARTTLS · SASL · remitente autorizado
      ▼
CT632 · Postfix submission ── Dovecot SASL
      │                    └── Política local de cuota por identidad
      ▼
Proveedor SMTP upstream existente ── destinatarios

CT632 · Node Exporter / métricas de cola ── CT610 Prometheus
                                              └── Alertmanager → Telegram
```

Mailpit permanece aislado en loopback para el ensayo del relay. CT637 utiliza sus
propios Mailpit y credenciales sintéticas conforme a la
[regla 13](../../.clinerules/13-ct637-qa-acceptance.md). Ninguno es una ruta de
entrega productiva.

## 2. Descubrimiento y contrato oficial

Contrato contrastado con el inventario, la configuración versionada y diagnóstico
de solo lectura del runtime el 04/12/2026 (Europe/Madrid):

| Propiedad | Contrato vigente |
|---|---|
| CT / hostname | 632 / `infra-mail` |
| IPv4 | `192.168.1.65`; concesión DHCP observada, no dirección estática garantizada |
| Endpoint de consumidores | `192.168.1.65:587` cuando se usa la IPv4 cubierta por el certificado |
| Redes de submission | `127.0.0.1/32` y `192.168.1.0/24`; el resto se rechaza |
| Transporte | SMTP submission; STARTTLS obligatorio, no SMTP implícito para consumidores |
| SASL | Dovecot; `PLAIN` y `LOGIN`, con autenticación en claro deshabilitada antes de TLS |
| Certificado | CN `infra-mail`; SAN DNS `infra-mail`, `infra-mail.lan`, IP `192.168.1.65` |
| Emisor de CA | `Homelab infra-mail CA`; distribuir solo la CA pública a consumidores |
| Remitente | Debe estar asociado a la identidad autenticada en `sender-login` |
| Cuota actual | 30 destinatarios por identidad y minuto; exceso rechazado con respuesta temporal 451 |
| Mailpit | `127.0.0.1:1025` y `127.0.0.1:8025`; no accesible como servicio LAN |
| Monitorización | Node Exporter, métricas de cola, cuatro reglas Prometheus y Telegram existente |

Fuentes: [inventario](../../inventory/services/infra-mail.yml),
[submission.cf](../../services/infra-mail/submission.cf),
[submission-clients](../../services/infra-mail/submission-clients),
[Dovecot](../../services/infra-mail/dovecot-auth.conf) y
[política](../../services/infra-mail/submission-policy.py).

Los nombres `infra-mail` e `infra-mail.lan` están cubiertos por el certificado,
pero el nombre corto no resolvió desde el operador durante esta revisión. Usa
solo un nombre que resuelva en la red autorizada y pase la verificación. Si cambia
la concesión DHCP, revalida endpoint, SAN y consumidores antes de modificarlos.

Postfix y Dovecot, la política y el timer de métricas estaban activos; la cola y
`deferred` eran 0 en esa lectura puntual. No es un SLO ni acredita entrega futura.
El upstream y su secreto permanecen en la configuración privada del relay; #69
identifica históricamente `authsmtp.securemail.pro`, sin convertirlo en contrato
para conexiones directas de aplicaciones.

## 3. Responsabilidades y consumidores existentes

| Consumidor | Identidad | Uso y estado |
|---|---|---|
| CRMAPI / worker de notificaciones | `crm` | Correo de negocio inicial aceptado en #69 |
| GoTrue en CT639 `infra-auth` | `gotrue` | Recuperación y ciclo de vida de identidad; integración STARTTLS/CA/remitente validada en #187/#188 |

En el corte de CT639 no se envió correo externo: su entrega externa quedó
**NOT VERIFIED** y el riesgo fue aceptado por el propietario. Outline conserva
el alta pendiente en #97. La presencia de variables SMTP en otra aplicación no
prueba una identidad aprobada ni la registra como consumidora.

## 4. Abstracción del proveedor y sustitución sin impacto en consumidores

El proveedor upstream es un detalle privado de CT632. Las aplicaciones no deben
recibir ni persistir su hostname, puerto, credenciales, opciones TLS o lógica de
reintentos. Su única dependencia es el contrato SMTP interno, su identidad y sus
remitentes autorizados.

Una sustitución upstream correctamente diseñada se limita a la configuración
privada de CT632 mediante IaC/scripts versionados y no exige modificar, reiniciar
ni redesplegar consumidores mientras se conserven:

- La IPv4 o nombre interno verificado, TCP 587 y STARTTLS obligatorio.
- La identidad del certificado y la CA de confianza del consumidor.
- Sus identidades SASL, secretos vigentes y remitentes autorizados.
- Las cuotas y la semántica de aceptación, rechazo temporal y fallo.

Antes de una sustitución autorizada, registra compatibilidad de autenticación y
TLS upstream, límites/capacidad, políticas del proveedor, remitentes permitidos,
reversión y pruebas. El ensayo aislado debe demostrar que el contrato interno no
cambia; la entrega externa requiere destinatario controlado y permiso expreso.
Después, verifica métricas/cola y que ninguna configuración de consumidor cambió.
`relay-host` y `relay-password` se gestionan solo en el relay; no copies sus
valores a manifiestos de aplicaciones ni a este runbook.

## 5. Onboarding obligatorio de un consumidor

1. Identifica aplicación, responsable y casos legítimos de correo.
2. Consulta este runbook y las reglas 13/14/15 aplicables.
3. Identifica remitente y dominio aprobados; no presumas que un dominio DNS está autorizado.
4. Obtiene autorización expresa del propietario para registrar el consumidor.
5. Asigna una identidad SMTP exclusiva, no compartida con otra aplicación.
6. Genera y almacena su contraseña mediante el mecanismo privado existente.
7. Registra el hash de la identidad en la configuración Dovecot `service-users`.
8. Registra el remitente y la identidad en el mapa Postfix `sender-login`.
9. Aplica la política vigente de cuota y entrega mediante un cambio revisado y autorizado.
10. Configura TCP 587, STARTTLS, validación de CA y hostname/IP en la aplicación.
11. Prueba con datos sintéticos y Mailpit antes de producción.
12. Verifica rechazo de remitente no autorizado, credenciales inválidas y acceso anónimo.
13. Obtiene la autorización necesaria para activación y cualquier envío externo controlado.
14. Registra consumidor, responsable, identidad, remitente y evidencia en documentación/inventario.

`prepare-private.py` genera el material inicial sin imprimir contraseñas y conserva
secretos/CA entre ejecuciones, pero actualmente declara las identidades iniciales
`crm` y `gotrue`. Un consumidor nuevo exige extender ese mecanismo de forma
versionada y revisada; no edites archivos privados directamente en producción.
`install-relay.sh` instala y aplica el stack completo, por lo que no es un comando
rutinario de alta ni está autorizado por este runbook.

## 6. Identidades, remitentes, secretos y cuotas

### Registro y almacenamiento

- `service-users` contiene hashes de contraseñas para Dovecot; la contraseña en
  claro se entrega solo al consumidor por el canal privado aprobado.
- `sender-login` relaciona cada remitente con las identidades autorizadas. Postfix
  rechaza una discrepancia entre SASL y `MAIL FROM`; el instalador genera el mapa
  con `postmap` como parte de una aplicación autorizada.
- La cuota registra destinatarios por identidad y minuto. El valor actual es 30
  para cada identidad y la unidad productiva no tiene un override. Un límite
  diferente requiere modificar y revisar la política versionada; no se improvisa
  por consumidor en producción.

Referencias privadas, sin reproducir su contenido:

| Ruta en CT632 | Finalidad |
|---|---|
| `/etc/infra-mail/private/service-users` | Fuente privada de identidades y hashes Dovecot |
| `/etc/infra-mail/private/sender-login` | Fuente privada del mapa remitente-identidades |
| `/etc/infra-mail/private/relay-host` | Endpoint upstream, oculto a consumidores |
| `/etc/infra-mail/private/relay-password` | Autenticación upstream, exclusiva del relay |
| `/etc/infra-mail/private/tls.crt` y `tls.key` | Certificado y clave del endpoint interno |

La CA pública se distribuye para confianza; `ca.key` permanece fuera del CT y de
los consumidores. No copies secretos a Compose, `.env` versionados, logs, issues,
PR o evidencias. No expongas las credenciales upstream ni las reutilices como
credenciales de consumidor.

### Rotación y revocación

Para rotar, prepara el nuevo secreto y hash mediante el mecanismo privado, conserva
el remitente, aplica el cambio versionado en una ventana autorizada, valida el
consumidor con datos sintéticos y retira el secreto anterior según el procedimiento
aprobado. Preserva las demás identidades y registra la evidencia sin valores.

Para revocar, retira la identidad de `service-users` y sus asociaciones en
`sender-login`, regenera el mapa mediante el proceso autorizado y comprueba que
esa identidad deja de autenticar mientras los demás consumidores permanecen
inalterados. No reutilices su nombre para otra aplicación sin revisión.

## 7. Configuración de aplicaciones

Patrón ilustrativo; los nombres reales del contrato de cada aplicación prevalecen:

```dotenv
SMTP_HOST=192.168.1.65
SMTP_PORT=587
SMTP_STARTTLS=true
SMTP_CA_FILE=/etc/ssl/certs/infra-mail-ca-bundle.pem
# SMTP_USERNAME, SMTP_PASSWORD y SMTP_FROM se resuelven desde referencias privadas.
```

El host puede ser un nombre SAN autorizado si resuelve; la CA y el hostname/IP se
verifican siempre. No uses `verify=false`, contextos TLS inseguros, autenticación
antes de STARTTLS ni el puerto upstream como sustituto del relay.

### CRMAPI

El [Compose del worker](../../services/infra-composable-crm/compose/crm-notifications/docker-compose.yml)
usa `CRM_SMTP_HOST`, `CRM_SMTP_PORT=587`, `CRM_SMTP_TLS=starttls`,
`CRM_SMTP_USER`, `CRM_SMTP_PASSWORD` y `CRM_SMTP_FROM`. Monta la CA mediante
`CRM_SMTP_CA_BUNDLE` y fija:

```yaml
SSL_CERT_FILE: /etc/ssl/certs/infra-mail-ca-bundle.pem
```

El [transporte existente](../../services/infra-composable-crm/api/app/notifications/worker.py)
crea el contexto TLS predeterminado, negocia STARTTLS, autentica y envía:

```python
context = ssl.create_default_context()
with smtplib.SMTP(config.host, config.port, timeout=10) as mail:
    mail.starttls(context=context)
    mail.login(config.user, config.password)
    mail.send_message(message)
```

Conserva sus estados de outbox y reintentos acotados; no añadas otro cliente SMTP.

### GoTrue en CT639

El [overlay de corte](../../services/infra-auth/compose.cutover.yml) adapta el
contrato común sin exponer la contraseña:

```yaml
GOTRUE_SMTP_HOST: ${CRM_SMTP_HOST:?Supply the approved CT632 hostname}
GOTRUE_SMTP_PORT: "587"
GOTRUE_SMTP_USER: ${CRM_SMTP_USER:?Supply the approved relay identity}
GOTRUE_SMTP_ADMIN_EMAIL: ${CRM_SMTP_FROM:?Supply the approved relay sender}
SSL_CERT_FILE: /etc/ssl/certs/infra-mail-ca-bundle.pem
```

El [entrypoint](../../services/infra-auth/start-auth-cutover.sh) lee
`/run/secrets/smtp_password` y exporta `GOTRUE_SMTP_PASS`. La CA se monta como
solo lectura. El [Compose base](../../services/infra-auth/compose.yml) usa
`mailpit:1025` exclusivamente en el perfil sintético; no es una configuración
productiva ni justifica desactivar TLS en CT632.

## 8. Pruebas con CT637 y Mailpit

Aplica la [regla 13](../../.clinerules/13-ct637-qa-acceptance.md) y el
[runbook compartido](CT637-SHARED-QA.md). Usa el proyecto QA asignado, redes y
credenciales propias, destinatarios sintéticos identificables y Mailpit como
único destino ordinario. Los perfiles QA de CRMAPI/GoTrue usan `mailpit:1025`
sin autenticación productiva porque esa instancia es un componente aislado de
prueba, no una excepción al contrato de CT632.

Nunca:

- Uses credenciales de CT632 o del upstream en QA aislada.
- Envíes recuperación productiva, correos a clientes o comunicaciones externas.
- Redirijas CT632 a Mailpit ni cambies rutas, DNS o firewall productivos para probar.
- Declares entrega productiva a partir de una captura en Mailpit.

Para validar el propio relay, reutiliza
[`rehearsal/check.sh`](../../services/infra-mail/rehearsal/check.sh) y
[`check.py`](../../services/infra-mail/rehearsal/check.py). El guard exige root
en una VM desechable de GitHub Actions; no es un procedimiento para CT637 ni para
producción. El ensayo instala un stack sintético, fija upstream a Mailpit en
loopback y comprueba STARTTLS, rechazo anónimo, propiedad del remitente, cuota
por identidad, captura de dos mensajes y filtrado de trazas internas.

Una prueba de entrega externa requiere aprobación explícita, remitente aprobado,
destinatario controlado, volumen mínimo y evidencia sanitizada. Registra por
separado la aceptación del relay, el upstream y la recepción; no repitas envíos
automáticamente para obtener una evidencia.

## 9. Verificación de entrega y reintentos

| Estado | Evidencia válida | Lo que no demuestra |
|---|---|---|
| Mensaje generado | Registro/outbox de aplicación con identificador | Que exista una submission SMTP |
| Submission aceptada | Respuesta 250 de CT632 y queue ID correlacionable | Aceptación upstream o entrega al destinatario |
| Mensaje encolado | Cola/métricas Postfix y estado de la aplicación | Que el upstream lo haya aceptado |
| Upstream aceptó | Respuesta/DSN 2.0.0 del proveedor en el salto upstream | Recepción final o bandeja de entrada |
| Entrega confirmada | Evidencia específica del destinatario controlado y sus encabezados | Entrega futura a otros destinatarios |
| Fallo | 4xx/5xx, deferred, bounce o error de aplicación correlacionado | La causa definitiva sin más evidencia |

Usa la cola y los reintentos del relay. Los reintentos de aplicación deben tener
un máximo, backoff y registro de intentos. Conserva identificadores de outbox y
`Message-ID` estables cuando el contrato lo permita, pero no asumas que evitan
todos los duplicados. Tras timeout ambiguo, concilia el estado antes de reenviar.

La evidencia histórica de #69 corresponde a un único mensaje: DSN 2.0.0 del
upstream, recepción en Hotmail confirmada por el propietario, SPF `pass`, DMARC
`pass` (`action=none`) y DKIM `none`, sin firma ni selector. Hotmail lo entregó
en bandeja con `TrustedSenderList`. No afirmes DKIM, SPF/DMARC universales,
inbox placement ni entrega actual a partir de ese registro. En #187/#188 se
validó la integración de CT639 hasta `MAIL FROM`, con RSET antes de destinatario;
no se envió correo externo y esa entrega quedó **NOT VERIFIED**.

## 10. Cola, monitorización y troubleshooting

El [conjunto de reglas](../../services/infra-prom/config/rules/infra-mail.yml)
mantiene cuatro alertas: `InfraMailUnavailable`, `InfraMailQueueGrowing`,
`InfraMailDeliveryDeferred` e `InfraMailQueueMetricsStale`. El timer recoge las
métricas de cola cada 30 segundos. La cadena existente es Prometheus →
Alertmanager → Telegram; este runbook no la migra a correo ni modifica Grafana.

| Síntoma | Comprobaciones de solo lectura | Actuación permitida |
|---|---|---|
| No abre TCP 587 | IPv4/concesión, red autorizada, listener y estado Postfix | Corregir red o IaC en tarea autorizada; no abrir a Internet |
| Falla STARTTLS/CA | SAN del endpoint, hostname/IP usado, CA pública y fecha del certificado | Distribuir CA pública o renovar por proceso aprobado; nunca omitir verificación |
| Autenticación rechazada | Identidad exclusiva, secreto vigente, TLS previo y mecanismo SASL | Rotar/revocar por mecanismo privado; no probar secretos en logs |
| Remitente 553/mismatch | Asociación `sender-login` y `MAIL FROM` exacto | Registrar remitente mediante cambio autorizado |
| Cuota 451 | Identidad, destinatarios en el minuto y reintentos de aplicación | Backoff acotado; no eludir ni aumentar cuota sin aprobación |
| Cola/deferred crece | Métricas, frescura, conectividad/TLS upstream y evidencia sanitizada | Escalar diagnóstico; no vaciar cola ni reiniciar manualmente |
| Upstream acepta pero no hay entrega | DSN/queue ID y evidencia del destinatario controlado | No afirmar inbox; investigar proveedor con tarea autorizada |

Usa accesos estrictos y diagnóstico no destructivo. No publiques destinatarios,
contenido, contraseñas, mapas privados ni logs íntegros. `queue-metrics.py`,
`infra-mail-queue.service` y su timer son los mecanismos existentes de métricas;
`activate-prometheus.py` es la referencia histórica de activación, no una orden
para recargar Prometheus. Las correcciones persistentes requieren IaC/scripts
versionados, backup/reversión cuando aplique y autorización. Una segunda
aplicación no debe recargar ni recrear servicios sin cambios.

## 11. Checklist de alta de una aplicación

### Diseño y aprobación

- [ ] Leídas las reglas 13/14/15 y este runbook; necesidad de correo justificada.
- [ ] CT632 reutilizado; no hay relay, proveedor externo o credencial upstream paralela.
- [ ] Responsable, casos de uso, volumen, plantillas y workflow de negocio registrados.
- [ ] Remitente/dominio e identidad exclusiva aprobados por el propietario.
- [ ] El upstream permanece abstraído y el contrato interno no depende de sus particularidades.

### Identidad y seguridad

- [ ] Contraseña generada/custodiada por referencia privada; cero secretos en Git o logs.
- [ ] Hash Dovecot y mapa remitente-login preparados por el mecanismo versionado.
- [ ] Cuota por identidad preservada; no hay bypass ni relay anónimo.
- [ ] TCP 587, STARTTLS, CA pública y verificación de hostname/IP configurados.
- [ ] Rotación y revocación independientes documentadas; `ca.key` no distribuida.

### Pruebas y activación

- [ ] CT637/Mailpit y datos sintéticos usados; cero correo real ordinario.
- [ ] STARTTLS y CA válidos; certificado incorrecto y credenciales inválidas rechazados.
- [ ] Remitente autorizado aceptado y remitente ajeno/anónimo rechazado.
- [ ] Cuota y reintentos acotados probados sin duplicados descontrolados.
- [ ] Generado, 250/encolado, upstream, entrega y fallo se reportan por separado.
- [ ] Activación productiva y envío externo controlado autorizados expresamente.
- [ ] Consumidor, remitente, identidad, responsable y evidencia añadidos al inventario/documentación.
- [ ] Métricas y alertas Telegram existentes preservadas; reversión documentada.

## 12. Referencias y límites históricos

- #69 aceptó el relay; PR #73 aportó ensayo integral y PR #74 monitorización.
- #77/PR #78 añadieron el filtro de trazas internas de salida sin cambiar Telegram.
- #187/#188 validaron el consumidor GoTrue en CT639 sin entrega externa.
- #97 mantiene pendiente Outline; no se da de alta por esta documentación.
- `services/infra-mail/README.md` conserva los mecanismos de provisión y ensayo.

Esta entrega es exclusivamente documental. No modifica runtime, Terraform,
proveedores, credenciales, remitentes, cuotas, DNS, aplicaciones, alertas,
backups/DR ni enrutamiento. Tampoco reabre #69 ni implementa una sustitución
upstream.
