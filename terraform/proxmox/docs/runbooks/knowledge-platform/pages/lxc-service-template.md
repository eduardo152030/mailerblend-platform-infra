# Plantilla · CT\<VMID\> · \<servicio\>

| Campo | Valor |
|---|---|
| Estado | BORRADOR |
| VMID / Hostname | `<vmid>` / `infra-<servicio>` |
| Propietario | [Product Owner / equipo responsable] |
| Audiencia | Operadores, SRE, desarrolladores y agentes autorizados |
| Clasificación | Interno |
| Fuentes y fecha de corte | `inventory/services/<servicio>.yml` + diagnóstico de solo lectura fechado |
| Última revisión | [AAAA-MM-DD Europe/Madrid] |

## 1. Resumen ejecutivo y propósito

[Qué función cumple el contenedor, qué aplicaciones aloja y por qué existe. Distinguir hechos verificados, estado observado en ejecución y propuestas.]

## 2. Arquitectura y dependencias

| Componente | Versión / imagen | Puerto | Persistencia / volumen | Dependencia |
|---|---|---|---|---|
| [Servicio principal] | [versión/digest] | [TCP/UDP] | [volumen/ruta] | [PostgreSQL, Redis, SMTP, Auth, APIs externas] |
| Node Exporter | [versión] | 9100 | Sin estado | Prometheus CT610 |
| cAdvisor (si aplica) | [versión/digest] | 8085 | Socket containerd/Docker aprobado | Prometheus CT610 |

- **Red:** IP `[IPv4/24]`, bridge `vmbr0`, gateway, firewall de interfaz y proxy inverso (CT109 si aplica).
- **Recursos PVE:** vCPU, RAM MiB, swap MiB, disco `local-lvm`, modo `unprivileged` y features (`nesting`, `keyctl`).
- **Identidad y correo:** integración con CT639 `infra-auth` y CT632 `infra-mail` cuando aplique (Reglas 14 y 15).

## 3. Despliegue e Infraestructura como Código

- Declaración: `inventory/services/<servicio>.yml` y `terraform/proxmox/main.tf`.
- Runtime versionado: `services/<servicio>/` (Docker Compose, configuración y scripts).
- Comando acotado autorizado:
  ```bash
  terraform plan -target=proxmox_virtual_environment_container.svc["<servicio>"]
  terraform apply -parallelism=1 -target=proxmox_virtual_environment_container.svc["<servicio>"]
  ```
- Verificación de idempotencia: una segunda aplicación sin cambios debe informar `No changes`.

## 4. Monitorización y alertas

- **Scrapes:** `node_exporter` (9100), `cadvisor` (8085) y sondas Blackbox (`http_2xx`, `/healthz`) integrados en CT610 Prometheus.
- **Contrato CPU LXC:** métricas reales `lxc_cpu_*` desde textfile/cgroup; `collector.cpu` desactivado y RAM desde LXCFS (contrato piloto CT624; no reintroducir CPU física de `/host/proc/stat`).
- **Frescura y alertas:** scrape 30 s / frescura Prometheus 45 s; reglas `Lxc*` y notificación Alertmanager → Telegram. Registrar FIRING/RESOLVED cuando aplique.

## 5. Seguridad y accesos

- Acceso SSH estricto (`StrictHostKeyChecking=yes`, `UserKnownHostsFile=$HOME/.ssh/known_hosts`, `BatchMode=yes`).
- **IaC-only (Regla 08):** prohibido `pct shell`, `docker exec` o `systemctl restart` manuales en producción.
- **Host PVE (Regla 18):** prohibido crear, modificar o restablecer credenciales, tokens o ACLs del hipervisor sin autorización expresa del propietario.

## 6. Backups, recuperación y rollback

- **Backups:** [mecanismo, frecuencia, cifrado y última verificación de restauración].
- **Datos persistentes a proteger:** [volúmenes/bases que nunca se borran con `down -v` ni prune].
- **Disparadores de rollback:** [pérdida de healthcheck, error de autenticación, degradación de recursos o fallo de integridad].
- **Procedimiento de reversión:** [restaurar Compose/config anterior desde Git/backup, reaplicar recurso acotado y comprobar salud previa].
- **Responsable de ejecución y aprobación:** [nombre/rol].

## 7. Runbooks, diagramas y evidencias

- Runbook específico: [enlace]
- Diagrama PlantUML/Draw.io: [UUID / enlace con fuente editable]
- Evidencia de despliegue/aceptación: [PR, SHA, fecha y resultado PASS/FAIL]

## Historial de cambios

| Fecha | Revisión/PR | Cambio | Autor | Revisor |
|---|---|---|---|---|
| [AAAA-MM-DD] | [PR] | [Creación/actualización] | [autor] | [revisor] |
