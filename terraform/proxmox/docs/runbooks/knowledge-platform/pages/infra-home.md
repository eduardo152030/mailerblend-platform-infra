# Inicio · Infraestructura

| Campo | Valor |
|---|---|
| Estado | EN REVISIÓN |
| Propietario | Product Owner (Mailerblend) |
| Audiencia | Operadores, desarrolladores, SRE y agentes de ingeniería autorizados |
| Clasificación | Interno |
| Fuentes y fecha de corte | Repositorio `eduardo152030/mailerblend-platform-infra` (`origin/main`), 2026-12-13 |
| Última revisión | 2026-12-13 (Europe/Madrid) |

## Resumen ejecutivo

Punto de entrada editorial para localizar las fichas técnicas LXC, el inventario generado, los runbooks operativos y las decisiones de gobernanza de la infraestructura Proxmox sin duplicar los procedimientos ejecutables versionados en Git.

## Colecciones del workspace

- **Mailerblend Infrastructure & Operations** — infraestructura Proxmox, servicios compartidos, monitorización y runbooks de plataforma.
- **Sistenovo** — CRM, atribución, conversiones offline y operación comercial de Sistenovo.
- **LinkedIn Stealth Sourcing (LSS)** — sourcing automatizado, workers, n8n y migraciones.
- **Núcleo Tecnológico** — componentes transversales y decisiones de arquitectura.

No se crean nuevas colecciones ni se modifican permisos desde este índice; cada proyecto conserva su colección y aislamiento aprobados.

## Inventario y estado de la flota

- [Inventario global LXC (Markdown)](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/inventory/LXC-INVENTORY.md) — generado por `scripts/generate-lxc-inventory.py`.
- [Inventario declarativo por servicio (`inventory/services/*.yml`)](https://github.com/eduardo152030/mailerblend-platform-infra/tree/main/terraform/proxmox/inventory/services) — fuente IaC de VMID, IP, recursos y monitorización.
- [Notas generadas (`inventory/generated/lxc-notes.json`)](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/inventory/generated/lxc-notes.json) — sincronizadas con Proxmox Notes mediante el flujo LXC.
- [Roadmap y estado actual](https://github.com/eduardo152030/mailerblend-platform-infra/tree/main/terraform/proxmox/docs/roadmap) — fases, decisiones y planes de implementación.

## Runbooks operativos

| Dominio | Runbook | Uso |
|---|---|---|
| Alta LXC | [NEW-LXC-PROVISIONING.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/NEW-LXC-PROVISIONING.md) | Aprovisionamiento declarativo, SSH Operator Access Gate y endurecimiento P0 (#362). |
| Documentación LXC | [LXC-DOCUMENTATION-PROCESS.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/LXC-DOCUMENTATION-PROCESS.md) | Fichas técnicas y sincronización de Notes. |
| Memoria / swap | [LXC-SWAP-INCREASE.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/LXC-SWAP-INCREASE.md) | Ampliación acotada de swap en caliente vía Terraform. |
| Disco Proxmox | [PROXMOX-DISK-HYGIENE.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/PROXMOX-DISK-HYGIENE.md) | Retención segura de releases, caché de Terraform y límites de temporales. |
| Autenticación | [INFRA-AUTH.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/INFRA-AUTH.md) | CT639 `infra-auth` (GoTrue centralizado). |
| Correo SMTP | [INFRA-MAIL.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/INFRA-MAIL.md) | CT632 `infra-mail` (relay SMTP con STARTTLS). |
| QA compartido | [CT637-SHARED-QA.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/CT637-SHARED-QA.md) | Entorno oficial compartido de QA con Mailpit. |
| Notificaciones | [AGENT-NOTIFICATIONS.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/AGENT-NOTIFICATIONS.md) | EVA/Telegram opt-in, identidades y handoffs deterministas. |
| Memoria de agentes | [AGENT-MEMORY-CLIENT.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/AGENT-MEMORY-CLIENT.md) | Integración con CT640 `infra-agent-memory`. |
| Plataforma de conocimiento | [KNOWLEDGE-PLATFORM.md](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/runbooks/KNOWLEDGE-PLATFORM.md) | Outline (CT633), Draw.io (CT634) y PlantUML (CT635). |

## Plantilla y gobernanza

- Usar la plantilla [Plantilla · CT\<VMID\> · \<servicio\>](https://infra-doc.mailerblend.com/doc/plantilla-ctvmid-servicio-NBehjxshGQ) (`cef48e3d-7a4b-42fe-8ebd-834f4caff0bd`) para nuevas fichas técnicas LXC en Outline.
- Ejemplo de ficha técnica de plataforma: [CT637 · Infrastructure Architecture & Dependencies](https://infra-doc.mailerblend.com/doc/205807db-3e0c-4d78-8e24-6cd9b2ddf868).
- Antes de operar en PVE, revisar la Regla 18 y el [incidente P0 del 2026-12-09](https://github.com/eduardo152030/mailerblend-platform-infra/blob/main/terraform/proxmox/docs/roadmap/planes/PVE-ROOT-CREDENTIALS-INCIDENT.md): ningún agente puede cambiar credenciales, tokens o ACLs del hipervisor sin autorización expresa.
- Toda modificación de infraestructura se realiza mediante Terraform, scripts versionados en `scripts/` y PR con revisión independiente.

## Historial de cambios

| Fecha | Cambio | Autor |
|---|---|---|
| 2026-12-13 | Creación del índice editorial de infraestructura (#94). | Kimi (supervisión) |
