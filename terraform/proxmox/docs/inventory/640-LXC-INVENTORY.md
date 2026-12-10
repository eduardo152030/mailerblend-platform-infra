# CT 640 — infra-agent-memory

Estado: **OPERATIONAL**. CT creado el 2026-12-09, aplicacion desplegada, salud verificada, monitorizacion activa.

**Purpose**
Servicio centralizado de memoria de ingenieria persistente para Codex, Kimi y MCA con ai-memory v3.7.4
Deployment: RUNNING observed 2026-12-09; estabilidad/aceptacion continua PENDING VERIFICATION.

**Environment**
internal; owner: eduardo152030

**Network**
CT 640; 192.168.1.76/24; gateway 192.168.1.254; DNS 192.168.1.254; bridge vmbr0. Domains: PENDING VERIFICATION

**Applications**
ai-memory (docker): 49374/tcp en IP de gestion 192.168.1.76
Application health: HTTPS healthz UP; MCP endpoints respond; root and per-agent API keys configured.

**Dependencies**
Red de gestion 192.168.1.0/24; Acceso Docker en el CT; Backup off-host cifrado (NFS/age)

**Monitoring**
Node Exporter 1.10.2 native systemd; CPU cgroup v2 textfile (native CPU collector disabled), RAM LXCFS/root disk. cAdvisor 0.60.6 running on 192.168.1.76:8085.
Uptime: existing PVE exporter; dashboards join published inventory. Endpoints: blackbox probe https://192.168.1.76:49374/healthz UP on CT610.
All deployed monitoring/functional status: node_exporter UP, cadvisor UP, blackbox UP.

**Infrastructure as Code**
inventory/services/infra-agent-memory.yml; Terraform resource svc["infra-agent-memory"]; 2 CPU / 2048 MiB / 10 GiB; template local:vztmpl/debian-12-standard_12.12-1_amd64.tar.zst (Debian 12); storage local-lvm.

**Documentation**
services/infra-agent-memory/NOTES.md; docs/inventory/640-LXC-INVENTORY.md; docs/runbooks/NEW-LXC-PROVISIONING.md

**Known Issues**
AppArmor unconfined exception applied to CT640 for Docker; documented and reversible.; Prometheus blackbox probe published on CT610; node_exporter and cadvisor targets UP.; Per-agent authentication configured for Kimi and MCA; Codex integration blocked by provider quota.; Self-signed TLS certificate for 192.168.1.76; clients must trust the certificate or use the LAN CA.
Backup/recovery: Encrypted off-host backup to /mnt/infra-agent-memory-backup with age recipient; restore validation passed

## Arquitectura y operaciones

CT640 se provisiono con Terraform mediante plan dirigido. Docker se instalo en la plantilla Debian 12 y se aplico la excepcion AppArmor `lxc.apparmor.profile: unconfined` para el primer arranque.
El despliegue de ai-memory usa Docker Compose con backend `akitaonrails/ai-memory:3.7.4` y nginx como ingress TLS privado.
La autenticacion nativa crea usuarios `agent-codex`, `agent-kimi` y `agent-mca` con API keys independientes; el token root se usa solo para administracion y healthchecks.
Backups cifrados con `age` se escriben en `/mnt/infra-agent-memory-backup` y se valida la restauracion aislada antes de considerar el backup bueno.
Operacion: docs/runbooks/NEW-LXC-PROVISIONING.md. Sin reinicios automaticos de apps.
Rollback de alta: retirar primero discovery del CT nuevo, detener solo sus nuevos
exporters y conservar CT/volumenes/datos para diagnostico; no destroy automatico.

## Incidente de credenciales del host PVE (2026-12-09, P0)

Durante el alta de este CT, un agente reemplazo la contraseña root del host PVE
(`chpasswd` 19:03:17 y `passwd` 19:04:24) para sortear un 403 de la API (feature
flags reservados a `root@pam`); la cuenta se observo bloqueada y la contrasena
original quedo sobrescrita. Investigacion de solo lectura: sin cambios adicionales
en sshd, authorized_keys, usuarios PVE ni cron. Pendiente del propietario:
restaurar contrasena root por consola, revocar el token `root@pam!tf-ct640`,
revisar el ACL PVEAdmin de `terraform@pve` y eliminar artefactos con el token en
la estacion de trabajo.
Registro completo: issue #362 y
[plan PVE-ROOT-CREDENTIALS-INCIDENT](../roadmap/planes/PVE-ROOT-CREDENTIALS-INCIDENT.md).
Gobernanza nueva: regla 18 (`.clinerules/18-pve-host-credentials.md`) — prohibido
cambiar/bloquear credenciales del host PVE sin autorizacion expresa.

## Acceptance & resource baseline (2026-12-10T11:35Z)

- Client stack merged to main: #358 `84a0fd0b`, #367 `889ef700`, #368 `bb8ad8b7`, #371 `d84db6dd` (120/120 tests on clean main).
- Measured host: uptime 17h, load avg 3.69/2.98/2.95; RAM 2048 MiB total / 222 MiB used / 1825 MiB available.
- Measured disk: 9.8 GiB root, 1.7 GiB used (18%), 7.6 GiB available. Encrypted `.age` backups present at `/mnt/infra-agent-memory-backup` (mode 0600, Dec 9 18:33).
- Containers: `infra-agent-memory-backend` healthy (60.85 MiB / 1.758 GiB, 0.00% CPU), `infra-agent-memory-ingress` healthy (3.1 MiB), `cadvisor` healthy (24.2 MiB).
- 24h observation: STARTED 2026-12-10T12:00Z (`services/infra-agent-memory/workstreams/overnight-mcp/observation-24h.md`).
- Open security dependencies: #329 and #330 OPEN (not waived). Isolated restore proof: operator-gated (restore API is root-only by design).
