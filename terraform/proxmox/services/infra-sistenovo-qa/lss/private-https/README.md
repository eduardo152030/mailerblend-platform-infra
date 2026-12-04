# HTTPS privado de LSS QA

Propuesta de despliegue para revisión de infraestructura en PR #295.
CT109 termina TLS con su wildcard vigente. Publica los dos nombres LSS
solo a la LAN y verifica el certificado del segundo tramo, CT637
`192.168.1.74:18497`. El router LSS separa CRM y n8n por nombre y la
regla nft admite únicamente a CT109 en ese puerto. No hay publicación
adicional de Mailpit. El proyecto backend sigue en su red interna.

## Aplicación

1. Desde CT103 con el perfil existente, verificar nombres libres y
   coincidencia de la cuenta `321875578069` y la zona pública global
   `mailerblend.com` (`Z03441451AKGUYYSZDKVX`). Los A simples nuevos
   tienen TTL 300 hacia 192.168.1.71. La resolución pública revela los
   nombres y la dirección RFC1918. Confirmar las IP vigentes de CT109/637 y ventana de LSS. Obtener revisión del
   SHA y autorizaciones de la regla 12 y CT637. Validar la imagen CRM
   autenticada y verificar que su cliente usa el origen aprobado.
   Antes de aplicar el overlay, el propietario debe completar el alta
   nativa mediante el túnel administrativo loopback ya verificado.
   Confirmar `showSetupOnFirstLoad=false` y acceso con esa cuenta.
   Detener la publicación si el alta sigue disponible.
2. Emitir para el router un certificado de CA interna con SAN
   `qa-lss.mailerblend.com` y `qa-n8n.mailerblend.com`, guardar
   `server.crt` y `server.key` en la ruta protegida
   `/opt/lss-qa/private-https/tls`. Instalar solo su CA en la ruta
   `/etc/nginx/lss-qa/upstream-ca.pem` de CT109. Preservar el
   wildcard y la CA de Sistenovo QA.
3. En CT637, bajo `/tmp/lss-qa-heavy.lock`, capturar los servicios
   estables y el estado de workflow/volúmenes. Validar el overlay y
   concatenar `isolation.nft` y `private-https/ingress.nft`, en ese
   orden. Hacer `nft -c -f` y aplicar el mismo lote de forma atómica.
   La reconstrucción parte de la tabla LSS base, por lo que reaplicar
   el lote no duplica la excepción. Coordinar con Kimi antes de
   recrear exclusivamente los cuatro servicios del overlay. No cambiar
   los volúmenes o la clave de cifrado de n8n.

   Desde el directorio LSS, con el env protegido del proyecto:

   ```bash
   set -euo pipefail
   exec 9>/tmp/lss-qa-heavy.lock
   flock -n 9
   curl -fsS http://127.0.0.1:15679/n8n/rest/settings \
     | python3 -c 'import json,sys; sys.exit(json.load(sys.stdin)["data"]["userManagement"]["showSetupOnFirstLoad"] is not False)'
   docker compose --project-name lss-integrated-qa \
     --env-file /opt/lss-qa/lss-integrated.env \
     -f compose.yml -f private-https/compose.yml config --quiet
   cat isolation.nft private-https/ingress.nft | nft -c -f -
   cat isolation.nft private-https/ingress.nft | nft -f -
   install -m 0600 /dev/null /opt/lss-qa/private-https/enabled
   docker compose --project-name lss-integrated-qa \
     --env-file /opt/lss-qa/lss-integrated.env \
     -f compose.yml -f private-https/compose.yml \
     up --detach --no-build --no-deps router auth crm-api n8n
   ```

   El marcador conserva el overlay en las operaciones de `lifecycle.py`.
   Si falla el arranque, conservar el marcador y ejecutar la reversión
   bajo el mismo lock antes de retirarlo.
   Tras reiniciar CT637, restaurar primero el lote nft; el lifecycle
   bloquea `up` si falta la excepción. La prueba `runtime_isolation.sh`
   que retira la tabla temporalmente queda bloqueada con el marcador.

4. Desde CT109 comprobar TLS al upstream para ambos nombres y verificar
   que otra estación LAN no alcanza el puerto 18497. Instalar
   `ct109.conf` como vhost separado y ejecutar `nginx -t` antes de
   recargar. Validar con resolución explícita al CT109 antes de publicar
   DNS. Aplicar `route53-create.json` a la zona autorizada mediante el
   mecanismo existente. Esperar INSYNC y verificar desde la LAN.
5. Verificar en navegador CRM, autenticación GoTrue y redirects a
   `https://qa-lss.mailerblend.com`. Los issuer y clave JWT internos
   conservan la confianza aislada. Verificar 401 sin sesión en endpoints
   privados, rechazo de `/auth/v1/admin/`, y acceso solo por LAN.
   Validar el enlace `/auth/v1/verify` desde Mailpit con una cuenta
   sintética y confirmar que los logs de acceso no registran su token. En
   `https://qa-n8n.mailerblend.com/n8n/`, verificar que el inicio de
   sesión con la cuenta nativa ya creada, WebSocket y la ejecución
   manual funcionan. Confirmar que el POST de alta del propietario,
   webhooks y formularios externos siguen cerrados por HTTPS. Verificar
   Sistenovo QA y monitorización antes y después y comparar la identidad
   de sus contenedores.

## Reversión

El operador de CT109/CT637 responsable de la ventana revierte ante un
fallo de TLS, acceso desde otra red, pérdida de autenticación o regresión
de Sistenovo QA. El operador Route 53 ejecuta la reversión autorizada.
Quitar el vhost LSS de CT109 y recargar tras `nginx -t`. Usar el lote
`route53-rollback.json` solo si los dos registros coinciden exactamente
con el lote creado y la reversión está autorizada. En CT637, restaurar
la tabla LSS base con `isolation.nft`, retirar el marcador después de
quitar el vhost y ejecutar la misma operación
Compose solo con `compose.yml` para los cuatro servicios afectados.
Conservar los volúmenes y validar los listeners loopback. Los ensayos
que restauran la tabla nft base retiran el acceso HTTPS y se coordinan
con esta ventana.
