# Gateway HTTP privado de Sistenovo QA

CT637 es el **Official Shared QA Environment**. Este documento mantiene el
procedimiento específico del proyecto persistente `sistenovo-crm-qa`; la política,
acceso, concurrencia y preservación comunes están en el
[runbook compartido](../../../docs/runbooks/CT637-SHARED-QA.md). El estado general
y los proyectos vecinos se consultan en [NOTES](../NOTES.md). Las operaciones
rutinarias autorizadas no conceden despliegues, migraciones ni cambios estructurales.

Este servicio amplía el Compose de CRM QA y permanece en su red interna.
Nginx debe enviar la ruta de ingesta desde el preview privado autenticado
a `lead-gateway:8080`. La conexión directa desde fuera de Compose queda
sin publicar. El Origin validado por el gateway complementa la restricción
de acceso en el proxy. Validar DNS, TLS y el proxy antes de habilitar tráfico.

Preparar un directorio con `gateway.mjs` y `lead-handler.mjs`. El segundo es
el bundle del handler Lambda real de la rama de idempotencia del backend.
Usar el build esbuild del repositorio y guardar SHA de origen y hash del
artefacto en la evidencia. Mantener el directorio y el fichero de entorno
fuera de Git. Seleccionar el Compose principal de CRM y este override con
dos argumentos `-f`, en ese orden. Usar secretos sintéticos nuevos.
El worker de CRM entrega avisos a Mailpit. La ruta SMTP directa de Lambda
queda desactivada mediante la variable de QA.

El runtime adapta HTTP a eventos REST API Gateway v1, conserva headers y
query, limita peticiones a 5/s con ráfaga de 10 y emite logs sin payload.
El plazo del handler y los retries los define el backend. El origen,
las rutas y el acceso deben verificarse junto con el preview.

En CT637, preparar `/opt/sistenovo-qa` con los árboles versionados del
Compose de CRM, sus dependencias y `scripts/sistenovo-qa.py`. Copiar la
migración `15_webform_intake_receipts.sql` de CRMAPI #129 a `runtime/`.
En volúmenes recién creados se ejecuta tras el esquema base, seguida de
los grants de QA. En volúmenes ya inicializados aplicar ambos archivos
de forma dirigida y comprobar los permisos antes de usar idempotencia.
Usar `bash runtime/lifecycle.sh up` para crear el estado privado y
arrancar el servicio, y `status`, `check`, `users` y `stop` para
las operaciones de rutina.

`preview.conf` sirve el build prerenderizado QA de la web. El artefacto
requiere `VITE_LEADS_API_URL=/api/leads/submit` y modo Vite `qa`.
`upstream.conf` permite solo CT109 en el puerto TLS interno. Preparar el
certificado y clave de CT637 en `runtime/tls` con SAN
`sistenovo-qa.internal`. Copiar solo el certificado de confianza a CT109.

CT109 usa `private-edge.conf` y `private-edge-upstream.conf` con su
wildcard existente, ACL LAN y Basic Auth para la preview. Instalar la
configuración como vhost nuevo, validar `nginx -t` y recargar. Retirar
exclusivamente ese vhost y su directorio para revertir. Los registros A
en `route53-private-qa.json` apuntan a la IP privada de CT109 dentro de la
zona existente de mailerblend.com. El servicio se consume desde la red
privada. La prueba E2E usa solo esos dos hosts y credenciales sintéticas.

La migración 25 es exclusiva de QA y mantiene la etiqueta Cloud acreditada
en la ronda 4. La migración productiva de cualquier drift requiere una
revisión independiente.

## Reconstrucción controlada

Identificar las cinco revisiones de `versions.txt` y obtener sus fuentes en directorios separados.
Construir el handler desde la raíz de la Lambda con esbuild, desde el lockfile de ese repositorio:

```sh
npm ci
./node_modules/.bin/esbuild index.ts --bundle --platform=node --target=node20 --format=esm \
  --banner:js='import { createRequire } from "node:module"; const require = createRequire(import.meta.url);' \
  --outfile=/tmp/lead-handler.mjs
```

En la revisión de preview, usar `npm ci` y `VITE_LEADS_API_URL=/api/leads/submit npm run build:qa`.
Preparar el archivo con `bash runtime/package.sh <crmapi> <crm-ui> <lambda> <preview> /tmp/lead-handler.mjs <salida.tar.gz>`.
El paquete registra los SHA y huellas de los artefactos. Incluye solo los SQL de arranque y
carece de credenciales, estado de Terraform y volúmenes. Custodiar `qa.env`, la clave TLS privada
y el acceso Basic Auth fuera del paquete. En una reconstrucción se pueden emitir nuevos secretos
QA. Conservar el certificado público que CT109 verifica o actualizarlo durante una rotación autorizada.

Validar primero una copia desechable y ejecutar la matriz histórica antes de sustituir un entorno.
Para operación rutinaria usar el ciclo de vida en el CT ya aprovisionado. Para reconstruir solo
servicios se conserva el volumen existente. Una base desde cero requiere un volumen nuevo y
usuarios sintéticos creados con `lifecycle.sh users`. Para revertir el DNS, aplicar un cambio
`DELETE` con los mismos nombres, valores y TTL del lote versionado. Los diseños históricos de
API Gateway y relay AWS permanecen como evidencias y no forman parte del aprovisionamiento activo.

### Preflight L3 de atribución V1 · pendiente de autorización

Validar origen efectivo y DNS privados, rutas del frontend y que únicamente
el gateway pueda alcanzar la autoridad CRM. Entregar los tres SHA y artefactos
inmutables revisados, certificar copia de seguridad y las migraciones 21/22,
verificar grants no propietarios y bloquear SMTP, Ads, analítica externa y
CRMAPI de producción. Preparar el fichero opcional
`compose.attribution-candidate.yml` con secreto exclusivo de QA, sin habilitarlo
en el Compose ordinario. La autoridad de evidencia sintética usa el scope
`sistenovo-qa` y requiere un procedimiento de fixtures privilegiado separado.

Comprobar bootstrap, límites de tasa, receipt de estado, concurrencia, pérdida
de respuesta y recarga, retirada, expiración, representación CRM y outbox con
datos sintéticos. Para rollback, cerrar ingress, dejar de admitir nuevas
reservas, reconciliar las activas, apagar flags y conservar migraciones 21/22,
recibos y ledger. Mantener ingress cerrado con binarios que ignoran reservas.

### Auditoría L3-A del 02/12/2026

[Preflight efectivo, SHA y PRE-01–20](../../../docs/roadmap/planes/CT637-L3-PREFLIGHT.md).
El runtime observado conserva ingesta legacy, volumen de CRM QA y
Mailpit aislado. L3-B queda pendiente de gates, revisión exacta Web y
artefactos inmutables. La fixture de permisos del origen local no se
activa en el hostname CT637. No se modificó el runtime.

### CT637 con Attribution V1

Para el candidato instalado aplicar la composición de tres capas con
`candidate.env` protegido y ejecutar `lifecycle.sh candidate-plan`. Usar
`candidate-edge-check` para montar el guard nft y mantener cerrado el
tráfico LAN durante las validaciones. Tras readiness, `candidate-ingress`
habilita solo CT109. Si CT637 reinicia, volver a aplicar el guard antes de
arrancar el upstream. El arranque ordinario con dos capas corresponde al
runtime QA anterior. El perfil `qa-mailpit-verified` requiere verificar
egress y Mailpit antes de habilitar el worker.
[Registro de ejecución](../../../docs/roadmap/planes/CT637-L3-P-CANDIDATE.md#ejecución-l3-del-02122026).

### Credencial del runner Web por LAN

El usuario `sistenovo-qa-runner` se provisiona solo en CT109 con
`provision-preview-runner.py` y el vhost QA versionado. Su referencia es
`/root/sistenovo-qa-runner/preview-pass` en CT109. Un operador autorizado
puede leerla por SSH estricto directamente a la entrada o memoria del
runner. Evitar la salida estándar de consola, trazas, variables de
entorno y argumentos con el valor. El runner histórico admite
`--preview-user sistenovo-qa-runner` y espera `preview-pass` en su
directorio de estado protegido. En CT109, el directorio 0700 incluye el
backup 0600 y el registro de checksum. La lectura del archivo de
contraseñas por Nginx se efectuó sin reload.
