# infra-auth · CT639

Instancia aislada de GoTrue v2.197.0 y PostgreSQL 16.11 con volumen persistente
local. DHCP observado: 192.168.1.75/24. Asignación: 2 vCPU, 2048 MiB RAM,
512 MiB de swap y 12 GiB en local-lvm.

El 3 de diciembre de 2026 se comprobaron login sintético, rotación del refresh,
revocación y persistencia tras reiniciar. El verificador estándar confirmó CPU
cgroup y Node Exporter. CT610 recoge Node Exporter y cAdvisor y presenta el CT
en Grafana Fleet y Details. La aceptación se sigue en #185.

[ADR](../../docs/roadmap/planes/INFRA-AUTH-ADR-PROPOSAL.md) ·
[Plan #185](../../docs/roadmap/planes/INFRA-AUTH-185-PROVISIONING-PLAN.md) ·
[Inventario](../../docs/inventory/639-LXC-INVENTORY.md)
