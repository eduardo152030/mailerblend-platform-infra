# Sistenovo R2 · Entrada HTTPS dedicada

30/11/2026 Europe/Madrid. Issue #109. Rama ops/sistenovo-r2-https.
`sistenovo.es` usa DNS de Nominalia. Se eligió la zona pública existente
mailerblend.com en Route 53, donde qa-crm y qa-web estaban libres.
CT103 conserva el CRM/BD/Mailpit. El relay dedicado establece TLS público
por ACME y escucha los puertos de aplicación solo en loopback mediante
un túnel SSH de sentido CT103 → relay. El túnel usa una clave exclusiva y
el host remoto se verifica por la clave pública de su consola de EC2.
El relay tiene firewall propio, IMDSv2 y disco cifrado. El operador entra
por /32 y la preview añade Basic Auth. CRMAPI valida su secreto de ingesta.
Gateway añade /32, token de envío y throttling. La pila de producción,
CT109, CT618 y CT9618 quedan fuera del change set.

Coste estimado con 730 h, sin cargas ni créditos. t4g.nano standard
en Irlanda ~3,40 USD/mes, IPv4 ~3,65 USD/mes, 8 GiB gp3 ~0,75 USD/mes,
Secrets Manager ~0,40 USD/mes. Gateway, Lambda, DNS y transferencia se
facturan por uso. Presupuesto operativo estimado 9–12 USD/mes antes de
impuestos para la matriz de QA, sin alta de otra zona ni NAT Gateway.
Referencias: https://aws.amazon.com/ec2/pricing/on-demand/,
https://aws.amazon.com/vpc/pricing/, https://aws.amazon.com/ebs/pricing/,
https://aws.amazon.com/api-gateway/pricing/.

Aplicar únicamente un change set CREATE de SistenovoQaHttps con acciones
Add. Los dos únicos registros en Route 53 son qa-crm y qa-web.
Conservar el change set y el digest de plantilla. Verificar TLS, rechazo
sin autenticación y respuesta de CRMAPI antes de publicar la preview.
Para reversión, detener el túnel y eliminar solo SistenovoQaHttps.

## Despliegue y verificación

- Gateway, Lambda y logs QA proceden de #4 sobre #2. Se ejecutó únicamente
  el change set revisado para SistenovoLeadsQaStack con 17 altas. El
  Gateway rechaza HTTP 401 sin token y HTTP 403 para un origen ajeno.
- Se aplicaron siete altas de SistenovoQaHttps. El primer relay falló
  durante cloud-init por la ausencia de /run/sshd. El cambio revisado
  sustituyó solo la instancia QA y su asociación EIP, conservando los
  registros DNS y el secreto. TLS verificado sin ignorar certificados.
- Se publicó la preview en qa-web.mailerblend.com con el build spec QA
  y rewrite al archivo .html. La preview exige autenticación y /32.
  El navegador puede conectarse solo al sitio y al Gateway QA, sin Cal.com
  ni GTM. CRM QA usa /32 para operadores y el secreto de ingesta para Lambda.
- El Compose de CT103 aplica sus migraciones sobre un volumen propio, sin
  puertos públicos de PostgreSQL ni Mailpit. El worker entrega a Mailpit.
  #118 se probó contra ese mismo Compose con usuarios sintéticos.
- El caso A creó un formulario, un contacto y un correo, sin oportunidad.
  El caso B inicial devolvió 502 por el CHECK versionado de servicio que
  aún decía Cloud & DevOps. La transacción revirtió el alta. La migración
  15 se limita a sistenovo_qa y alinea ese valor al catálogo activo.
- Comparación antes y después de la plantilla, CodeSha256 de Lambda y
  deployment stage prod: huellas idénticas. No se empleó terraform apply.

Guardar secretos, clave de túnel y contraseñas en el estado privado de QA.
El proceso de túnel y el artefacto web dependientes de CT103 deben estar
activos antes de la aceptación. El coste del relay continúa mientras exista
la pila, incluso si el proyecto Compose se detiene.

Aceptación E2E. Tres probes (Unqualified 10, Hot urgente 70 y Qualified
con click ID 50) y 76 casos matriciales pasaron, mitad escritorio y
mitad móvil. Los 79 UUID tienen Gateway, Lambda, SQL, CRM y Mailpit.
Cinco negativos se bloquearon antes de Gateway y dejaron cero contactos.
Se comprobaron cuatro plataformas y 12 casos UTM sin click. Siguieron
sin cambios los pesos y la política de sesión. Durante la matriz se
conservó el 502 inicial y se corrigieron caché y orden de verificación
del outbox en el runner, sin volver a enviar UUID ya persistidos.

La UI de marca sigue en #118. Recuperación, contraseña nueva, recarga
y logout pasaron en HTTPS QA. El dashboard de operador consulta bloques
fuera de su permiso y recibe 403, observación de R7 #114. La base vacía
también omitía las tablas para la consulta de estado de LinkedIn. La
migración 16 instala solo las dependencias de lectura en QA. La migración
histórica 10 falló en PostgreSQL 16 al crear un índice con DATE(timestamptz).

## Reconciliación de integración · 04/12/2026

Ronda `reconciliation`; HEAD original `fcd3ad8c16ed440b40752a9eaf01cb28590dfba8`;
base actual `de5bbe8703b7248518497d5c83e5b19b7a6a88ce`; worktree
`/home/jainer/work/mailerblend-platform-infra-sistenovo-r2-https`.
Se conservaron ambas partes de los tres conflictos documentales en orden
cronológico, incluido el cierre #147 ya integrado. Código, SQL y plantillas del
PR permanecen sin cambios.

Validación local: `git diff --check`, `py_compile`, `bash -n`, guards/transacciones
SQL, YAML de Compose y enlaces relativos PASS. No se ejecutaron AWS,
CloudFormation, migraciones, Docker ni runtime. La evidencia de aceptación
histórica se conserva y no sustituye la revisión del contexto actual.

Siguiente paso: revisión independiente de otra sesión sobre el SHA reconciliado
y posterior aceptación exacta del Product Owner antes del merge. La resolución
realizada en esta sesión es implementación de integración, no revisión
independiente. Reversión del merge mediante revert PR bajo la política vigente;
la reversión de recursos QA ya desplegados requiere su propia autorización.
