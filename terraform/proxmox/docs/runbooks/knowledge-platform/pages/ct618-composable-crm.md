# CT618 · Composable CRM (infra-composable-crm)

| Campo | Valor |
|---|---|
| Estado | EN REVISIÓN |
| VMID / Hostname | `618` / `infra-composable-crm` |
| Propietario | Product Owner (Mailerblend) |
| Audiencia | Operadores, SRE, desarrolladores CRM y agentes autorizados |
| Clasificación | Interno |
| Fuentes y fecha de corte | `inventory/services/infra-composable-crm.yml`, `lxc-notes.json` y diagnóstico vivo de solo lectura vía PVE (`2026-12-13`) |
| Última revisión | 2026-12-13 (Europe/Madrid) |

## 1. Resumen ejecutivo y estado observado

CT618 aloja el **CRM componible** de Mailerblend (UI React/Nginx, API REST y PostgreSQL 16). A diferencia del snapshot histórico del 2026-11-06 (Budibase), la inspección de solo lectura del **2026-12-13** confirma que el servicio activo es **crm-ui-release + crm-api** (Budibase ya no se ejecuta).

- **Recursos:** 2 vCPU, 6144 MiB RAM, 1229 MiB swap, disco `local-lvm:vm-618-disk-0` de 50 GiB.
- **Uso observado (2026-12-13):** 414 MiB de RAM usados (~5,7 GiB disponibles); disco al 33 % (16 GiB usados / 32 GiB libres).
- **Aceptación histórica:** Fase 3 `DONE — Accepted with UAT Waiver` (D-011, 2026-11-02). El ensayo de snapshot/restauración aislada en CT9618 pasó (D-051); la rotación de credenciales sigue su runbook específico.

## 2. Arquitectura y dependencias

| Contenedor observado (2026-12-13) | Función | Publicación / healthcheck |
|---|---|---|
| `crm-ui-release-crm-ui-1` | Interfaz web del CRM (release inmutable por tag) | `192.168.1.118:18089 -> 8080/tcp`; Docker `healthy` |
| `crm-api` | API REST del CRM | `192.168.1.118:18088 -> 8080/tcp`; `wget -qO- http://127.0.0.1:8080/ready`; Docker `healthy` |
| `crm-notifications-crm-notifications-1` | Worker de notificaciones del CRM | Red interna Compose; integra UI/API con correo |
| `supabase-db` | PostgreSQL 16 (`postgres:16-alpine`) | `192.168.1.118:5432 -> 5432/tcp`; Docker `healthy` |
| `node_exporter` / `cadvisor` | Exportadores de monitorización (F4 D041) | `:9100` y `:8085`; `cadvisor` `healthy` |

**Dependencias externas:**
- **Ingreso verificado (`docs/inventory/routing-observed.json`):** el vhost `infra-svc01.mailerblend.com` en Nginx CT109 enruta a `192.168.1.118:18088` (API) y `192.168.1.118:8080`; la UI en `18089` se sirve en la LAN sin vhost público verificado en ese inventario.
- **Identidad:** CT639 `infra-auth` (GoTrue centralizado, Regla 14).
- **Correo saliente:** CT632 `infra-mail` (relay SMTP STARTTLS, Regla 15).

## 3. Despliegue e Infraestructura como Código

- Declaración LXC: `inventory/services/infra-composable-crm.yml`.
- Compose y scripts: `services/infra-composable-crm/compose/` (`crm-api`, `crm-notifications`, `crm-ui`).
- Intervención acotada:
  ```bash
  terraform plan -target=proxmox_virtual_environment_container.svc["infra-composable-crm"]
  terraform apply -parallelism=1 -target=proxmox_virtual_environment_container.svc["infra-composable-crm"]
  ```
- Nunca usar `make deploy-all` ni comandos manuales dentro del contenedor (Regla 08).

## 4. Monitorización y alertas

- Prometheus CT610 scrapea `node_exporter` (9100) y `cadvisor` (8085) cada 30 s (frescura 45 s).
- Contrato CPU LXC corregido en Fase 4 (métricas `lxc_cpu_*` reales; sin CPU física de host).
- Alertas: `Prometheus -> Alertmanager -> Telegram`.

## 5. Seguridad y accesos

- SSH estricto; en esta estación la lectura se realizó vía `pct exec 618` de solo lectura desde el host PVE porque la clave ED25519 directa de `192.168.1.118` no está fijada en `known_hosts` (no se modificó la verificación SSH).
- Regla 18: ningún agente puede modificar credenciales, tokens o ACLs del host PVE.

## 6. Backups, recuperación y rollback

- Runbook de recuperación conservadora: `services/infra-composable-crm/recovery/RECOVERY.md`.
- Rotación de credenciales y restauración: `docs/roadmap/planes/CRM-CT618-ROTATION-RUNBOOK.md` y `CRM-CT618-SNAPSHOT-RESTORE-PLAN.md`.
- Preservar volúmenes de PostgreSQL (`supabase-db`) y configuración `.env` privada; los contenedores históricos `*-held` / `*-pre-*` quedan detenidos y no se reactivan automáticamente.
- Rollback de release: `compose/crm-notifications/release.py` y reversión de Compose al tag/digest anterior verificado.

## 7. Diagrama y evidencias

PlantUML begin: ct618-composable-crm

PlantUML end: ct618-composable-crm

- Fuente editable: `docs/runbooks/knowledge-platform/diagrams/ct618-composable-crm.puml` (renderizada en CT635).
- Evidencia de estado: diagnóstico de solo lectura 2026-12-13 (6 contenedores activos, 5 con healthcheck `healthy`).

## Historial de cambios

| Fecha | Cambio | Autor |
|---|---|---|
| 2026-12-13 | Creación de ficha piloto CT618 (#95) con estado vivo contrastado y diagrama PlantUML. | Kimi |
