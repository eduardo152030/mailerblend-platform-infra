# CT614 · ejecución productiva verificada

**Estado:** `CT614_DECOMMISSIONED → PRODUCTION_VERIFIED`. 08/12/2026.

## Gobernanza

- PR #321 `MERGED`: `c9da87b3bc66ebd460620b6be51d0296c30ba043`.
- PR #322 `MERGED`: `f0cdb2e84813ec1913dffc76e982c6c816b48d22`.
- HEAD aprobado: `75a0e59c9273f5b66a7046f5a56409a57b23a8f4`.
- Autorizaciones del Product Owner registradas en issue #320.

## Backup y restauración

- vzdump completo: `/mnt/storage/dump/vzdump-lxc-614-2026_12_08-22_07_33.tar.zst`.
- Copia off-host: `~/.local/share/mailerblend-recovery/ct614/2026-12-08T220733Z/vzdump-lxc-614-2026_12_08-22_07_33.tar.zst`.
- Tamaño: `1621413054` bytes.
- SHA-256 idéntico en PVE y operador: `66e29997750d1be28f9d2a00c0e0ab0bb08a02a8d1e5881eab6acc9ca1ed51da`.
- Integridad zstd: PASS en ambos. `tar/grep` original con pipefail: 141 SIGPIPE;
  lectura completa corregida: 0. CT90614 restaurado detenido, `link_down=1`,
  archivos Compose/healthcheck legibles y montaje deshecho. Retención mínima: 30 días.

## CT109, Prometheus y Grafana

- `/` y `/preview/`: HTTP 410. `/orbit/healthz`: HTTP 200; CT617 y TLS preservados.
- Prometheus Ready, despliegue PASS con 20 archivos de reglas y 16 registros de inventario.
- Targets activos CT614: 0. Alertas activas CT614: 0. Blackbox legacy retirada.
- CT615 y CT617: todos sus targets UP. Blackbox y servicios restantes preservados.
- Grafana: backup SQLite/config con restore-check, dashboards provisionados,
  siete modelos legacy/carpetas/datasources preservados, cero reinicios.

## Terraform

- Plan final: `0 to add, 0 to change, 1 to destroy`, únicamente
  `proxmox_virtual_environment_container.svc["infra-nucleoedge"]`.
- Plan SHA-256: `682068f482b58c061d7066a7886c89676608662031e50fc13ae7b6a5c785ede6`.
- Apply: `0 added, 0 changed, 1 destroyed`; destrucción CT614 en 15 s.
- VMID 614 ausente en Proxmox y en state. Segundo Plan: **No changes**.

La evidencia estructurada está en `evidence/2026-12-08-ct614-production-result.json`.
Issue #320: **CLOSED**. EVA/Telegram: **DELIVERED**, notificación
`46ca5d9e-bcd2-4bfc-a44e-f43b2e10f6c2`, resumen `4443` y documento completo `4444`,
entregado el `2026-12-08T23:05:12.114774+01:00`.
