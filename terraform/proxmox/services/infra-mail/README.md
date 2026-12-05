# Relay SMTP compartido · servicio oficial CT632

Fase 7 — [#69](https://github.com/eduardo152030/mailerblend-platform-infra/issues/69).
CT632 `infra-mail` es el **Official Centralized Email and SMTP Relay Service**
conforme a la [regla 15](../../.clinerules/15-centralized-email.md). El estado
operativo fue aceptado en #69; el ensayo aislado y la monitorización constan en
los PR #73 y #74. La integración posterior de GoTrue en CT639 validó STARTTLS,
CA, autenticación y remitente en #187/#188, sin enviar correo externo en ese corte.

La [guía oficial de integración y onboarding](../../docs/runbooks/INFRA-MAIL.md)
es la entrada obligatoria para consumidores. La rama `ops/infra-mail` y la base
`d99463b6` son referencias históricas de implementación, no instrucciones de
despliegue actuales. Ningún documento autoriza por sí solo cambios productivos.

## Contrato y evidencia vigentes

El relay usa Postfix y Dovecot SASL en TCP 587 con STARTTLS obligatorio, CA
interna, identidades y remitentes por consumidor y cuota de destinatarios por
identidad. La IPv4 `192.168.1.65` y la identidad del certificado fueron
revalidadas en solo lectura el 04/12/2026; al ser DHCP, deben comprobarse antes
de cada integración. Node Exporter y Prometheus monitorizan disponibilidad y
cola; Alertmanager conserva su canal Telegram.

El proveedor upstream queda completamente abstraído de los consumidores. Su
sustitución debe poder hacerse exclusivamente en CT632 mediante IaC, sin cambios
ni redespliegues de aplicaciones mientras se conserven el contrato SMTP interno
y los remitentes autorizados. Este principio no autoriza una sustitución.

En la prueba histórica #69, el upstream aceptó el mensaje con DSN 2.0.0 y el
propietario confirmó recepción en la bandeja de entrada de Hotmail. Los
encabezados aportados mostraron SPF `pass`, DMARC `pass` y DKIM `none`, sin
firma ni selector. Esta evidencia pertenece a aquel mensaje y remitente: no
garantiza SPF, DKIM, DMARC, bandeja de entrada o entrega para otros mensajes.
La aceptación SMTP nunca equivale por sí sola a entrega en el buzón.

## Alta de un consumidor

1. Asigna una identidad exclusiva y guarda su contraseña en el almacén privado.
   Añade el hash de la contraseña al fichero Dovecot `service-users`.
2. Añade esa identidad a la entrada del remitente autorizado de `sender-login`.
   Aplica la configuración y regenera el mapa con `postmap`.
3. Configura el consumidor con el nombre interno cubierto por el certificado,
   puerto 587, STARTTLS obligatorio, CA de confianza y sus credenciales.
4. Comprueba en el ensayo que su remitente funciona, que se rechaza otro
   remitente y que las credenciales de otro servicio conservan su cuota.
5. Para revocar el acceso, retira la identidad del fichero privado y del mapa y
   vuelve a aplicar la configuración.

La cuenta del proveedor se instala solo en el relay mediante ficheros privados.
La cuota cuenta destinatarios autenticados por minuto. El mapa admite varias
identidades para el mismo remitente. La prueba real requiere verificar recepción
y autenticación del mensaje en el buzón destino después del ensayo Mailpit.

## Provisión histórica y mecanismos privados

El alta de CT632 con DHCP se completó y aceptó en #69. El antiguo plan dirigido a
`proxmox_virtual_environment_container.svc["infra-mail"]` y la rama histórica no
deben reutilizarse como instrucciones para crear otro CT. Todo cambio actual exige
baseline vigente, plan dirigido, revisión y autorización propios. Node Exporter,
su target y las reglas de cola ya están activos.

El instalador `install-relay.sh` requiere un CT dedicado y los siguientes ficheros
en `/etc/infra-mail/private` con acceso solo de root; se conserva como mecanismo
versionado, no como autorización para ejecutarlo:

| Fichero | Contenido |
|---|---|
| `tls.crt`, `tls.key` | Cadena y clave del certificado del endpoint interno |
| `service-users` | Identidades Dovecot con hashes de contraseña |
| `sender-login` | Mapa Postfix de dirección SMTP a identidades autorizadas |
| `relay-host` | Destino upstream con formato `[hostname]:587` o `[hostname]:465` |
| `relay-password` | Mapa del destino upstream a su usuario y contraseña |

Publica el target individual de Node Exporter y las reglas de
`services/infra-prom/config/rules/infra-mail.yml` solo después del ensayo
aislado. La ruta existente de Alertmanager envía estas alertas a Telegram.

## Ensayo con Mailpit

En el entorno desechable, ejecuta `install-mailpit.sh` y después
`install-relay.sh --mailpit`. El instalador fija el upstream del ensayo a
`127.0.0.1:1025`. Usa certificados e identidades sintéticas. Comprueba
desde un cliente SMTP que se exige STARTTLS, que el servicio solo puede
usar su remitente y que el mensaje aparece en la API de Mailpit en
`127.0.0.1:8025`. El ensayo no necesita las credenciales del proveedor.

Genera el material privado fuera del checkout con `prepare-private.py`
usando la IP que asigne DHCP. El generador conserva las contraseñas de los
consumidores y la CA entre ejecuciones. Copia al CT solo los ficheros
requeridos por el instalador. Conserva `ca.key` fuera del CT, distribuye
`ca.crt` como confianza y entrega a cada consumidor únicamente su contraseña.
Si el router no publica el nombre del CT, usa la IP concedida y cubierta por
el certificado. Comprueba de nuevo el endpoint si cambia la concesión.

El relay se usa para correo de negocio. Las identidades iniciales son CRMAPI
y GoTrue. Las alertas siguen en Telegram mediante su canal existente. El alta
de otro consumidor requiere la indicación del propietario.

## Cabeceras de salida

`smtp_header_checks` actúa en la entrega SMTP y elimina el salto generado
por el relay y los `Received` que exponen nombres locales o direcciones
privadas. Conserva los saltos públicos ajenos y las demás cabeceras.
El saludo SMTP usa el dominio de negocio. El proveedor puede registrar
en su propia cabecera la IP pública de la conexión que recibe.
`activate-outbound-headers.sh` guarda un respaldo de Postfix, verifica la
regla y recarga el servicio.

## Traducción del remitente externo

El [plan de CT632](../../docs/roadmap/planes/CT632-SENDER-TRANSLATION-PLAN.md)
mantiene el remitente autorizado de CRMAPI y GoTrue en submission. Después
de la autorización interna, un Milter del servicio de políticas valida y
traduce el From protegido. Cleanup traduce la dirección de sobre para
mensajes nuevos. Reply-To y los destinatarios se
conservan. Para activar o revertir la política, usa el script versionado
del plan. El instalador completo aplica los mismos mapas al provisionar.
