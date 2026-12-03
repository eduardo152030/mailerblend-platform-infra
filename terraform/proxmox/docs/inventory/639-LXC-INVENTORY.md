# CT 639 — infra-auth

Estado: **PENDING VERIFICATION**. Declaración preparada, no despliegue ni aceptación.

**Purpose**
GoTrue y PostgreSQL de identidad aislados del CRM
Deployment: RUNNING observed 2026-12-03T19:03:59.958530+00:00; stability/acceptance PENDING VERIFICATION.

**Environment**
internal; owner: eduardo152030

**Network**
CT 639; 192.168.1.75/24; gateway 192.168.1.254; DNS 192.168.1.254; bridge vmbr0. Domains: PENDING VERIFICATION

**Applications**
GoTrue (docker): 9999/tcp solo en red interna Docker; PostgreSQL 16.11 (docker): 5432/tcp solo en red interna Docker
All application health: PENDING VERIFICATION

**Dependencies**
Repositorio externo de backup cifrado pendiente de asignación

**Monitoring**
Node Exporter 1.10.2 native systemd; CPU cgroup v2 textfile (native CPU collector disabled), RAM LXCFS/root disk. cAdvisor 0.60.6 planned; exact socket/namespace approval required.
Uptime: existing PVE exporter; dashboards join published inventory. Endpoints: PENDING VERIFICATION
All deployed monitoring/functional status: PENDING VERIFICATION

**Infrastructure as Code**
inventory/services/infra-auth.yml; Terraform resource svc["infra-auth"]; 2 CPU / 2048 MiB / 12 GiB; template local:vztmpl/debian-12-standard_12.12-1_amd64.tar.zst (Debian 12); storage local-lvm.

**Documentation**
docs/inventory/639-LXC-INVENTORY.md; docs/runbooks/NEW-LXC-PROVISIONING.md

**Known Issues**
Sin alta ni conexión a tráfico CRM; IP DHCP y exportadores pendientes de validación.
Backup/recovery: DEFERRED #250: pgBackRest externo y PITR operativos; perfil inicial con volumen local

**Observed (read-only gate)**
CPU source: cgroup_v2_textfile; uptime 79s; allocation verified against PVE. Point-in-time observation, not business UAT or continuous acceptance.

## Arquitectura y operaciones

Aplicaciones y dependencias corresponden a declaraciones anteriores, no a procesos
observados. Validar plantilla/SO/LXCFS/cgroup, puertos, acceso y contrato funcional
antes de integrar monitorización. No aplicar el ejemplo ni usar deploy-all.
Operación: docs/runbooks/NEW-LXC-PROVISIONING.md. Sin reinicios automáticos de apps.
Rollback de alta: retirar primero discovery del CT nuevo, detener solo sus nuevos
exporters y conservar CT/volúmenes/datos para diagnóstico; no destroy automático.
Restauración/RPO/RTO/retención: PENDING VERIFICATION; no se afirma backup realizado.
Limitaciones: ejecución real, permisos/namespaces, origen de métricas y cadena de
alertas requieren primer ensayo autorizado y evidencia fechada.
