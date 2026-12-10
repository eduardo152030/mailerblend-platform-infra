# infra-agent-memory · CT640

Servicio centralizado de memoria de ingenieria persistente para Codex, Kimi y
MCA. Ejecuta `akitaonrails/ai-memory` v3.7.4 en un contenedor Docker sobre
Debian 12, con IP estatica 192.168.1.76/24, 2 vCPU, 2048 MiB RAM y 10 GiB de
disco en local-lvm. Sin proveedor LLM, sin embeddings y sin PostgreSQL.

La autenticacion nativa por agente se materializa tras el despliegue creando
usuarios `agent-codex`, `agent-kimi` y `agent-mca`, cada uno con su propia API
key nativa (`aim_`). Los tokens se entregan fuera de banda a cada estacion de
trabajo; el fichero `auth_token` del repositorio solo contiene el token root
para administracion y healthchecks.

Estado: OPERATIONAL desde 2026-12-09. Acceso HTTPS en https://192.168.1.76:49374,
healthz UP, MCP endpoints activos, backups cifrados en /mnt/infra-agent-memory-backup,
monitorizacion Prometheus publicada en CT610. Integracion Codex BLOCKED_BY_PROVIDER_QUOTA.

Cliente WSL para Kimi y MCA disponible en `bin/memory`; usa el endpoint MCP HTTP
con el CA anclado y una API key nativa por agente. El wrapper valida origen
HTTPS aprobado, rechaza redirecciones, maneja errores JSON-RPC/MCP y comprueba
permisos de credenciales. Ademas, `bin/memory mcp-bridge` expone un puente MCP
stdio para clientes nativos (Kimi, MCA), manteniendo el wrapper WSL como
fallback.

Novedades de la mision nocturna (#332):
- `bin/memory-adapter`: servidor MCP publico que mapea los contratos propuestos
  (`memory.search`, `memory.save_lesson`, `memory.checkpoint`, `memory.resume`,
  `memory.get_rules`, `memory.start_session`, `memory.end_session`, ...) a las herramientas nativas de
  ai-memory y persiste eventos estructurados en `_events/`.
- `clients/kimi-public-adapter-mcp-config.json` y
  `clients/mca-public-adapter-mcp-config.json` para registrar el adapter en
  clientes nativos.
- `hooks/pre-session.sh` y `hooks/post-session.sh`: ganchos de ciclo de vida validados (chequean ids JSON-RPC y errores a nivel de herramienta)
  reales que consumen el adapter y generan paginas de sesion/evento.
- `bin/memory-qc`: control de calidad de memoria (duplicados, obsolescencia,
  provenance) que escribe reportes en `_qc/`.
- Acceso de `agent-mca` desbloqueado y verificado en
  `workspace=platform project=agent-memory-platform`.

Tests: `python3 -m unittest discover -s terraform/proxmox/services/infra-agent-memory/tests`
(79 tests, todos OK con garantias de eventos #359).

Configuracion: los clientes nativos requieren `AI_MEMORY_REPO_ROOT` para evitar
rutas de worktree temporales hardcodeadas; el adapter exige `workspace` y
`project` explicitos o por entorno sin valores por defecto inapropiados.

Ver runbook `docs/runbooks/AGENT-MEMORY-CLIENT.md` y la documentacion de
contratos en `docs/`. Integracion MCP nativa en #332; endurecimiento de
autorizacion en #329 y reduccion de privilegios en #330. Codex
BLOCKED_BY_PROVIDER_QUOTA.

[Plan de implementacion](../../docs/roadmap/planes/AGENT-MEMORY-IMPLEMENTATION.md) ·
[Ficha de inventario](../../docs/inventory/640-LXC-INVENTORY.md) ·
[Runbook de alta](../../docs/runbooks/NEW-LXC-PROVISIONING.md)

- `docs/event-guarantees.md`: garantias de eventos (#359) — atribucion autenticada,
  resolucion determinista de scope, idempotencia, HMAC de integridad, spool de
  entrega y validacion de esquema.
