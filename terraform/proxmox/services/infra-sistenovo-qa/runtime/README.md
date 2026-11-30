# Gateway HTTP privado de Sistenovo QA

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
