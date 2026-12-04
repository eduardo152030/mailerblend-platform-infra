# infra-auth · CT639

Autoridad productiva de identidad CRM y EVA desde #188. GoTrue v2.197.0
y PostgreSQL 16.11 con volumen persistente dedicado. IP estática
192.168.1.75/24, gateway/DNS 192.168.1.254. 2 vCPU, 2048 MiB RAM,
512 MiB de swap y 12 GiB en local-lvm.

CT109 publica el origen CRM existente mediante cinco rutas hacia
CT639:18090. El firewall limita el ingreso a CT109. CT632 proporciona
SMTP autenticado con STARTTLS. La entrega externa queda NOT VERIFIED,
con riesgo aceptado. CT610 recoge Node Exporter, cAdvisor y la sonda
privada de login. Grafana muestra CT639 en Fleet y Details.

[Operación #188](../../docs/roadmap/planes/INFRA-AUTH-188-EXECUTION.md) ·
[Retirada #189](../../docs/roadmap/planes/INFRA-AUTH-189-RETIREMENT.md) ·
[Inventario](../../docs/inventory/639-LXC-INVENTORY.md)
