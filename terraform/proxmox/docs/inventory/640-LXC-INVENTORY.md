# CT 640 — infra-agent-memory

Estado: **PENDING VERIFICATION**. Declaracion preparada, no despliegue ni aceptacion.

**Purpose**
Servicio centralizado de memoria de ingenieria persistente para Codex, Kimi y MCA con ai-memory v3.7.4
Deployment: PENDING VERIFICATION — declared only, no live observation.

**Environment**
internal; owner: eduardo152030

**Network**
CT 640; 192.168.1.76/24; gateway 192.168.1.254; DNS 192.168.1.254; bridge vmbr0. Domains: PENDING VERIFICATION

**Applications**
ai-memory (docker): 49374/tcp en IP de gestion 192.168.1.76
All application health: PENDING VERIFICATION

**Dependencies**
Red de gestion 192.168.1.0/24; Acceso Docker en el CT; Backup off-host cifrado (NFS/age)

**Monitoring**
Node Exporter 1.10.2 native systemd; CPU cgroup v2 textfile (native CPU collector disabled), RAM LXCFS/root disk. cAdvisor 0.60.6 planned; exact socket/namespace approval required.
Uptime: existing PVE exporter; dashboards join published inventory. Endpoints: PENDING VERIFICATION
All deployed monitoring/functional status: PENDING VERIFICATION

**Infrastructure as Code**
inventory/services/infra-agent-memory.yml; Terraform resource svc["infra-agent-memory"]; 2 CPU / 2048 MiB / 10 GiB; template local:vztmpl/debian-12-standard_12.12-1_amd64.tar.zst (Debian 12); storage local-lvm.

**Documentation**
services/infra-agent-memory/NOTES.md; docs/inventory/640-LXC-INVENTORY.md; docs/runbooks/NEW-LXC-PROVISIONING.md

**Known Issues**
Primer arranque Docker en LXC sin privilegios puede requerir excepcion AppArmor autorizada (patron CT638).; Integracion Prometheus scrape con bearer token pendiente de publicacion manual en CT610.; Autenticacion por agente (codex/kimi/mca) requiere setup post-deploy con usuarios y API keys nativas.
Backup/recovery: PENDING VERIFICATION: snapshot online con ai-memory backup + espejo Git de wiki + copia cifrada off-host

## Arquitectura y operaciones

Aplicaciones y dependencias corresponden a declaraciones anteriores, no a procesos
observados. Validar plantilla/SO/LXCFS/cgroup, puertos, acceso y contrato funcional
antes de integrar monitorizacion. No aplicar el ejemplo ni usar deploy-all.
Operacion: docs/runbooks/NEW-LXC-PROVISIONING.md. Sin reinicios automaticos de apps.
Rollback de alta: retirar primero discovery del CT nuevo, detener solo sus nuevos
exporters y conservar CT/volumenes/datos para diagnostico; no destroy automatico.
Restauracion/RPO/RTO/retencion: PENDING VERIFICATION; no se afirma backup realizado.
Limitaciones: ejecucion real, permisos/namespaces, origen de metricas y cadena de
alertas requieren primer ensayo autorizado y evidencia fechada.
