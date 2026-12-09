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
fallback. Ver runbook `docs/runbooks/AGENT-MEMORY-CLIENT.md` y la nueva
documentacion de contratos en `docs/`.
Integracion MCP nativa cliente en progreso en #332; endurecimiento de autorizacion
en #329 y reduccion de privilegios en #330. Codex BLOCKED_BY_PROVIDER_QUOTA.

[Plan de implementacion](../../docs/roadmap/planes/AGENT-MEMORY-IMPLEMENTATION.md) ·
[Ficha de inventario](../../docs/inventory/640-LXC-INVENTORY.md) ·
[Runbook de alta](../../docs/runbooks/NEW-LXC-PROVISIONING.md)
