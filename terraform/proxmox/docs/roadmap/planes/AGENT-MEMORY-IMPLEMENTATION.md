# AGENT-MEMORY-IMPLEMENTATION — Workstream B/C plan

## Context

- Epic: #309 · Issue de seguimiento upstream: #311 · PR de fase 1A: #310
- Branch: `feat/infra-agent-memory`
- Worktree: `/home/jainer/work/mailerblend-platform-infra-infra-agent-memory`
- Base SHA: `0c018302` (`origin/main` tras #327)
- Head de referencia previa (reconciliación 1A): `cccf83c4` en `test/agent-memory-phase1a`

## Scope

Implementar CT640 (`infra-agent-memory`) como servicio centralizado de memoria
de ingeniería persistente, compartido por Codex, Kimi y MCA, usando
`akitaonrails/ai-memory` v3.7.4 sin proveedor LLM ni embeddings, con autenticación
nativa por agente, persistencia Markdown/Git/SQLite y backup/restore cifrado.

### Incluido

1. Declaración de inventario CT640 con IP 192.168.1.76/24, 2 vCPU, 2048 MiB RAM,
   10 GiB disco, Debian 12 unprivileged LXC.
2. Empaquetado de aplicación: Compose Docker, config.toml, scripts de preflight,
   deploy, backup, restore, health-probe y hardening systemd mínimo del host.
3. Pin de imagen por digest SHA-256 y verificación SHA-256 del binario nativo.
4. Documentación operativa: NOTES.md, ficha 640-LXC-INVENTORY.md y plan de
   implementación.
5. Tests de inventario, sintaxis, configuración y pin de imagen.
6. ADR/propuesta para un checkpoint no terminal compatible con upstream (#311) y
   caso de prueba reproducible aislado.

### Excluido

- Despliegue real en Proxmox (requiere autorización de propietario y plan real
  dirigido).
- Integración final de targets/agents en Prometheus/Grafana; se entregan
  archivos aditivos y runbook, no se publican catálogos vivos.
- Gateway CT639/OIDC; la PO aprobó autenticación nativa por agente para el PoC.
- LLM, embeddings, PostgreSQL.

## Acceptance criteria

- `python3 scripts/generate-lxc-inventory.py --check` pasa sin advertencias.
- `terraform fmt -check` y `terraform validate` pasan.
- `python3 -m unittest tests/inventory/test_agent_memory.py` pasa.
- `python3 -m unittest tests/provisioning/test_agent_memory.py` pasa (skip si no
  hay Docker).
- `python3 -m unittest tests/agent_memory/test_image_pin.py` pasa (verifica
  digest y checksum contra upstream).
- `python3 -m unittest tests/agent_memory/test_config.py` pasa.
- `promtool test rules services/infra-agent-memory/monitoring/alerts.test.yml`
  pasa (si promtool está disponible).
- Ningún secreto, token ni URL con credenciales en archivos versionados.

## Design decisions

- **Runtime**: Docker Compose con imagen publicada `akitaonrails/ai-memory:3.7.4`
  fijada por digest amd64; puerto 49374 en la IP de gestión.
- **Persistencia**: volumen Docker `ai-memory-data` bajo `/data` (wiki/, raw/,
  db/, logs/); backup online con `ai-memory backup` más espejo Git de wiki y
  copia cifrada off-host con `age`.
- **Auth**: token root en secret file (`auth_token`) y, tras el despliegue,
  usuarios/agente + API keys nativas (`agent-codex`, `agent-kimi`, `agent-mca`).
- **Configuración**: `embedding_provider = "none"`, `new_projects_restricted = false`
  para el PoC, `allowed_hosts` restringido a hosts conocidos, sin LLM.
- **Hardening**: contenedor `read_only: true`, `tmpfs` para `/tmp`, usuario sin
  privilegios, systemd drop-in de recursos y reinicio.

## Test plan

1. Generar inventario y verificar que CT640 aparece como `PENDING VERIFICATION`.
2. Validar sintaxis de todos los scripts shell con `sh -n`.
3. Validar Compose con `docker compose config` (si Docker disponible).
4. Verificar digest de imagen Docker y checksum del tarball de release.
5. Verificar que `config.toml.example` carga como TOML y contiene los valores
   aprobados.
6. Ejecutar `promtool test rules` para alertas del servicio.
7. Ejecutar `terraform fmt -check`, `terraform validate` y, cuando sea posible,
   `terraform test` con mocks siguiendo el runbook de altas.

## Next steps after this plan

1. Crear archivos del servicio e inventario.
2. Ejecutar el plan de tests localmente.
3. Abrir PR independiente para revisión de Codex; no auto-merge.
4. Publicar estado en #309 y notificación EVA cuando el PR esté listo.
5. Continuar #311 con ADR y caso reproducible.
