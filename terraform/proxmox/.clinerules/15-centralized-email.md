# 15 — CT632: servicio oficial centralizado de correo electrónico y relay SMTP

## 1. Regla principal

CT632 (`infra-mail`) es el **Official Centralized Email and SMTP Relay Service**
de la infraestructura Proxmox y de las aplicaciones compatibles gestionadas por
este repositorio. Su uso es obligatorio para correo saliente compatible, no una
recomendación.

Toda persona desarrolladora, operadora o agente IA que implemente entrega de
correo debe descubrir, consultar y evaluar primero `infra-mail`. No se puede
proponer otro relay o proveedor sin justificar la incompatibilidad y obtener
autorización expresa del propietario.

La entrada oficial de integración es [INFRA-MAIL](../docs/runbooks/INFRA-MAIL.md).
El contrato vigente verificado y el inventario prevalecen sobre documentación
histórica. Esta regla es permanente y no autoriza por sí misma acceso al relay,
altas de consumidores, envíos ni cambios productivos.

## 2. Reutilización obligatoria

Toda aplicación o servicio compatible que necesite correo saliente debe usar
`infra-mail`, incluidos:

- Correo transaccional, recuperación de contraseña y confirmación de cuentas.
- Notificaciones de usuarios y de negocio.
- Entrega de facturas, presupuestos y otros documentos.
- Confirmaciones de formularios y correo generado por aplicaciones.
- Workflows empresariales automatizados e integraciones de correo de n8n.
- Informes empresariales programados.

Las plantillas, el contenido y los workflows de entrega de negocio siguen siendo
responsabilidad de cada aplicación. El ciclo de vida de autenticación pertenece
a `infra-auth`; CT632 proporciona únicamente su transporte de correo aprobado.

## 3. Implementaciones prohibidas

Sin autorización expresa del propietario queda prohibido:

- Desplegar otro relay SMTP productivo o un Postfix/servidor de correo independiente.
- Conectar aplicaciones directamente a proveedores SMTP externos.
- Crear integraciones separadas de Amazon SES, SendGrid, Mailgun, Postmark o equivalentes.
- Duplicar credenciales de proveedores SMTP externos en aplicaciones.
- Implementar un relay anónimo o sin autenticación.
- Desactivar la verificación de certificados TLS o del hostname.
- Eludir restricciones de remitente, cuotas o límites de frecuencia.
- Exponer públicamente el relay SMTP privado.
- Enviar correo real desde entornos ordinarios de desarrollo o QA.

Las dependencias externas preexistentes no se migran automáticamente por esta
regla. Cada migración exige evaluación, compatibilidad, autorización y una tarea
propia. Mailpit y los relays aislados de ensayo no son servicios productivos.

## 4. Descubrimiento del servicio autoritativo

| Propiedad | Valor oficial |
|---|---|
| CT / hostname | 632 / `infra-mail` |
| IPv4 observada | `192.168.1.65`, asignada por DHCP; revalidar antes de integrar |
| Submission | SMTP por TCP 587 en la LAN autorizada |
| Seguridad | STARTTLS obligatorio antes de autenticar |
| Autenticación | Dovecot SASL; mecanismos `PLAIN` y `LOGIN` solo tras TLS |
| Identidad de certificado | CN `infra-mail`; SAN `infra-mail`, `infra-mail.lan` y la IPv4 observada |
| Confianza | CA interna `Homelab infra-mail CA`; verificación de cadena y hostname/IP |
| Autorización | Identidad exclusiva y remitentes permitidos por consumidor |
| Política | Cuota de destinatarios por identidad; relay anónimo denegado |
| Upstream | Proveedor SMTP existente configurado exclusivamente en CT632 |
| Observabilidad | Node Exporter y Prometheus; Alertmanager notifica por Telegram |
| Ensayo | Mailpit aislado, sin exposición ni enrutamiento productivo |

Consulta el runbook, [inventario](../inventory/services/infra-mail.yml) y
[configuración versionada](../services/infra-mail/README.md). El endpoint usa
DHCP: no conviertas la IPv4 histórica en permanente ni elijas un nombre que no
resuelva y valide el certificado. No inventes credenciales, remitentes, DNS,
puertos ni identidades.

## 5. Alta y configuración de consumidores

Todo consumidor productivo debe seguir el onboarding del runbook: justificar el
uso y propietario, consultar el servicio, aprobar el remitente, obtener la
autorización de alta, crear una identidad exclusiva, custodiar su secreto,
registrar Dovecot y el mapa remitente-login, aplicar la política, configurar
STARTTLS/CA y probar aislamiento, rechazos y activación autorizada.

Nunca reutilices la identidad SMTP de otra aplicación. Cada identidad debe poder
rotarse y revocarse sin afectar a las demás. La existencia de CT632 no concede
acceso automático ni aprueba un remitente, dominio, destinatario o volumen.

Los nombres `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`,
`SMTP_FROM`, `SMTP_STARTTLS` y `SMTP_CA_FILE` son un patrón ilustrativo. Conserva
el contrato soportado por cada aplicación y utiliza referencias de secretos, no
contraseñas ni certificados privados en Git.

## 6. Abstracción y sustitución del proveedor upstream

El proveedor SMTP externo debe permanecer **completamente abstraído** de las
aplicaciones consumidoras. Estas conocen únicamente el contrato interno de CT632,
su propia identidad y sus remitentes aprobados; nunca el endpoint, la autenticación
o las credenciales upstream.

La sustitución del proveedor debe poder realizarse exclusivamente desde CT632
mediante IaC y los mecanismos privados versionados, **sin modificar ni redesplegar
los consumidores**, siempre que se preserve el contrato SMTP interno y los
remitentes autorizados. Esto incluye endpoint, puerto, STARTTLS, identidad y
confianza del certificado, autenticación del consumidor, políticas y semántica de
respuesta. No traslades una particularidad del proveedor a las aplicaciones.

Toda sustitución requiere una tarea y autorización propias, evaluación de
compatibilidad y capacidad, secretos privados, pruebas aisladas, validación del
contrato inalterado, plan de reversión y evidencia de entrega cuando proceda.
El principio documentado no autoriza cambiar el proveedor en esta tarea.

## 7. Seguridad y credenciales

Aplica mínimo privilegio, identidades independientemente revocables, remitentes
aprobados, STARTTLS, verificación de certificado y hostname/IP, cuotas existentes
y acceso restringido al relay. Custodia las contraseñas con el mecanismo privado
aprobado y documenta rotación y revocación sin publicar valores.

Las credenciales upstream pertenecen exclusivamente a la configuración privada
de CT632 y nunca se distribuyen a consumidores. Las referencias privadas son:

- `/etc/infra-mail/private/service-users`
- `/etc/infra-mail/private/sender-login`
- `/etc/infra-mail/private/relay-host`
- `/etc/infra-mail/private/relay-password`

No expongas su contenido. No distribuyas `ca.key` ni otras claves privadas de CA;
entrega únicamente la CA pública necesaria para validar el relay.

## 8. Entrega y reintentos

Las aplicaciones deben distinguir mensaje generado, submission SMTP aceptada,
mensaje encolado, aceptación por el upstream, entrega confirmada al destinatario
y fallo de entrega. Nunca presentes una respuesta SMTP 250 o un DSN 2.0.0 del
upstream como prueba de recepción en la bandeja de entrada.

Reutiliza la cola, los reintentos y la monitorización del relay. Los reintentos
de aplicación deben ser acotados, con backoff e idempotencia razonable, evitando
duplicados descontrolados. No declares SPF, DKIM, DMARC o entrega en bandeja sin
evidencia específica del mensaje y remitente.

Conserva la evidencia histórica de #69: SPF y DMARC `pass`, DKIM ausente en el
mensaje probado y recepción en Hotmail confirmada por el propietario. No la
extrapoles a remitentes actuales, otros destinatarios o mensajes futuros.

## 9. QA y Mailpit

Aplica la [regla 13](13-ct637-qa-acceptance.md) y el Official Shared QA
Environment de CT637. Todo correo ordinario de pruebas debe usar destinatarios
sintéticos y Mailpit o el mecanismo sintético aprobado del proyecto.

Queda prohibido:

- Enviar recuperaciones productivas o correos de prueba a clientes reales.
- Usar credenciales SMTP productivas en entornos aislados.
- Redirigir el relay productivo compartido a Mailpit.
- Modificar el enrutamiento productivo para facilitar una prueba.

Para ensayar el relay, reutiliza `services/infra-mail/rehearsal/` en una máquina
desechable. Toda entrega externa real exige un destinatario controlado, un alcance
acotado y autorización explícita del propietario.

## 10. Correo de negocio, campañas y alertas de infraestructura

CT632 es el servicio oficial para correo compatible de negocio y aplicaciones.
La cadena de alertas de infraestructura permanece:

```text
Prometheus → Alertmanager → Telegram
```

No migres esas alertas a correo ni cambies su enrutamiento como consecuencia de
esta regla. Mantén las reglas existentes de disponibilidad, cola y frescura.

El marketing masivo, los contactos no solicitados y las campañas de alto volumen
no están autorizados automáticamente. Requieren aprobación separada, evaluación
de capacidad y compatibilidad del proveedor, y controles apropiados de
consentimiento y cumplimiento.

## 11. Relación con infra-auth

La [regla 14](14-centralized-authentication.md) gobierna identidad y
autenticación mediante CT639. Los correos compatibles de recuperación,
confirmación y verificación generados por `infra-auth` deben seguir usando la
integración aprobada con CT632.

No implementes recuperación, confirmación de cuenta o verificación de identidad
independientes en aplicaciones de negocio. `infra-auth` conserva el ciclo de vida
de autenticación; `infra-mail` proporciona el transporte. Compartir correo no
comparte contraseñas de aplicaciones ni concede acceso entre consumidores.

## 12. Preservación y cambios

Los consumidores iniciales aprobados son CRMAPI y GoTrue. No registres otros por
suposición ni migres integraciones externas preexistentes sin una tarea propia.

Todos los cambios persistentes deben ser declarativos, revisados y autorizados.
La reversión de una modificación documental o de configuración no autoriza
reinicios, despliegues, rotaciones, DNS, envíos ni sustituciones de proveedor.
Consulta el runbook oficial para el procedimiento y las comprobaciones.
