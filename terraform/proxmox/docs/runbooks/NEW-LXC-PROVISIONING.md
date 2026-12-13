# Alta de un LXC mediante IaC

El bundle de nuevos LXC incluye el perfil de
[higiene de disco](PROXMOX-DISK-HYGIENE.md). Se renderiza desde el inventario
de políticas y se aplica tras verificar la identidad del CT y el acceso SSH.
Usa el perfil compacto para QA y el estándar para los demás CT nuevos.
Al incorporar el servicio al inventario, añade su entrada en
`inventory/disk-hygiene.json` y actualiza la matriz del runbook en el mismo PR.

Estado: **primer provisioning real CT627 PASS**, D063, 2026-11-10.
Los apartados D061/D062 conservan su contexto histórico; el alcance vigente de cada
intervención se consulta en [CURRENT-STATUS](../roadmap/CURRENT-STATUS.md).
El SSH Operator Access Gate queda pendiente de su primer ensayo autorizado en
la estación designada.
D063 probó un único CT real, CT 627 Voicebox, con creación, SSH, aplicación y monitorización.
Cada futura alta requiere autorización específica de identidad, IP/recursos/plantilla,
exporters y acceso exacto a sockets si usa Docker. El permiso de CT 627 fue específico del alta.

## 1. Declaración y preparación

Reutiliza `inventory/services/<service>.yml` y el recurso Terraform existente
`proxmox_virtual_environment_container.svc["<service>"]`; no hay otro módulo IaC.
Ejemplos no aplicables: [nativo](../../examples/new-lxc/service.yml) y
[Docker](../../examples/new-lxc/docker-service.yml), direcciones TEST-NET-2.
No reservar esas IP ni copiar ejemplos al inventario productivo.

La declaración exige CT ID/hostname/IP, CPU/RAM/disco, plantilla/SO, bridge/gateway/
DNS/storage/tags, entorno, propósito, propietario, apps/runtime/puertos, dependencias,
dominios, backup/limitaciones y requisitos de monitorización. Valores no conocidos:
`PENDING VERIFICATION`. Las aplicaciones se declaran; este flujo no las despliega.
No contraseñas, tokens ni URLs con autenticación en el inventario.

Preparar fuera del repositorio, sin sobrescribir un bundle anterior:

```sh
python3 scripts/generate-lxc-inventory.py --check
python3 scripts/new-lxc.py prepare \
  --spec examples/new-lxc/service.yml \
  --output "$HOME/.local/share/mailerblend-recovery/new-lxc/example-01"
python3 scripts/new-lxc.py validate \
  --bundle "$HOME/.local/share/mailerblend-recovery/new-lxc/example-01"
```

La preparación lee por defecto únicamente `~/.ssh/id_ed25519.pub`; otra fuente
pública se selecciona con `--ssh-public-key /ruta/propietario.pub`. Rechaza entradas
privadas y symlinks. La identidad privada permanece local y solo OpenSSH la utiliza
para firmar; una identidad cifrada debe estar disponible en el agente, sin prompts.

El bundle contiene copia de los mismos `.tf`, inventario existente más el candidato,
Notes/manifiesto/ficha, configuración systemd/CPU, cAdvisor si Docker, targets y reglas
esperadas aditivas, módulos Blackbox y plan mock revisable. Nunca copia tfstate,
credenciales o un backend productivo. Rechaza identidad/IP duplicadas y salidas dentro
del módulo operativo. Terraform>=1.7 para mocks; probado con1.14.3 y bpg/proxmox0.94.0.

## 2. Validación sin infraestructura

`validate` ejecuta fmt, init de providers sin backend (sin upgrade), validate y
`terraform test` con `mock_provider` y `command=plan`. El directorio de pruebas se
selecciona explícitamente y se exige que haya pasado una prueba; “0 tests” no sirve.
Exige exactamente **1 add / 0 change / 0 destroy** y misma versión del provider.
`plan.mock.txt` y `validation.log` son privados. No son un plan real aplicable.
La eliminación en la copia de una entrada de lock de provider no usado no modifica
el lock del repositorio ni actualiza el provider Proxmox.

```sh
python3 -m unittest discover -s tests/provisioning -v
terraform fmt -check
terraform validate
```

Comprobar contenido de los artifacts, CPU sin fallback físico, Docker opcional,
Notes con sus nueve secciones y estado no desplegado. Gate de primera ejecución:
plantilla real compatible, LXCFS/cgroup v2, arquitectura amd64, Python3/systemd,
TLS/SSH/acceso existentes y disco pedido>=raíz de plantilla (no reducir discos).
El ejemplo no acredita esas propiedades del CT106. No hay llamadas PVE en mocks.

## 3. Plan real: solo después de autorizar un CT concreto

Usar una declaración real fuera de `inventory/services` y preparar otro bundle.
Comprobar disponibilidad de CTID/IP mediante lecturas de Proxmox y red; no reservar
ni tocar DNS sin ese alcance. Verificar previamente la clave SSH de PVE en `~/.ssh/known_hosts`. El bootstrap
obtiene las claves públicas del host nuevo mediante ese canal confiable y `pct exec`,
y crea su propio `bundle/ssh/known_hosts`; nunca keyscan como prueba, checking=no
ni known_hosts=/dev/null. Requiere acceso root/pct ya autorizado en PVE y Python3
en la plantilla Debian/Ubuntu con systemd. No modifica la configuración SSH local.

Copiar únicamente la nueva declaración y su ficha del bundle al inventario real,
con revisión del diff. Conservar su bloque `provisioning.ssh.enabled: true`.
El `-var-file` privado vincula exclusivamente el servicio nuevo con su bootstrap.
No copiar su `.terraform`, estado ni todo el módulo sobre
producción. Regenerar Notes con el generador existente: conserva los registros
observados anteriores y añade el nuevo como PENDING VERIFICATION.

```sh
# Sustituir los valores; no usar IDs/IP de los ejemplos.
SERVICE=new-approved-service
PLAN_DIR="$HOME/.local/share/mailerblend-recovery/new-lxc/$SERVICE"
python3 scripts/generate-lxc-inventory.py
terraform fmt -check
terraform validate
terraform plan -input=false -parallelism=1 \
  -var-file="$PLAN_DIR/terraform/ssh-bootstrap.auto.tfvars.json" \
  -target="proxmox_virtual_environment_container.svc[\"$SERVICE\"]" \
  -out="$PLAN_DIR/create.tfplan"
terraform show -no-color "$PLAN_DIR/create.tfplan" > "$PLAN_DIR/create.review.txt"
terraform show -json "$PLAN_DIR/create.tfplan" > "$PLAN_DIR/create.private.json"
```

Usar los accesos existentes, fuera de Git; plan/JSON pueden contener datos sensibles:
permisos 0700/0600. Verificar que el único recurso con acción es el nuevo CT y que
es `create`. Cualquier update, replace, delete o import de un CT existente bloquea el plan. Revisar template,
red, privilegios heredados, capacidad y Notes. No `make deploy-all`, ni plan/apply
sin target para evitar discrepancias heredadas. Un plan mock no autoriza apply.
El TLS legacy del provider es deuda fuera del alcance de esta preparación, no una
certificación de hardening; no se desactiva SSH/TLS para superar bloqueos nuevos.

### Docker sin privilegios y la guarda `keyctl`

Si un alta con `nesting=1,keyctl=1` devuelve HTTP 403, confirmar la guarda
en el nodo PVE y que el VMID sigue disponible. En PVE 8.3, esa operación
requiere la identidad exacta `root@pam`. Una identidad con sufijo de token
queda fuera de la excepción, incluso sin separación de privilegios.
El CT106 legado ya incluye ambas opciones, pero es una plantilla Ubuntu
privilegiada de 50 GiB. Para un alta Debian sin privilegios, mantener las
opciones y recursos declarados del CT candidato.

El propietario autoriza de forma permanente la sesión efímera `root@pam`
para salvar esta guarda en altas Docker previamente aprobadas. La autorización
del mecanismo se acredita aquí. Cada alta conserva su aprobación de CT, IP,
recursos y plan dirigido. No se extiende a CT existentes, sockets, discovery
ni recargas de servicios compartidos.

Reutilizar [new-lxc-root-session.sh](../../scripts/new-lxc-root-session.sh):

```bash
bash scripts/new-lxc-root-session.sh --approved-create \
  "$SERVICE" /ruta/terraform.tfstate /ruta/terraform.tfvars "$PLAN_DIR"
```

El wrapper exige el bundle validado, comprueba el CTID libre, crea la sesión
mediante `PVE::AccessControl` por SSH estricto y valida el plan binario con
TLS verificado. Solo aplica si encuentra un único `create` del CT autorizado
y el recurso conserva `nesting`, `keyctl` y modo sin privilegios.
En bpg/proxmox 0.94.0 se entrega esa sesión por
`PROXMOX_VE_AUTH_TICKET` y `PROXMOX_VE_CSRF_PREVENTION_TOKEN`, según
[la documentación de la versión fijada](https://registry.terraform.io/providers/bpg/proxmox/0.94.0/docs/index).
Mantener ambos valores solo en el proceso que ejecuta Terraform, con trazas
desactivadas. Excluir `PROXMOX_VE_API_TOKEN` de ese entorno y cargar al final un fichero privado `.tfvars.json` con
`{"proxmox_api_token":null,"proxmox_tls_insecure":false}` al generar el plan
del CT concreto. Terraform interpreta `-var='proxmox_api_token=null'`
como la cadena literal `null` para esta variable de tipo string. El resto
de ejecuciones conserva la autenticación habitual. Validar TLS con la CA
del nodo obtenida por SSH estricto y `-var='proxmox_tls_insecure=false'`.

Aplicar únicamente el binario validado para ese CT y verificar el plan
posterior y el bootstrap. Cerrar el proceso que contiene la sesión al terminar.
Si falla el bootstrap después de crear el CT, inspeccionar primero PVE y el
estado Terraform. Conservar el CT y sus discos antes de decidir cómo continuar.

### Recuperación AppArmor en el primer arranque Docker

El propietario autoriza de forma permanente la excepción gestionada para el
primer arranque de un LXC Docker cuyo alta y arranque ya estén aprobados.
El flujo la aplica automáticamente ante el fallo confirmado de runc
`OCI runtime create failed` y `permission denied` en
`net.ipv4.ip_unprivileged_port_start`. Los CT633–635 y CT637 conservan
sus autorizaciones históricas. CT638 es el primer caso del flujo automático.

El [script versionado](../../scripts/knowledge-platform/apparmor-exception.py)
comprueba VMID, hostname, modo sin privilegios, nesting y keyctl. Para el
remedio automático exige que el contenedor fallido esté en estado Created
con el error exacto y que el CT no tenga cargas Docker en ejecución.
Conserva el original en `/var/lib/knowledge-platform-apparmor/<VMID>.before.conf`,
pone `lxc.apparmor.profile: unconfined` solo en ese CT y lo reinicia. El modo
LXC sin privilegios se conserva. El perfil global de PVE y otros CT quedan
fuera de la autorización. Ante otro fallo de Docker, no se modifica AppArmor.

El script de arranque del servicio debe llamar al remedio una sola vez tras
un fallo y repetir el arranque solo si el remedio termina correctamente:

```bash
ssh -o "UserKnownHostsFile=$HOME/.ssh/known_hosts" -o StrictHostKeyChecking=yes -o BatchMode=yes pve \
  "umask 077; python3 - recover-docker $CTID --hostname $SERVICE --container $FAILED_CONTAINER" \
  < scripts/knowledge-platform/apparmor-exception.py
```

CT638 integra este paso en `services/infra-sistenovo-edge/provision/run.sh`.
Una aplicación repetida con respaldo devuelve `no changes` sin reiniciar.
El modo `rollback` elimina la directiva gestionada y reinicia el CT conservando
las demás ediciones. Para un CT sin entrada histórica, pasar también
`--hostname`. Verificar salud por loopback y la prueba funcional del servicio.

## 4. Creación y exporters: autorización necesaria

```sh
# SOLO después de aprobar el plan real exacto anterior:
terraform apply -parallelism=1 "$PLAN_DIR/create.tfplan"
```

El provisioner de creación ejecuta automáticamente el bootstrap SSH siguiente;
Terraform solo continúa tras su PASS. No ejecuta este paso en los CT existentes.
Después, verificar el nuevo CT por API/servidor: identidad, RUNNING, IP, recursos y rootfs.
No reiniciar otros CT/apps. El bootstrap preparado instala únicamente Node Exporter
nativo1.10.2 con SHA256 oficial, productor CPU cgroup textfile y unidades systemd.
Si Docker está declarado, requiere Docker/containerd ya disponibles en la plantilla;
no instala/reconfigura el motor ni las apps. cAdvisor0.60.6 está fijado por digest.
Socket/namespace/cgroup y privilegios se aprueban para este nuevo CT; no se heredan
los permisos históricos del piloto624 ni Journal. Sin Docker no hay cAdvisor,
Docker sockets, contenedor Node ni necesidad de instalar Docker.

Transferir `bundle/monitoring/` exclusivamente al nuevo CT por el acceso aprobado.
Si se usa PVE, empaquetar, copiar porSSH estricto y `pct push` al CT; nunca ejecutar
el instalador enPVE ni en un CT existente diferente. Extraer, por ejemplo, en
`/opt/lxc-bootstrap/`. Después ejecutar DENTRO del CT autorizado:

```sh
python3 /opt/lxc-bootstrap/install-monitoring.py --confirm-new-ct CTID
# Solo Docker y con aprobación explícita del socket exacto:
python3 /opt/lxc-bootstrap/install-monitoring.py \
  --confirm-new-ct CTID --approve-containerd-socket
```

La identidad y memoria deben coincidir. Archivos idénticos no se reescriben; Node
no se reinicia si su configuración coincide. TimerCPU escribe métricas periódicas,
lo cual no es una recreación. cAdvisor Compose usa reconciliación normal, sin rm,
force-recreate ni aplicaciones. Validar la segunda aplicación en el primer ensayo
real: esa idempotencia productiva todavía no se acredita mediante mocks.

## 4.1 SSH Operator Access Gate

El bootstrap D062 prepara el servidor. La aceptación exige además acceso desde la
**máquina de administración designada por el propietario**. Registra su hostname
en el bundle usando `new-lxc.py prepare --operator-station "$OPERATOR_STATION"`
antes del alta. La verificación exige el mismo valor y que coincida con el hostname
local. Usa `--operator-public-key` si la ruta del archivo público difiere en esa
estación. Conserva el bundle privado y pon a disposición de esa
máquina la identidad local correspondiente a `ssh/owner.pub`; no transfieras
claves privadas al CT ni las incluyas en el bundle.

### Preparación de la estación

Una sola vez, el operador revisa su configuración y añade, en ámbito global y
antes de los bloques `Host` y `Match`, un Include con la ruta absoluta elegida:

```sshconfig
Include /ruta/absoluta/lxc-provisioning/*.conf
```

Por defecto el directorio es `~/.ssh/lxc-provisioning`. Para otra ruta usa
`--managed-dir`; para otro cliente configurado usa `--ssh-config`. La automatización
escribe exclusivamente el fragmento del servicio y sus host keys públicas dentro
del Include. El alias es el nombre del inventario. Si ya hay un alias con la
configuración efectiva requerida, se conserva. Debe usar un almacén persistente
dedicado con los mismos pins verificados por D062, sin confianza global, DNS
ni comando alternativo de host keys. La conexión por alias usa ese almacén tal
como lo resuelve OpenSSH. Si falta o no coincide, el operador debe reconciliar
su alias explícitamente. Ante varios bloques explícitos,
una IP, usuario, puerto o identidad incompatible, o una política insegura,
detenerse y resolver el conflicto mediante una revisión del operador. `ssh -G`
interpreta Includes y precedencia. Los patrones que alteren la configuración
efectiva también impiden el PASS.

### Verificación y evidencia

El verificador comprueba CTID, hostname y estado mediante PVE estricto. Compara la
IP declarada con `net0` y con la dirección efectiva de su interfaz en el CT. En
DHCP sin IP fijada exige una dirección global inequívoca en esa interfaz. Verifica
servicio activo, clave autorizada, propietario y permisos D062, política
`sshd -T -C` y host keys públicas obtenidas por consola. Los pins deben coincidir
con los del bundle D062. Comprueba colisiones contra la configuración PVE de los
LXC, incluidos los detenidos, y hace dos conexiones con clave pública y SSH
estricto, una directa y otra por el alias efectivo. Si el bootstrap olvidó la
clave, diagnostica D062 y conserva el CT. La comprobación no instala paquetes ni
cambia `authorized_keys`.

Añade `--ssh-dry-run` al comando de la sección siguiente para probar las lecturas,
la conexión directa y la resolución actual sin registrar el alias ni generar
candidatos. El resultado dry-run queda pendiente de prueba real mediante alias.
Un fallo tras crear el fragmento revierte los archivos creados. La segunda
ejecución conserva los bytes y las fechas de modificación del fragmento y sus
pins. Para revertir una instalación exitosa, usa el directorio de backup que
figura en el recibo:

```sh
python3 scripts/lxc_operator_ssh.py --rollback "$BACKUP_ALIAS"
```

El rollback valida los hashes antes de retirar los archivos gestionados y conserva
los pins que ya existían. Si cambió un archivo desde la instalación, se bloquea
para revisión. Nunca reemplaces un pin ante una host key cambiada sin verificar
la identidad y revisar el cambio explícitamente.

Cada verificación completa toma un bloqueo del bundle y marca un intento nuevo
como IN_PROGRESS antes de retirar los recibos y candidatos anteriores. Un fallo
deja el intento FAILED. Solo tras verificar SSH y exporters, el último paso
publica el marcador PASS con el identificador de intento y los hashes del recibo
y de los candidatos. Una interrupción anterior a ese paso deja la evidencia
inutilizable. El dry-run es diagnóstico de solo lectura y no renueva el PASS.

`verification.json` incorpora `ssh_operator_access` con estación, CTID, hostname,
IP, interfaz de gestión, huella de clave pública, digest de los pins, pruebas
directa y por alias y hora UTC. Conserva el recibo y los candidatos en el bundle
privado original. Activación y actualización de Notes exigen el intento vigente
y un máximo de 15 minutos desde la comprobación SSH. Si caduca, cambia la IP,
la clave, el alias o la configuración, vuelve a ejecutar la verificación completa
desde la estación designada. Si el agente
carece de acceso a la estación, entrega el bundle y deja el alta IN PROGRESS o
BLOCKED hasta recibir evidencia. **DONE, COMPLETE y OPERATIONAL requieren este
gate en PASS**, además de los gates de monitorización, alertas, estabilidad,
idempotencia, inventario y Notes de este procedimiento.

## 5. Verificar exporters y generar candidatos de activación

```sh
python3 scripts/verify-new-lxc.py --bundle "$PLAN_DIR" --node "$PVE_NODE" \
  --pve-host "$PVE_HOST" --operator-station "$OPERATOR_STATION"
```

Ejecuta el SSH Operator Access Gate antes de verificar PVE, cgroup, Node, cAdvisor
y endpoints. La escritura se limita a la estación y al bundle. Rechaza
fixturesTEST-NET. Compara identidad/IP/CPU/RAM conPVE, tiempoCPU frente al cgroup,
MemTotalLXCFS, capacidad y timestamps directos<=15s; no acepta CPU nativa compartida.
Docker exige métricas individuales y namespace init/Docker/cAdvisor coincidente.
Los endpoints deben cumplir HTTP200 y regex funcional declarada cuando exista;
no fabricar disponibilidad desde Docker/Node ni aceptar HTML para un contratoJSON.

Solo tras PASS de SSH y exporters genera `activation/` con `cpu_contract=lxc_cgroup_v1`. Los targets
iniciales carecen de esa etiqueta: YAML preparado no prueba una fuente verificada. **Nunca copies el
campo `cpu_source: cgroup_v2_textfile` del recibo como etiqueta `cpu_contract` del target Prometheus**:
el valor válido de la etiqueta es siempre `lxc_cgroup_v1`. Antes de dar por cerrado el alta (o una
migración), ejecuta `python3 scripts/validate-monitoring-catalogs.py` y `scripts/validate-monitoring.sh`
para comprobar que el servicio verificado está presente en `node-exporter.json`, `cadvisor.json` y
`rules/ct<vmid>-inventory.yml` sin deriva respecto al inventario.
El recibo es puntual; estabilidad/idempotencia/cadena de alertas siguen pendientes.
Ante FAIL no activar discovery; preservar el CT/datos/backups y diagnosticar.

## 6. Integración Prometheus/Blackbox: transacción acotada

El bundle prepara fragmentos, NO los publica automáticamente. Unir targets del
candidato al catálogo cargado correspondiente en los jobs existentes (Node, cAdvisor
si procede y Blackbox), conservando todos los anteriores. Añadir su expected-inventory
como archivo de reglas, con service/ct_id/instance correctos. No reemplazar globalmente
los catálogos usando un generador histórico. Antes de aplicar, tomar baseline vivo,
backupCT/fueraPVE y verificar restauración; exigir diff exclusivamente aditivo.

Módulos Blackbox nuevos: fusionar `blackbox-modules.yml` sin sobrescribir otros,
parser oficial, recarga controlada y prueba del endpoint antes de incluir la sonda.
No añadir scrapes con módulo ausente. Promtool debe validar la configuración completa
y las reglas; después una recarga controlada y consultas de comprobación.

La compatibilidad sin Docker se prepara una vez en IaC mediante
`lxc:cadvisor:required=0`: cAdvisorN/A, Monitoring sigue siendo una comprobación real.
La regla de ausenciaDocker y dashboards tienen ajuste compatible preparado enD061,
**no desplegado en esta sesión**. Su primera aplicación requiere autorización y
backup/rollback coordinado de Prometheus/Grafana antes de activar el primer CT nativo.
Para los17 heredados, ausencia de esa marca conserva el comportamiento requerido.

## 7. Prometheus y Grafana

Consultar `up` del servicio nuevo; CPU LXC válida, MemTotal/Available, raíz,
timestamps, cAdvisor individual siDocker y probe_success de cada endpoint. Uptime
viene del exporterPVE existente porCTID y no necesita un agente nuevo ni listaVMID.

Fleet y Details usan inventario publicado y etiquetas; no editar JSON por cadaCT.
CTID/Service nuevos aparecen cuando se integran targets y expected-inventory.
Verificar una fila, sin duplicados, sin datos de otroCT, CTIDtransmitido entre vistas,
RAM/CPU/disco/unidades reales y UNKNOWN honestos si falta un contrato de aplicación.

## 8. Alertas y aceptación de la nueva fuente

Confirmar reglas aplicables, ausencia de alertas falsas y las severidades actuales.
Sin Docker no debe activarse LxcDockerMetricsMissing por diseño; no silenciar fallos
reales ni crear healthchecks ficticios. Mantener el perfil de observación aprobado
para el CT y detener avance ante anomalías. La integración Exporter→Prometheus→reglas
→Alertmanager→Telegram requiere ensayo/recepción según alcance aprobado para el alta,
no un POST directo ni contadoresAPI como recepción humana. No repetir el rollout17/17.

## 9. Notes, inventario y observación posterior

```sh
python3 scripts/new-lxc.py refresh-docs \
  --bundle "$PLAN_DIR" --receipt "$PLAN_DIR/verification.json"
```

Añade la observación fechada al candidato sin inventar aceptación continua. Copiar
solo la nueva declaración/ficha al repositorio, regenerar Notes y plan dirigido al
mismoCT. Para actualizar Notes de un CT ya creado, exigir que el plan cambie solo
su `description`, sin recursos/tags/apps; conservar el plan y lectura posterior.
Marcar aceptación/estado en `exporter-migration.yml` únicamente después de estabilidad,
segunda aplicación y cadena requeridas. No “DONE” por tener archivos locales.

## SSH automático del nuevo CT (D062)

El provider bpg/proxmox0.94.0 permite `initialization.user_account.keys`, incluso
al clonar. Estos campos son ForceNew. Proxmox sustituye el bloque PVE de claves
heredadas al recibir un conjunto nuevo; por eso el flujo de clones usa por defecto
una fusión aditiva mediante `pct exec`, antes de necesitar SSH en el contenedor.
La opción `lxc_ssh_public_keys` exige `provisioning.ssh.provider_key_set_complete: true`
y el conjunto completo revisado de claves legítimas de la plantilla; no activarla
sobre un CT ya creado ni suministrar solo una clave sin revisar las heredadas.

El controlador comprueba identidad/IP/RUNNING del CT elegido y excluye los ID protegidos del inventario al preparar el bundle. Dentro del CT instala `openssh-server` si falta, genera sus host keys
localmente y añade la clave pública: `/root/.ssh`0700, `authorized_keys`0600,
propietario root. Conserva claves/opciones legítimas y elimina duplicados de la
misma clave con iguales opciones. Si una clave existente tiene restricciones que
impiden el acceso, bloquea el alta en lugar de eliminarlas.

Primero habilita clave pública manteniendo los métodos de contraseña efectivos
existentes. Valida `sshd -t`, recarga/inicia `ssh.service` y comprueba por SSH estricto:
`ssh -o BatchMode=yes -o PreferredAuthentications=publickey root@<IP> true`
(el controlador también fija identidad, host key, puerto22 y prohíbe fallback).
Solo tras ese PASS aplica la política final gestionada:

```text
PermitRootLogin prohibit-password
PasswordAuthentication no
KbdInteractiveAuthentication no
PubkeyAuthentication yes
```

Anteponer un Include exacto al archivo principal garantiza la precedencia global
de `/etc/ssh/sshd_config.d/00-lxc-bootstrap.conf`; no sustituye líneas mediante sed.
El resto de configuración se conserva. Comprueba sintaxis y valores efectivos con
`sshd -T -C` para la conexión root y repite la conexión por clave tras recargar.
Los Match incompatibles bloquean y restauran, no se reescriben indiscriminadamente.
`without-password` es el nombre normalizado equivalente de OpenSSH.

La configuración anterior y el estado quedan en `/var/lib/lxc-ssh-bootstrap/`0700
dentro del CT. Ante fallo de los gates restaura los archivos anteriores, valida y
recarga, conservando la clave añadida. Nunca toca contraseña ni consola Proxmox.
Si falla la propia restauración, detenerse y recuperar por consola; no destruir.
El recibo privado `bundle/ssh/verified.json` solo aparece después del acceso real.
Segunda aplicación DONE comprueba configuración/acceso, sin reescrituras ni recarga.
Docker no interviene en este bootstrap.

**Fallo del provisioner:** Terraform puede dejar el nuevo CT tainted. No repetir
apply automáticamente: un reemplazo destruiría el CT. Inspeccionar por consola/API,
conservarlo y sus datos, corregir la causa y reejecutar únicamente:

```sh
python3 scripts/bootstrap-new-lxc-ssh.py --execute --node pve \
  --config "$PLAN_DIR/ssh/bootstrap.json"
```

Tras PASS, revisar el estado Terraform y retirar la marca tainted exclusivamente
del CT recién creado (`terraform untaint` de su dirección exacta), con autorización
de recuperación y comprobación posterior del plan sin reemplazos. No ejecutar
destroy/recreate para resolver SSH. Una aplicación normal sin cambios no vuelve a
ejecutar el provisioner; la comprobación anterior permite revisar idempotencia.

Fuentes: [provider0.94.0](https://github.com/bpg/terraform-provider-proxmox/blob/v0.94.0/docs/resources/virtual_environment_container.md),
[implementación del provider](https://github.com/bpg/terraform-provider-proxmox/blob/v0.94.0/proxmoxtf/resource/container/container.go),
[gestión de claves Proxmox](https://github.com/proxmox/pve-container/blob/master/src/PVE/LXC/Setup/Base.pm),
[precedencia OpenSSH](https://man.openbsd.org/sshd_config).

## 10. Rollback si falla el alta

Antes de publicar monitorización, conservar backup y catálogos/modelos previos.
Revertir solo los fragmentos del CT nuevo y comprobar targets antiguos, reglas,
Prometheus/AM/Grafana; recarga controlada tras validar. Restaurar el provisioning
previo sin eliminar dashboards ni volumen. Detener solo sus exporters nuevos si
necesario. Conservar CT/volúmenes/apps/datos, imágenes y evidencias; no destroy ni
borrar discos automáticamente. Eliminación o cambio de recursos requiere aprobación
separada y verificación de datos/backups. Sin autorización, dejar el alta BLOCKED y
explicar qué gate falló. RPO/RTO/retención global quedan fuera del alcanceD061.

## 11. Estado de la entrega D061/D062 — histórico

7.4 READY FOR FIRST REAL PROVISIONING TEST: flujo, artifacts, mocks, plan revisable,
Notes/fichas y compatibilidad preparados. Ningún nuevoCT ni servicio desplegado.
Primer ensayo real, acceso/plantilla/cgroups, idempotencia delbootstrap y aceptación
end-to-end siguen pendientes hasta que el propietario autorice un CT concreto.
[Estado y decisiones](../roadmap/CURRENT-STATUS.md).

Referencia primaria: [mocks de Terraform](https://developer.hashicorp.com/terraform/language/tests/mocking).
El mock sustituye al proveedor y no acredita una creación real ni las propiedades
de una plantilla concreta.

## 12. Gate de capacidad observado en D063

Antes de reservar identidad o aplicar, contrastar API PVE con MemAvailable, swap,
presión de memoria y espacio del almacenamiento destino. MemFree o la suma de
límites LXC no bastan para acreditar margen. Un límite de8GiB no reserva RAM física;
no usar sobreasignación para eludir los requisitos del propietario.
[D063](../roadmap/PHASE7-D063-VOICEBOX.md): primer alta detenida por riesgo de
capacidad, sin creación real ni prueba de bootstrap.

## 13. Lecciones del primer alta real D063

[CT627 Voicebox](../roadmap/PHASE7-D063-VOICEBOX.md) creó1recurso sin alterar otros.
Comenzó con recursos reales de plantilla por instrucción del propietario; los
aumentos1080→1536→2048MiB se justificaron con saturación y margenRAM medidos.
Elprovider0.94 reinicia elCT al cambiar memoria; registrar esa interrupción del
servicio nuevo. Descripción/Notes solas no requieren reboot según código yensayo.

- Plantillas antiguas pueden contener hostkeysDSA. El selector ahora conserva los
  archivos y solo confía en tipos admitidos. Fallo deprovisioner no justifica destruir:
  se recuperó bootstrap porconsola, se verificó acceso ydespués se retiró taint solo627.
- La automatizaciónPVE añadeIP como tag ydevuelve orden estable. Solo las nuevas
  altasSSH normalizan esos tags enIaC; las expresiones legadas siguen intactas.
- Servicios nuevos observados necesitan Notes propias y estadoRUNNING enlazado a
  recibo; no mantener «no desplegado» después de una verificación real.
- Adoptar elcatálogo vivo antes de añadir targets: conservar etiquetas reales de los
  anteriores. El diffGit puede reflejar deriva anterior sin modificar targets vivos.
- Contenedores auxiliares sin servidor no deben heredar healthcheckHTTP de una
  imagen de aplicación. No confundir series antiguas con fallo permanente ni cambiar
  umbrales para esconderlas. Esperar/verificar su desaparición antes de aceptación.
- ReglasDockerLAN basadas en conntrack deben distinguir direcciónORIGINAL para
  no bloquear respuestas. Probar desde elcliente real además de loopback.
- BackupsHF contienen enlaces relativos internos. Restaurar con destinos confinados
  y hashes; nunca resolver errores delparser mediante extracción permisiva.
- Imagen exacta archivada ybloqueada porID/hash permite reproducir runtime aun
  cuando elDockerfileupstream conserva rangos de dependencias. No afirmar rebuild
  idéntico sin un lock completo y un ensayo independiente.

D063:16testsprovisioning/15inventarioPASS, segundaaplicación0/0/0, estabilidad600s/21,
web/API/TTS/persistencia/restoreaislado yGrafanadinámicoPASS. Las autorizaciones de
627 no seextienden aotrosCT, exposiciónWAN, pipeline ni fases7.2/7.3.

## Último paso del alta · Prometheus y Grafana

Todo servicio nuevo permanece IN PROGRESS hasta completar este paso; un alta
Terraform correcta por sí sola no acredita visibilidad. El inventario debe
declarar Node Exporter, Docker cuando corresponda y sondas funcionales reales
si existen. Para DHCP, registrar la dirección observada y comprobar que el
scraper llega a esa IP. Confirmar ambos sockets exactos del bundle Docker antes
de empezarlo y restringir TCP 8085 al scraper autorizado.

1. Instalar exporters con los permisos aprobados y ejecutar
   `scripts/verify-new-lxc.py`. Usar `--cadvisor-via-prom` si 8085 está
   restringido a CT610. Conservar su recibo PASS y los candidatos en activation/.
2. Versionar filas en los catálogos existentes y `rules/ct<CTID>-inventory.yml`
   a partir del candidato. Conservar un respaldo externo de los catálogos vivos.
   Instalar el activador revisado en CT610 con los catálogos versionados. Incluir los helpers `activate-monitoring-632-635.py`,
   `lxc_operator_ssh.py` y `lxc_ssh.py` junto al script.

   ```bash
   python3 scripts/activate-lxc-monitoring.py "$PROM_CONFIG" "$PLAN_DIR/verification.json" \
     --ct "$CTID" --docker --prom-host "$PROM_HOST" --prom-script "$PROM_ACTIVATOR"
   ```

   Ejecutar desde la estación designada. `PROM_CONFIG` y `PROM_ACTIVATOR` son
   rutas absolutas en CT610. La activación usa el acceso SSH administrativo
   autorizado y la host key verificada de CT610. El receptor emite un desafío
   nuevo en esa sesión. La estación comprueba de nuevo el intento con el bundle
   bloqueado y responde por la misma sesión. Un recibo archivado o una respuesta
   de otra sesión se rechazan. Este control evita el reuso accidental mediante
   el activador y presupone que los administradores autorizados operan el flujo
   documentado.

   Antes de modificar el catálogo, CT610 compara las filas del CT para Node
   Exporter, cAdvisor y Blackbox con los candidatos verificados. Compara los
   bytes de `rules/ct<CTID>-inventory.yml` con `activation/expected-inventory.yml`.
   Las demás filas y el formato JSON del catálogo pueden diferir. El activador
   aplica únicamente las filas y la regla que ha comprobado.
   Omitir `--docker` para un CT nativo. Completar previamente cualquier módulo
   Blackbox nuevo. El activador valida Prometheus, recarga si cambia el
   catálogo, conserva sus targets anteriores y revierte si falla la aceptación.
3. Ejecutar el cierre automático desde el módulo. `--probes` indica el número
   de sondas publicadas para el servicio, y `--docker` corresponde al inventario.

   ```bash
   python3 scripts/verify-lxc-grafana.py --ct "$CTID" --service "$SERVICE" --docker --probes "$PROBES"
   ```

   Exige Fleet y Details provisionados en Grafana, una entrada de inventario,
   todos los targets previstos UP, capacidad CPU, RAM, cAdvisor individual
   cuando aplica y cada sonda UP a través del datasource real de Grafana.
   Registrar el recibo con la fecha y el plan. Si falla, mantener el alta
   IN PROGRESS y corregir el catálogo antes de declararla operativa.

Caso verificado: [CT637](../roadmap/planes/CT637-MONITORING-PLAN.md).

## 14. Auditoría SSH de flota

Desde la estación designada, con la host key de PVE verificada y una clave pública
local elegida, ejecuta:

```sh
python3 scripts/audit-lxc-ssh.py --node "$PVE_NODE" --pve-host "$PVE_HOST" \
  --public-key "$OPERATOR_PUBLIC_KEY"
```

Añade `--json` para un informe estructurado. El auditor cruza el inventario IaC
con `/cluster/resources`. Consulta el huésped solo para LXC activos del nodo
seleccionado. En un clúster multinodo repite el comando por nodo con su acceso
PVE correspondiente. Un LXC detenido figura como STOPPED y las VM como NOT_LXC.
Los ensayos y QA se identifican por nombre y, donde está declarado, se muestra
el entorno del inventario. Los LXC activos fuera de IaC llevan NOT_MANAGED como
hallazgo adicional. La ausencia de una declaración de entorno aparece como
LEGACY en las entradas gestionadas. La auditoría comprueba una identidad elegida
por ejecución.

El informe distingue, entre otros, KEY_MISSING, SSH_UNAVAILABLE, ALIAS_MISSING,
ALIAS_MISMATCH, ALIAS_CONFLICT, HOST_KEY_MISMATCH, AUTH_FAILED y NOT_VERIFIED.
ORPHAN_ALIAS se limita al Include gestionado. Los aliases personales pueden
apuntar a VM, equipos externos o nombres alternativos. La auditoría solo lee la
configuración, prueba acceso y emite resultados. Los pins temporales se eliminan
al terminar. El código de salida 1 indica hallazgos y el 2 un bloqueo de la
auditoría.

La IP de administración se obtiene de la interfaz de `net0` y se contrasta con
el inventario. Las direcciones de bridges Docker internos no representan CTs ni
son candidatas de gestión por su prefijo. Los CT de ensayo cuentan como LXC reales,
mientras que las VM y hosts externos se enumeran aparte. Los **17** de D061/D062
describen la flota histórica protegida de monitorización. La propuesta del
04/12/2026 anotó **34** LXC registrados en PVE, 32 activos y 2 detenidos, como
observación del propietario pendiente de contraste. Obtén los totales vigentes de
la auditoría y conserva fecha, alcance y fuente de cada conteo.

---

## Incidente 2026-12-09 — credenciales root del host (P0, issue #362)

**Lección principal:** durante el alta de CT640, los fallos de autenticación
fueron resueltos por un agente cambiando la contraseña root del host
(`chpasswd` 19:03:17 y `passwd` 19:04:24), quedando la cuenta bloqueada y la
contraseña original sobrescrita. Está prohibido por la regla 18
(`.clinerules/18-pve-host-credentials.md`): ante un 403/401 en la API PVE se
**detiene y escala**, nunca se mutan credenciales del hipervisor. Detalle
completo en `../roadmap/planes/PVE-ROOT-CREDENTIALS-INCIDENT.md`.

### Por qué falló el flujo aprobado ese día

1. El token `terraform@pve` recibió HTTP 403: *"changing feature flags (except
   nesting) is only allowed for root@pam"* (PVE reserva los feature flags de
   LXC a `root@pam`).
2. El token privsep `root@pam!tf-ct640` recibió el mismo 403.
3. Los tickets root (`PVE::AccessControl::assemble_ticket`) fallaron en el plan
   con *"username must end with '@pve' or '@pam'"*: el provider del módulo no
   define `username`, que el provider bpg exige cuando no hay `api_token`.

### Propuestas de endurecimiento (G-1/G-2 implementadas en #362, pendientes de revisión e integración)

- **G-1**: `username = var.proxmox_username` (default `null`) en el bloque
  `provider "proxmox"` y `proxmox_username = "root@pam"` en el override del
  script de tickets para que el flujo versionado funcione de extremo a extremo
  sin contraseña. Un 401/403 sigue deteniendo el alta sin reintentos y exige
  escalado al propietario.
- **G-2**: `scripts/new-lxc-root-session.sh` captura en memoria (antes del ticket,
  tras el plan y tras el apply) `passwd -S root` y el sha256 de la entrada root de
  `/etc/shadow` (SSH estricto de solo lectura, sin imprimir ni persistir hashes) y
  aborta con código 3 / incidente P0 si falta evidencia o cambia el estado.
- **G-3**: documentar en este runbook el STOP ante 403 (cubierto por la regla 18)
  y eliminar cualquier instrucción que sugiera credenciales root como vía de
  desbloqueo.
- **G-4**: revisar el alcance real del token `terraform@pve`: retirar o
  justificar el `PVEAdmin` propagado en `/` y documentar el rol mínimo.

### Estado de las credenciales tras el incidente (pendiente del propietario)

- ~~Restaurar contraseña root por consola~~ **Completado por el Product Owner el 2026-12-13** (no se vuelve a solicitar).
- Revocar el token `root@pam!tf-ct640` (`pveum user token remove root@pam tf-ct640`).
- Eliminar `~/.local/share/mailerblend-recovery/new-lxc/infra-agent-memory-run/root-token.tfvars.json`.
- Revisar la ACL `PVEAdmin` de `terraform@pve` en `/`.
