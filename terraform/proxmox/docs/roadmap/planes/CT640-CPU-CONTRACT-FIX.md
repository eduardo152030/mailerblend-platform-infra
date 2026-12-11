# CT640-CPU-CONTRACT-FIX — Restauración del contrato CPU `lxc_cgroup_v1` en CT640

**Fecha:** 2026-12-11 (Europe/Madrid)
**Issue:** [#386](https://github.com/eduardo152030/mailerblend-platform-infra/issues/386)
**Rama:** `fix/ct640-cpu-contract` · **Worktree:** `/home/jainer/work/mailerblend-platform-infra-ct640-cpu-contract`
**Base SHA:** `919027d60dda6a542a3804f99d0f0e2344d7a4e5` (`origin/main`)
**Ejecutor:** MCA · **Supervisor / revisor:** KIMI_MOONSHOT_AI
**Estado:** CHECKPOINT 1 — causa raíz y plan de implementación (sin cambios en producción)

## 1. Síntoma y evidencia observada (2026-12-11 ~10:05 Europe/Madrid)

- Alerta `LxcCpuTargetMissing` (`WARNING · Target CPU corregido ausente: infra-agent-memory`) en estado
  `firing` desde `2026-12-09T18:40:14Z` (`ct_id="640"`, `instance="192.168.1.76:9100"`).
- Expresión (`services/infra-prom/config/rules/lxc-cpu-targets.yml`):
  `lxc:cpu_inventory:expected unless on (job, instance, service) up{job="node_exporter",cpu_contract="lxc_cgroup_v1"}`.
- En Prometheus (CT610), `up{job="node_exporter",instance="192.168.1.76:9100"} == 1`, pero con la
  etiqueta **`cpu_contract="lxc_cgroup_v2_textfile"`**. Los otros 26 CT usan `cpu_contract="lxc_cgroup_v1"`.
- `http://192.168.1.76:9100/metrics` ya exporta las 6 series del contrato con
  `cpu_source="cgroup_v2",ct_id="640",resource_scope="lxc"` (`capacity_cores=2`,
  `collector_success=1`, timestamp fresco, `usage/user/system_seconds_total`). La ausencia de
  `lxc:cpu_usage:percent` es **ausencia de serie por etiqueta**, no CPU cero.
- Deriva Git↔producción: en vivo existe `/etc/prometheus/rules/ct640-inventory.yml` (grupo
  `provisioned_640`), mientras que en Git `services/infra-prom/config/rules/lxc-cpu-inventory.yml` y
  `services/infra-prom/config/targets/node-exporter.json` **no incluyen CT640**.
- En Git `services/infra-agent-memory/monitoring/scrape.yml` hay un borrador antiguo con
  `insecure_skip_verify: true` (no usado por Blackbox en #380, pero conviene corregirlo).

## 2. Resolución previa y motivo de la nueva ocurrencia

- **#380 (2026-12-10):** resolvió el falso positivo `AgentMemoryDown` publicando el módulo Blackbox
  `http_2xx_infra_agent_memory` con CA anclada. Dejó `LxcCpuTargetMissing` como pendiente explícito
  (`docs/roadmap/planes/CT640-AGENT-MEMORY-INCIDENT.md:147`). No fue una regresión de #380.
- **#278 (CT637):** mismo patrón de contrato `lxc_cgroup_v1` restaurado mediante IaC.
- **Por qué ocurrió en el alta de CT640:** durante el aprovisionamiento de CT640 (incidente P0 #362),
  el target de Node Exporter se añadió manualmente en vivo con
  `cpu_contract="lxc_cgroup_v2_textfile"`, confundiendo el campo `cpu_source` del recibo de
  verificación (`cgroup_v2_textfile`, generado por `scripts/verify-new-lxc.py`) con la etiqueta de
  target Prometheus `cpu_contract` (`lxc_cgroup_v1`, validada por `verify-new-lxc.py:86` y
  `activate-lxc-monitoring.py:154`).
- **Brecha de automatización:** no existe un chequeo de CI/validación que compare el inventario
  `inventory/services/*.yml` (`monitoring.node_exporter: true`) con
  `services/infra-prom/config/targets/node-exporter.json` ni que rechace valores de `cpu_contract`
  desconocidos en los catálogos versionados.

## 3. Cambios propuestos (IaC y validación reutilizable)

1. **Catálogos versionados (`services/infra-prom/config/`):**
   - `targets/node-exporter.json`: incorporar `192.168.1.76:9100` con `job: node_exporter`,
     `service: infra-agent-memory`, `vmid: "640"`, `source: inventory`, `cpu_contract: "lxc_cgroup_v1"`.
   - `targets/cadvisor.json`: verificar/incorporar `192.168.1.76:8085` (en vivo ya está UP).
   - `rules/lxc-cpu-inventory.yml`: incorporar `lxc:cpu_inventory:expected` de CT640 (sustituyendo
     el archivo suelto `ct640-inventory.yml` en CT610 durante el despliegue autorizado).
   - `services/infra-agent-memory/monitoring/scrape.yml`: corregir el borrador inseguro para que no
     sugiera `insecure_skip_verify: true` ni un scrape directo con token root.
2. **Validación reutilizable (no específica de CT640):**
   - Añadir `scripts/validate-monitoring-catalogs.py` que compruebe para todo servicio de
     `inventory/services/*.yml` con `monitoring.node_exporter: true`: presencia en
     `node-exporter.json` con IP:puerto e identidad coincidentes, `cpu_contract == "lxc_cgroup_v1"`
     (rechaza valores ajenos), unicidad y ausencia de fallback físico.
   - Añadir pruebas `promtool test rules` cubriendo target con contrato correcto (sin alerta) y
     target con etiqueta incorrecta/ausente (alerta `LxcCpuTargetMissing` y sin CPU porcentual).
   - Documentar en `docs/runbooks/NEW-LXC-PROVISIONING.md` la validación obligatoria de catálogos
     antes de cerrar un alta o migración.

## 4. Despliegue y reversión (requiere autorización PO posterior a revisión)

- **Validación previa:** `promtool check config` y `promtool test rules`.
- **Despliegue acotado en CT610:** backup de `node-exporter.json`, `cadvisor.json` y reglas; copiar
  catálogos y regla consolidada; retirar `/etc/prometheus/rules/ct640-inventory.yml` en la misma
  transacción para evitar duplicados; `promtool check` + recarga controlada de Prometheus.
- **Verificación:** `up{cpu_contract="lxc_cgroup_v1",instance="192.168.1.76:9100"} == 1`,
  `lxc:cpu_contract:valid{ct_id="640"} == 1`, `lxc:cpu_usage:percent{ct_id="640"}` ≥0 y transición
  natural de `LxcCpuTargetMissing` a `RESOLVED` (≥2 intervalos de evaluación).
- **Rollback:** restaurar backup de `node-exporter.json` / `cadvisor.json` / `lxc-cpu-inventory.yml` y
  `ct640-inventory.yml`, recargar Prometheus y verificar el estado previo; CT640 y `ai-memory` no se
  reinician ni modifican.

## 5. Riesgos

- Duplicado transitorio de `lxc:cpu_inventory:expected` si coexisten ambos archivos de reglas.
- Recarga de Prometheus en CT610: acotada y reversible; no afecta al scrape del resto de CT.

## 6. Checkpoint 2 — Implementación y evidencia de pruebas (2026-12-11)

Ajustes incorporados tras la supervisión del Checkpoint 1 de KIMI_MOONSHOT_AI:

- Se versionó `services/infra-prom/config/rules/ct640-inventory.yml` (grupo `provisioned_640` con
  `lxc:cpu_inventory:expected` y `lxc:cadvisor:required`), siguiendo la convención de `ct639-inventory.yml`
  y sin tocar `lxc-cpu-inventory.yml`.
- `scripts/validate-monitoring-catalogs.py` quedó enganchado en `scripts/validate-monitoring.sh`.
  Valida los 27 targets Node Exporter (`cpu_contract == "lxc_cgroup_v1"`, unicidad, identidad frente
  al inventario), exige presencia en Git de servicios verificados (`ssh.state: verified`, incluido
  `provisioning.ssh.state`) y comprueba las series de inventario en cualquier `*inventory*.yml`
  (compatible con `ia-chat-inventory.yml` y con servicios pendientes como CT636).
- `tests/monitoring/incremental-cpu.test.yml`: añadidos dos casos PromQL (etiqueta errónea
  `lxc_cgroup_v2_textfile` con métricas válidas → alerta y sin CPU porcentual; etiqueta canónica →
  alerta resuelta y 50 % de CPU).

### Resultados de validación local

- `python3 -m unittest tests.monitoring.test_validate_monitoring_catalogs -v` → **4/4 OK**.
- `python3 scripts/validate-monitoring-catalogs.py` → **OK: 27 node-exporter targets validated**.
- `promtool check rules` y `promtool test rules tests/monitoring/{lxc-cpu,incremental-cpu}.test.yml`
  (v3.12.0) → **SUCCESS**.
- `scripts/validate-monitoring.sh` (con `promtool`/`amtool` v3.12.0 y `.env` sintético temporal
  eliminado tras la prueba) → **SUCCESS** (reglas, tests PromQL, Alertmanager y plantillas).
- Suite `tests/monitoring/`: 289 tests (4 nuevos). Los 2 fallos (`test_phase4_coverage`) y errores
  (`test_incremental_monitoring.py::test_ram_compatibility_allows_only_exact_source_guard`,
  `test_crm_recovery`, `test_phase5_routing`) ya existían en `origin/main` sin cambios; ninguno
  afecta a los archivos modificados.

### Despliegue acotado propuesto en CT610 (pendiente de autorización PO)

1. Backup con marca UTC en CT610 de `/etc/prometheus/targets/node-exporter.json`,
   `/etc/prometheus/targets/cadvisor.json` y `/etc/prometheus/rules/ct640-inventory.yml`.
2. Actualizar únicamente `node-exporter.json` y `cadvisor.json` (la regla `ct640-inventory.yml`
   desplegada ya coincide con la versionada; verificar hash antes/después).
3. Validar con `promtool check config` y recargar Prometheus de forma controlada.
4. Esperar ≥3 min (scrape 30 s + `for: 2m`) y comprobar `up{cpu_contract="lxc_cgroup_v1",instance="192.168.1.76:9100"} == 1`,
   `lxc:cpu_contract:valid{ct_id="640"} == 1`, `lxc:cpu_usage:percent{ct_id="640"}` ≥0 y
   `LxcCpuTargetMissing` en `RESOLVED` de forma natural (más notificación Telegram RESOLVED si aplica).
5. **Rollback:** restaurar los dos archivos JSON desde el backup y recargar Prometheus; sin tocar CT640.
