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
