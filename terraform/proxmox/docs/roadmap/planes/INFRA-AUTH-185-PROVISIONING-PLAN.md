# Fase 7 · Aprovisionamiento aislado de infra-auth (#185)

**Decisión posterior del propietario, 3 de diciembre de 2026.**
El alta aislada de CT639 usa persistencia local y DHCP. NFS/S3,
backup externo y PITR operativo se difieren a #250. La evidencia
de preparación anterior sigue disponible. El RTO/RPO operativo
queda sin verificar y el corte #188 requiere estrategia de recuperación
y rollback aprobada. [Alcance de ejecución vigente](INFRA-AUTH-639-ISOLATED-EXECUTION.md).

[PR #248](https://github.com/eduardo152030/mailerblend-platform-infra/pull/248) · [Issue #185](https://github.com/eduardo152030/mailerblend-platform-infra/issues/185).
Rama `feat/infra-auth-185`, worktree `/tmp/infra-auth-185`. SHA inicial
`d04a98b3304b53396c7d0416f9458f921d12565b`. [ADR-INFRA-AUTH-001](INFRA-AUTH-ADR-PROPOSAL.md).
#186 aceptado e integrado en #247, con 76 comprobaciones sintéticas. La
autorización cubre implementación, plan y ensayos. Apply y ejecución
permanente requieren aceptación del SHA y plan.

3 de diciembre de 2026 (Europe/Madrid). PVE devuelve 639 disponible
por consulta explícita, sin huésped ni fichero 639.conf en el clúster,
y el inventario carece de ese VMID. Nombre no resuelto desde PVE.
Propuesta DHCP en vmbr0, MAC administrada `02:4D:42:00:06:39`, conforme
al patrón de CT635. IP concreta pendiente de cotejar concesión y
reservas de la autoridad DHCP antes de activar accesos. No reservar
ni crear DNS. Dirección estática y ruta CT109 quedan fuera del alta.

PVE: 4 CPU, 31.979 MiB RAM y 22.574 MiB disponibles, 9.582 MiB de swap
libres; 33 huéspedes con 65 vCPU y 120.944 MiB máximos agregados. Son
límites configurados, la carga es sobreasignada. local-lvm 68,94 % datos
y 2,82 % metadatos, 130.303.071 KiB disponibles. Plantilla Debian 12
verificada. Propuesta 2 vCPU/2048 MiB RAM/512 MiB swap/12 GiB. La
evidencia #186 cabe con margen en RAM y disco, pero la prueba no
representa picos PVE, retención WAL ni espacio necesario bajo fallo
de archivado. Revalidar PSI, carga, thin-pool, WAL y backups antes de
apply y arranque. Una sola raíz de 12 GiB contiene Docker y volumen PG;
cifrado y retención del repositorio viven fuera del CT.

Controles: plan acotado y sin cambios ajenos, red privada y sin
publicación, recuperación PITR sintética, checks de monitorización,
revisión reforzada y aceptación explícita. El repositorio externo
independiente y su montaje deben acreditarse antes de arrancar la
instancia permanente. Rollback de alta: detener el servicio nuevo,
preservar volumen y copias, y solicitar acción específica antes de
destruir CT o revertir firewall. Sin tráfico ni datos productivos.

Terraform 1.14.3 y bpg/proxmox 0.94.0 validaron el módulo con TLS
seguro y estado local copiado en staging privado. Plan guardado con
refresh habilitado y `-target` para el CT nuevo: **1 create, 0 update,
0 delete**. Se validó en paralelo la ausencia de CT639 usando API PVE.
SHA256 del plan `97bdaba36f36a1ab1cf5d02e6962b2dc6fcc335349938aef3a242af9184ad484`.
El plan no incluye el bind NFS sin origen aprobado. No aplicarlo hasta
revalidar el plan, concesión DHCP, repositorio, ACL y permisos PVE.

Revalidación de solo lectura: cero colisiones de MAC en configuraciones
LXC/VM. PSI de memoria avg10 some/full 0,12/0,04. PVE solo lista dir
y lvmthin; no se identificó un NFS independiente preconfigurado. El
servidor/export y mapeo de UID siguen pendientes para el bind definitivo.
