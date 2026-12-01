# sGTM de Sistenovo

Fase A DONE y Fase B con infraestructura validada (01/12/2026, Europe/Madrid). Snippet web publicado y validado. Medición extremo a extremo pendiente.
Rama `ops/sistenovo-sgtm`, worktree `/tmp/mailerblend-sistenovo-sgtm`, base y SHA de inicio
`e486d321e6687f14836ba4a53fe3cf4186d5b574`. Referencia [D-048](CT615-SGTM-D048-RECOVERY.md).
PR de revisión [#149](https://github.com/eduardo152030/mailerblend-platform-infra/pull/149).
La Fase 4 de cobertura mantiene su alcance cerrado. Este plan añade un servicio independiente.

## Alta con plantilla oficial

El propietario autorizó el alta de CT638 y pidió seguir el flujo estándar. Véase
[Alta de un LXC mediante IaC](../runbooks/NEW-LXC-PROVISIONING.md) y el
[ejemplo Docker](../../examples/new-lxc/docker-service.yml).
El bundle privado generado por `scripts/new-lxc.py prepare` pasó `validate`
con un plan mock de 1 alta, 0 cambios y 0 destrucciones. Se añade al plan real
su `ssh-bootstrap.auto.tfvars.json`, exclusivamente para CT638. El recurso
existente ejecuta el bootstrap por `pct-merge` en la creación. Firma y verifica
SSH sin copiar la clave privada. El bundle de monitorización queda preparado.
Instalar cAdvisor, montar sockets y activar discovery requiere el alcance
específico del runbook.

### Resultado del intento autorizado

Capacidad PVE revisada antes del apply: MemAvailable 22,1 GiB, swap libre 9,0 GiB y
local-lvm con margen. CTID 638 libre y sin ocupación observada de 192.168.1.138
en Proxmox o ARP; el rango DHCP del router queda sin acceso para verificar.
El plan real por TLS estricto incluyó el bootstrap oficial de CT638 y volvió a
mostrar 1 alta, 0 cambios y 0 destrucciones. Los 20 tests de provisioning pasaron.

El token existente recibió HTTP 403 al crear el LXC con el feature keyctl.
PVE confirmó que el CTID seguía libre y el recurso no aparece en el estado
Terraform. No se preparó Docker, no se cargó nftables en el CT y CT109 sigue
intacto. Recuperación propuesta según el runbook: autorización explícita para
sesión efímera root@pam por SSH estricto, nuevo plan dirigido con TLS verificado,
y apply exclusivo de CT638 conservando nesting/keyctl.

### Reanudación con sesión efímera

El propietario autorizó root@pam por SSH estricto para este alta y, como
mecanismo estándar, para los futuros CT Docker con alta ya aprobada.
El [wrapper versionado](../../scripts/new-lxc-root-session.sh) produjo el plan
TLS estricto y aplicó solo CT638. SSH recibió PASS con la clave del propietario.
La lectura PVE confirmó RUNNING, 2 cores, 2048 MiB RAM, 512 MiB swap,
16 GiB en local-lvm y 16 GiB visibles en el filesystem, IP 192.168.1.138/24,
vmbr0 con firewall de interfaz, nesting, keyctl y LXC no privilegiado.
Un plan dirigido posterior devolvió 0 altas, 0 cambios y 0 destrucciones.

Docker 29.9.3 y Compose 5.7.1 instalados mediante IaC. Política nftables activa
antes de Docker. Con listeners temporales, CT109 pudo abrir 18091 y 18092;
PVE agotó el timeout en ambos y el contador DROP subió de 0 a 4 paquetes.
Los listeners terminaron. El proyecto no tiene .env ni contenedores.
Una segunda preparación conservó PID y activación de Docker y del filtro.
La prueba con DNAT real se repite en B. No se instalaron exporters ni se
activó discovery. Siguiente paso: revisión y segundo OK para Certbot/reload
de CT109. No se tocó la publicación de Mailerblend.

## Arquitectura

```mermaid
flowchart LR
  B[Navegador] -->|Consulta A| D[DNS: 79.156.8.245]
  B -->|HTTPS| E[CT109 Nginx nativo: 192.168.1.71]
  E -->|data.sistenovo.es| S[CT638 Serving: 18091 a 8080]
  E -->|data-preview.sistenovo.es| P[CT638 Preview: 18092 a 8080]
  S -->|PREVIEW_SERVER_URL pública| E
```

| Rol | Servicio / contenedor | Host público | Destino CT109 | Local CT638 |
|---|---|---|---|---|
| Serving | sgtm / sistenovo-sgtm-serving | data.sistenovo.es | 192.168.1.138:18091 | 127.0.0.1:18091 |
| Preview | sgtm_preview / sistenovo-sgtm-preview | data-preview.sistenovo.es | 192.168.1.138:18092 | 127.0.0.1:18092 |

Configurar `https://data.sistenovo.es` como Server container URL en GTM.
Serving usa `https://data-preview.sistenovo.es` como PREVIEW_SERVER_URL.
Hay una instancia por rol y puerto interno 8080. Compose fija imagen por digest,
healthcheck Node nativo, `unless-stopped` y logs json-file de 10 MiB con tres archivos.
Los logs tienen formato propio derivado del de Mailerblend, sin cabeceras Preview,
referer, user-agent ni query string.

## Fase A · Alta y publicación con aprobaciones

1. **Antes de Terraform apply**, revisar el plan dirigido a
   `proxmox_virtual_environment_container.svc["infra-sistenovo-edge"]` y pedir OK.
   Revalidar CTID 638 e IP 192.168.1.138 en PVE, DHCP/reserva y LAN. Usar el estado
   operativo y las variables privadas. Guardar el plan en directorio restringido
   y regenerarlo si cambia el estado. Exigir 1 alta, 0 cambios y 0 destrucciones.
2. Tras el OK, aplicar el plan dirigido. Comprobar `pct config 638` y `df -h /`
   en CT638. Verificar rootfs asignado de 16 GiB, IP estática, vmbr0, firewall=1,
   CPU, RAM y swap. Se usa una plantilla Debian 12 directa porque el clon CT106
   tiene 50 GiB de disco.
3. Ejecutar `bash services/infra-sistenovo-edge/provision/run.sh prepare --approved-ct`.
   Instala Docker/Compose y la política nftables versionada, y copia el modelo
   y ejemplo a `/opt/infra-sistenovo-edge`. Docker requiere que la unidad de
   firewall se cargue primero. nftables filtra la IP LAN antes de DNAT y el
   bridge Docker después de DNAT. Los binds de loopback permiten la salud local.
4. Ejecutar `bash services/infra-sistenovo-edge/provision/run.sh verify-network before-start`.
   Exige acceso desde CT109 y rechazo desde PVE en ambos puertos con listeners
   temporales. Revisar incremento de contadores DROP. Si el filtro o la prueba
   falla, detener la Fase A. El firewall de interfaz PVE queda declarado y no es
   el control efectivo mientras el firewall global está desactivado.
5. **Antes de recargar CT109 o ejecutar Certbot**, revisar los dos vhosts HTTP
   iniciales y los HTTPS definitivos, y pedir un segundo OK.
   Ejecutar `bash services/infra-sistenovo-edge/provision/run.sh edge --approved-reload`.
   El script respalda los paths de Sistenovo, valida Nginx antes de recargar y
   usa Certbot nginx HTTP-01 por host. Vuelve a instalar los vhosts canónicos
   y comprueba el hash del vhost Mailerblend. Con archivos y certificados
   válidos, una segunda aplicación sin cambios evita recargas. Antes de B,
   el proxy puede responder 502 por falta de upstream.

## Fase B · Arranque y aceptación

01/12/2026. El propietario autorizó sustituir el digest histórico antes del
primer arranque. `docker pull gcr.io/cloud-tagging-10302018/gtm-cloud-image:stable`
en CT638 resolvió `sha256:a3f1185e825179789c2142804d21ef08838ef5896c42fbbe6beca1db2db93f1d`.
Compose fija ese digest para ambos roles. La consola GTM indica 4.7.0 según
el propietario. La imagen no presenta etiqueta OCI de versión, por lo que la
identidad comprobada en el registro es el digest. D-048 documenta probable
caducidad del bootstrap de Mailerblend; el digest por sí solo no fija el
bootstrap servido remotamente.

Resultado del intento: archivo local restringido a 0600 y configuración
instalada por stdin como root:root 0600. Preview quedó en estado Created.
Docker/runc devolvió OCI runtime create failed con permission denied en
net.ipv4.ip_unprivileged_port_start. Serving no se creó. La puerta de salud
Preview impidió el avance. Se conserva el LXC sin privilegios y el perfil
AppArmor existente. El [runbook de alta](../runbooks/NEW-LXC-PROVISIONING.md)
exige autorización específica de CT638 para aplicar una excepción AppArmor.
La autorización se concedió posteriormente, como mecanismo permanente para
primeros arranques Docker ya aprobados ante el fallo exacto.

### Resultado tras la recuperación

01/12/2026, 14:51 CET. El flujo `run.sh start-existing` confirmó el error,
guardó la configuración original en
`/var/lib/knowledge-platform-apparmor/638.before.conf` (0600), aplicó
`lxc.apparmor.profile: unconfined` solo a CT638 y lo reinició una vez.
PVE confirmó que conserva unprivileged=1, nesting=1 y keyctl=1.
Preview arrancó a las 13:51:37 UTC, antes de Serving a las 13:51:43 UTC.
Ambos quedaron healthy con el digest fijado, RestartCount 0 y GET /healthz
200 por loopback y desde CT109. PVE quedó bloqueado en ambos puertos con
Docker activo; el contador DROP subió de 0 a 4. La segunda ejecución de
start-existing conservó IDs y StartedAt. CT109 sigue pendiente de autorización
de publicación. TLS público y correlación de X-Real-IP siguen pendientes.

Rollback del perfil: usar el `rollback 638` del script enlazado en el runbook.
Retira la directiva gestionada y reinicia CT638. Conservar respaldo, .env e
imagen. Puede volver el fallo de runc si se restaura el perfil anterior.


Entregar el secreto mediante un fichero privado con una única línea
`CONTAINER_CONFIG=<valor>`. Ejecutar desde la raíz del módulo
`bash services/infra-sistenovo-edge/provision/run.sh start < /ruta/privada/sgtm.env`.
Se recibe por stdin, se valida sin mostrarlo y se instala atómicamente como
root y 0600 en `/opt/infra-sistenovo-edge/.env`. La exclusión global
`**/.env` cubre el archivo en Git. Mantener el valor fuera de argumentos,
salidas, TF state y artefactos. El script espera Preview healthy y GET local
200 antes de levantar Serving, y verifica el GET local de Serving.

- Repetir `run.sh verify-network running` con Docker activo para cubrir DNAT.
- Comprobar GET 200 y TLS válido con curl en `https://data.sistenovo.es/healthz`
  y `https://data-preview.sistenovo.es/healthz`. Las dos URLs HTTP deben devolver
  301 a sus HTTPS correspondientes.
- Desde un cliente de Internet, enviar a cada host un GET a
  `/__sgtm_ip_probe_<nonce>`. Una respuesta 404 al probe es admisible.
  Durante la petición capturar en CT638 con `timeout 15s tcpdump -l -A -s 0 -i eth0`
  y filtro BPF `tcp and src host 192.168.1.71 and dst host 192.168.1.138 and dst port 18091`
  (18092 para Preview). Canalizar directamente a `python3 verify-client-ip.py <nonce>`
  desde el bundle en `/opt/sgtm-iac/services/infra-sistenovo-edge/provision/`.
  El parser descarta el resto y comprueba que X-Real-IP coincide con la última
  IP de X-Forwarded-For y que es pública. Correlacionar con la IP del probe
  correspondiente en el access log de CT109. No persistir ni imprimir paquetes.
- Comprobar que Mailerblend conserva GET /healthz 200 y que una segunda
  aplicación de Compose conserva los contenedores sin recrearlos.

## Pruebas y estado · 01/12/2026

| Prueba | Resultado |
|---|---|
| CTID e IP candidata | PVE acepta VMID 638. La IP no apareció en configuración LXC, no respondió a ping y dejó vecino INCOMPLETE. Comprobación DHCP/reserva pendiente antes de aplicar. |
| Plantilla y datastore | Plantilla Debian 12 presente; local-lvm activo con espacio para 16 GiB. |
| DNS y HTTP inicial | Ambos A resuelven a 79.156.8.245. HEAD HTTP 404. Los nombres no estaban en configuración Nginx habilitada ni tenían certificado local. |
| Terraform | Validate PASS. Plan dirigido de 1 alta, 0 cambios, 0 destrucciones. 638, 2 cores, RAM 2048 MiB, swap 512 MiB, disco 16 GiB, LXC no privilegiado, IP estática en vmbr0 y firewall de interfaz. |
| Validaciones locales | Compose v5.7.1 con dato sintético, Nginx 1.18 con TLS de prueba, nftables en namespace aislado y parser de IP con muestras positivas y negativas: PASS. |
| Vhosts y servicios en producción | Pendientes de los dos OK. |
| Firewall, ACME y aceptación B | Pendientes de CT638 y posterior entrega del secreto. |

## Rollback

Detener solo sgtm y sgtm_preview de CT638 con Compose stop si falla B.
Conservar el .env con sus permisos y las imágenes para recuperación. El
despliegue de Nginx restaura automáticamente paths y enlaces de Sistenovo
si falla. Para rollback posterior autorizado en CT109 ejecutar
`bash /opt/sistenovo-sgtm-iac/services/edge-router/nginx/sistenovo-sgtm/restore.sh <backup>`
con el backup que imprimió deploy.sh. Valida Nginx antes de recargar y
conserva los certificados. Comprobar la salud de Mailerblend tras la recarga.
Para el alta, conservar CT y disco hasta aclarar el fallo. La eliminación de
recursos se revisa como un plan Terraform independiente.

Fuera de alcance, rotación y alineación de Mailerblend
en [issue #148](https://github.com/eduardo152030/mailerblend-platform-infra/issues/148).

## Autorización de publicación

01/12/2026. OK del propietario para vhosts, Certbot y recargas de CT109, y para instalar GTM-PCTN89RW en la web pública versionada.


### Publicación CT109 y aceptación técnica

01/12/2026, 14:57 CET. CT109 instaló ambos vhosts desde IaC. Nginx validado
antes de recargar. Certbot nginx HTTP-01 emitió ambos certificados Let's Encrypt
con vencimiento el 01/03/2027. Backup previo de los paths gestionados:
`/root/sistenovo-sgtm-nginx.xLg3RN`. Conservar ese backup para restaurar el
estado previo a la primera publicación. Una segunda aplicación conservó
los PIDs de los workers. El hash del vhost Mailerblend se conservó y su
GET /healthz siguió en 200.

| Host | GET /healthz HTTPS | HTTP | IP original |
|---|---|---|---|
| data.sistenovo.es | 200 con TLS verificado | 301 hacia la misma ruta HTTPS | X-Real-IP y último X-Forwarded-For coinciden con el peer público de CT109 |
| data-preview.sistenovo.es | 200 con TLS verificado | 301 hacia la misma ruta HTTPS | X-Real-IP y último X-Forwarded-For coinciden con el peer público de CT109 |

Prueba de IP mediante dos GET con nonce desde un cliente HTTP externo. Se
capturaron en CT638 únicamente las cabeceras de interés para las sondas y se
correlacionaron con el access log dedicado de CT109. Sin publicar IPs ni
conservar paquetes. El ensayo desde la LAN por sí solo no acreditó IP pública.

### Snippet web GTM

El sitio público redirige de sistenovo.es a www.sistenovo.es. Producción seguía
sirviendo GTM-M4BZG4JN. El propietario confirmó que GTM-PCTN89RW lo sustituye.
[PR web #5](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/pull/5)
cambia el script del head y el iframe noscript del body en index.html, rama
`feat/sistenovo-gtm-pctn89rw`, base `7cfbbcb3`, candidato `8d7b277a`.
El build de Amplify se reprodujo localmente y los 13 HTML generados contienen
solo el ID nuevo. Google respondió 200 para ambos recursos del nuevo contenedor.
Chromium verificó una sola petición al nuevo ID en cada modo, con y sin JS,
interceptando la red externa para evitar eventos.
El checkout de aws-workshop sirvió para identificar el repositorio y no se editó.
El propietario integra el PR web y Amplify publica main. Después verificar el
HTML de producción y las peticiones del navegador a data.sistenovo.es. El JS
público de GTM no mostró ese host como literal durante la revisión. El transporte
de eventos y la recepción en GA4 siguen sin comprobar.


### Release web

01/12/2026. A petición del propietario se integró el PR web #5. Amplify main
job 84 terminó SUCCEED para `1019d3f4895743f357791d06a8fc5bd543649bdf`.
Portada y /contacto devolvieron 200 y solo GTM-PCTN89RW, una vez en el script
y una vez en noscript. Chromium cargó el GTM nuevo y confirmó form_submit,
generate_lead y conversion tras una respuesta 200 simulada. Se interceptó
el POST y se bloqueó el envío de analítica. En esa prueba no se observó un
intento hacia data.sistenovo.es; queda pendiente la medición hasta GA4.

## Logging sGTM v2 · DONE

01/12/2026. Seguimiento del [diagnóstico de logs](https://github.com/eduardo152030/mailerblend-platform-infra/pull/149#issuecomment-7314266841).
Ronda de logging en `ops/sistenovo-sgtm`, base `6273b98a`. Alcance limitado a
los dos vhosts Sistenovo. Preparar formato y mapas, validar con datos
sintéticos y ejecutar `nginx -t` sobre copia de CT109. La recarga y la sonda
pública quedan sujetas al OK del propietario.

`sgtm_v2` añade ISO 8601, método, ruta sin query, estados y tiempos. Extrae
solo `en`, `tid`, `ep.form_id` y `ep.conversion_type` con valores acotados.
No lee los parámetros del cuerpo POST. IPv4 termina en 0. IPv6 queda en /48.
Los archivos conservan sus rutas, cubiertas por el patrón
`/var/log/nginx/*.log` con `daily`, `rotate 14` y `logrotate.timer` activo.

`nginx -t` pasó en CT109 sobre una copia de su árbol de configuración con
los dos vhosts propuestos. Los archivos activos y sus workers siguen con
la configuración anterior. La prueba aislada con Nginx 1.18 validó nueve
direcciones sintéticas, los cuatro parámetros permitidos y la exclusión de
query completa, cid, sid, cookies y User-Agent.

Ejemplo del entorno aislado con upstream de prueba:

```text
2026-12-01T15:31:02+01:00 data.sistenovo.es "GET /g/collect" 200 upstream=127.0.0.1:19091 upstream_status=200 rt=0.000 urt=0.000 en="log_test" tid="G-TEST" ep_form_id="contact_form" ep_conversion_type="contact_form_submission" ip=198.51.100.0
```

Tras aprobación, ejecutar `run.sh edge --approved-reload`. El despliegue
respalda los dos vhosts y el fragmento nuevo, revalida la sintaxis antes de
recargar y mantiene el formato de Mailerblend. Confirmar con el GET
`/g/collect?v=2&tid=G-TEST&en=log_test` y mostrar solo su nueva línea
anonimizada. Conservar el respaldo que imprima el despliegue para rollback.


### Activación en CT109

01/12/2026, 15:35 CET. Con el OK del propietario, se instalaron únicamente
`/etc/nginx/conf.d/sistenovo-sgtm-v2.conf` y los dos vhosts Sistenovo bajo
`/etc/nginx/sites-available/`. Se conservaron los enlaces y los formatos
previos. Backup de los dos originales y registro del fragmento nuevo:
`/root/sistenovo-sgtm-nginx.20261201T153516.fbpQ52`.
`nginx -t` de la configuración real pasó y se ejecutó reload. Los hashes de
Mailerblend y de los formatos previos se mantuvieron. Los tres GET /healthz
respondieron HTTP 200 con TLS verificado.

Sonda pública `G-TEST`, HTTP 200. La marca del servidor está en UTC:

```text
2026-12-01T14:35:17+00:00 data.sistenovo.es "GET /g/collect" 200 upstream=192.168.1.138:18091 upstream_status=200 rt=0.250 urt=0.250 en="log_test" tid="G-TEST" ep_form_id="-" ep_conversion_type="-" ip=192.168.1.0
```

Para restaurar este respaldo concreto, copiar los dos archivos .conf del
backup a sites-available y retirar el fragmento nuevo identificado en
new-path.txt. Ejecutar `nginx -t` antes de recargar. Durante la activación,
el procedimiento restauraba esos tres paths automáticamente si fallaba
una comprobación. Logrotate reconoció ambos archivos con rotación diaria
y 14 copias en modo de prueba.


## Monitorización

[CT638 en Prometheus, Blackbox y Grafana](planes/CT638-MONITORING-PLAN.md).
