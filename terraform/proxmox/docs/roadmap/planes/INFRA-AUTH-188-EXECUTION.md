# Fase 7 · Ejecución de corte CRM #188

[Issue #188](https://github.com/eduardo152030/mailerblend-platform-infra/issues/188) ·
[Procedimiento](INFRA-AUTH-188-CUTOVER.md) · [Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183).

## Dirección y pruebas previas · 4 de diciembre de 2026, Europe/Madrid

[PR #267](https://github.com/eduardo152030/mailerblend-platform-infra/pull/267)
integrado en `64acf3f4e18add314c4ff04516187595b612e013`. Aplicado el plan
aprobado `b458d68c293ce9262c9ac766069f2a6ae3565f5357015eab5e653bd511f554e0`:
cero altas, un cambio, cero bajas. CT639 reinició por el cambio de red y
conservó volumen, MAC, consola, recursos y cuatro contenedores sanos. PVE,
SSH, IPv4, DNS, Grafana y dos scrapes coinciden con la configuración
192.168.1.75/24, vmbr0, gateway/DNS 192.168.1.254. Plan posterior sin
cambios. ARP vio una sola MAC y el propietario aceptó el riesgo residual
de DHCP futuro. RouterOS quedó fuera de esta intervención.

ACL candidata probada con recursos temporales. CT109 llegó a 18090,
CT610 recibió denegación, el bridge alcanzó CT632/587 y no alcanzó
GoTrue legado ni el host. Componentes de prueba retirados. Sonda privada
probada con login, logout y retirada de la cuenta sintética de ensayo.
El propietario confirmó CRM y EVA como consumidores y la suspensión
de los flujos administrativos externos. La referencia de operador
correspondía a una identidad única y al sujeto de EVA.

## Primer intento y reversión

Freeze 01:33:37 CET. El estado origen congelado coincidió con la
salvaguarda cifrada y restaurada, ajustando únicamente el cambio previsto
de admisión a NOLOGIN. Transferencia e integridad verificadas a las
01:34:14. SMTP en el bridge candidato aceptó STARTTLS con CA aprobada,
autenticación y remitente. RSET antes de destinatario. CRM UI, CRMAPI,
EVA, issuer, UUID, refresh, logout y revocación pasaron.

A las 01:35:15 falló la instalación de una regla de CT610 porque el
archivo no se había incluido en el staging de PVE. Se restableció el
freeze y se reconcilió CT639 en CT618 antes de reabrir el escritor.
A las 01:36:11 el proxy original y la autoridad única de CT618 estaban
restaurados. Se incorporó al staging el archivo exacto de #266 y se
verificó su huella como precondición del siguiente intento.

## Reintento · 4 de diciembre de 2026, Europe/Madrid

Freeze 07:20:22 CET. Se repitió la salvaguarda cifrada desde el origen
congelado, se restauró en la base desechable y se comprobaron las
huellas de filas, secuencias, catálogo, roles y grants. La base
desechable se retiró. La transferencia verificó igualdad a las
07:21:06. El SMTP de GoTrue en el bridge candidato acreditó STARTTLS,
autenticación y aceptación de remitente a las 07:21:23. Entrega externa
**NOT VERIFIED**, riesgo aceptado por el propietario; no se envió correo.

Los cinco upstreams de CT109 pasaron a 192.168.1.75:18090. Se comprobó
que revertir textualmente esos cinco valores reproduce el vhost previo.
SHA256 de vhost activo `15c85410fb2a81c3a28a5eb336fc2c7083551ce3e9f34dd50f4f69f8fdd2ccef`.
A las 07:21:33 pasaron CRM UI, CRMAPI con y sin sesión, EVA con el
mismo sujeto, issuer/audiencia, refresh, logout y revocación. CT610
validó con promtool y recargó a las 07:21:42. Los tres archivos de
monitorización de este PR coinciden byte a byte con CT610.

A las 07:21:44 empezó la observación. GoTrue legado constaba
`exited no` y su rol `NOLOGIN`. CT639 era el único escritor. Dos
targets UP, sonda privada en 1 y cero alertas FIRING de CT639 en
la primera comprobación. Solo se suspendió GoTrue legado.

## QA y límites

La ruta documentada de lifecycle devolvió conexión rechazada en
loopback 18095. Se verificaron los componentes reales por las redes
privadas ya existentes de CT637, con su cuenta sintética de operador:
health GoTrue y ready CRMAPI, login, acceso HTTP 200 autorizado y
401 sin token, refresh y logout PASS. Mailpit estaba healthy. No se
reconfiguró QA ni se usaron identidades o datos de producción allí.

Verificación posterior de lectura: Outline conservó el cliente
`outline-knowledge`, el issuer Dex y las JWKS por TLS. Esta comprobación
se añade a la sesión/documento aceptados en #187.

El bootstrap privado aprobado en #266 quedó instalado en CT639 y su
`--ct639 --dry-run` comprobó al operador migrado con cero altas, bajas
o cambios de rol. El marcador de CT618 señala CT639. El dry-run de
Compose informó PostgreSQL y GoTrue ejecutándose y sanos, sin recrearlos.

## Resultado de la observación

Ventana 07:21:44–07:51:44 CET, 30 minutos completos. El supervisor
registró diez y veinte controles antes de terminar su sesión con código
143, sin ejecutar rollback. La comprobación posterior reconstruyó la
ventana íntegra en Prometheus: 60 muestras de Node Exporter, 60 de
cAdvisor y 60 de login sintético, todas en 1. Cero muestras del contenedor
GoTrue legado y cero alertas FIRING de CT639 en la ventana. Hubo 19
muestras públicas de solo lectura como cobertura adicional. La sonda
privada mide GoTrue directamente. Se verificó el contrato de CT109 al
inicio y al final, con login, CRM UI/API, EVA, JWT, refresh y logout
PASS en ambos extremos. Al cierre CT618 seguía `exited no` y NOLOGIN.
CT639 conservaba LOGIN y el proxy aprobado.

Plan dirigido post-corte sin cambios. Grafana Fleet y Details PASS,
con dos scrapes y cuatro contenedores observados. Salvaguarda cifrada
de la ventana conservada bajo custodia privada de PVE. Los cambios de
CT610 quedan reproducibles desde los archivos de este PR. Resultado
técnico PASS. La aceptación final del propietario y la integración de
la evidencia siguen pendientes antes de cerrar #188.
