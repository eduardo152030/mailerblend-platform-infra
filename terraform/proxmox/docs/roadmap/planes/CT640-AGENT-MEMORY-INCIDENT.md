# CT640 Agent Memory Incident — Monitoring Integration Plan

**Status:** DONE (incidencia resuelta, PR #381 fusionado en `671b7d8b`, aceptacion del Product Owner confirmada el 2026-12-10)
**Issue:** [#380](https://github.com/eduardo152030/mailerblend-platform-infra/issues/380) · **PR:** [#381](https://github.com/eduardo152030/mailerblend-platform-infra/pull/381)
**Branch:** `ops/ct640-agent-memory`
**Base SHA:** `9fbfa6e49f1199c178f77e4a82ef9876b7342d1f`
**Worktree:** `/home/jainer/work/mailerblend-platform-infra-ct640-agent-memory`
**Supervisor:** KIMI_MOONSHOT_AI · **Ejecutor:** MCA (`qwen4-35b-a3b-ud-iq4_xs`)
**Notificaciones Telegram:** solicitadas por el propietario (`TASK_COMPLETED` / `TASK_FAILED` / `TASK_BLOCKED`, informe completo en español, agente `mac-ai`, idempotente).

---

## Scope

Integrate blackbox monitoring for CT640 (`infra-agent-memory`) service using its internal CA certificate, add Prometheus alert rules, and update the blackbox catalog. **No deployment in this phase** — local edits and tests only.

### In scope:
- Copy public CA certificate to blackbox config directory
- Mount certificate in docker-compose.yml
- Add `http_2xx_infra_agent_memory` module to blackbox.yml with CA validation
- Update blackbox.json targets catalog with CT640 entry
- Create `ct640-alerts.yml` Prometheus rule file
- Document relationship between existing alerts.yml and new ct640-alerts.yml
- Add unit test for CT640 monitoring configuration
- Update validate-blackbox-targets.py to accept new module
- Update test_blackbox_catalog.py counts and coverage

### Out of scope:
- Deployment to production (CT616 blackbox, CT610 Prometheus)
- Changes to CT640 infrastructure
- Backup/restore operations
- Alertmanager configuration changes

---

## Root cause

CT640 (`infra-agent-memory`) was deployed on 2026-12-09 with a self-signed TLS certificate (`CN=infra-agent-memory`, SAN `IP:192.168.1.76`) on nginx (`https://192.168.1.76:49374`). The Prometheus Blackbox target `infra-agent-memory-healthz` (added out-of-band on CT610) used the shared `http_2xx` module on CT616, which enforces `insecure_skip_verify: false` without a trusted CA file for that self-signed certificate. Consequently, the TLS handshake/verification failed (`probe_success 0`, `probe_http_status_code 0`) and `AgentMemoryDown` fired at `2026-12-09T18:50:12Z`, even though the backend was `healthy` (`Restarts=0`, `OOM=false`) and native HTTPS `/healthz` returned `200 {"status":"ok"}`.

Supervisor review rejected disabling TLS verification (`insecure_skip_verify: true`), silencing/commenting the alert, or rotating CT640's certificate onto the mail CA. The fix pins the public certificate in a dedicated Blackbox module while keeping strict verification enabled, and reconciles the out-of-band CT610/CT616 configuration into Git without dropping any existing alert (`AgentMemoryDown`, `AgentMemoryContainerAbsent`, `AgentMemoryDataDirFilling`).

---

## Evidence of verified backup

Before this work, a pre-change backup was created and verified:
- **Backup file:** `ai-memory-20261209-183344.tar.gz.age` (47873 bytes)
- **Location:** CT640 encrypted backup storage
- **Verification:** SHA256 checksum OK, wiki-mirror also verified
- **Note:** Backup timer absence documented as preventive recommendation

The `backup.sh` script failed with EXIT 1 during this session (7 attempts), likely due to missing `INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT` environment variable or preflight check failure. **Do not execute backup.sh again** until the configuration issue is resolved.

Temporary files `/tmp/backup-out.txt` and `/tmp/backup-err.txt` were cleaned from CT640 after verification.

---

## Acceptance criteria

1. ✅ CA certificate copied to `services/infra-blackbox/config/certs/infra-agent-memory.crt`
2. ✅ Certificate mounted in docker-compose.yml as read-only volume
3. ✅ `http_2xx_infra_agent_memory` module added to blackbox.yml with:
   - `follow_redirects: false`
   - `insecure_skip_verify: false`
   - `ca_file: /etc/blackbox/certs/infra-agent-memory.crt`
   - `valid_status_codes: [200]`
   - Body regexp validation for `"status"\s*:\s*"ok"`
4. ✅ CT640 entry added to blackbox.json with correct labels and target URL
5. ✅ `ct640-alerts.yml` created with `AgentMemoryDown` alert using `probe_success` metric
6. ✅ Relationship documented between existing alerts.yml and new ct640-alerts.yml
7. ✅ Unit test validates all configuration changes
8. ✅ validate-blackbox-targets.py updated to accept new module
9. ✅ test_blackbox_catalog.py counts updated (14 → 15) and coverage preserved
10. ✅ All tests pass locally
11. ✅ `git diff --check` shows no whitespace errors

---

## Testing

### Required tests:
```bash
python3 -m unittest tests/monitoring/test_ct640_memory_monitoring.py
python3 -m unittest tests/monitoring/test_blackbox_catalog.py
python3 scripts/validate-blackbox-targets.py
git diff --check
```

### Expected results (verificado):
- 12/12 tests OK (`test_blackbox_catalog` 7 + `test_ct640_memory_monitoring` 5)
- Catalog validation succeeds with 18 requests (15 base + 3 journal)
- No whitespace errors in diff (`git diff --check` limpio)

---

## Deployment (Phase 3 — acotado a CT616 y CT610; CT640 intacto)

**Prerequisites:**
- Verified encrypted backup on CT640 (`ai-memory-20261209-183344.tar.gz.age`, SHA256 OK). Note: `backup.sh` currently exits 1 without configured `INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT` in the non-interactive environment; the fix does not touch CT640 data or containers.
- Diff live vs repo verified: only the new module, the `module:` field of the CT640 target, and the trailing newline differ. The live `ct640-alerts.yml` (3 alerts) is preserved verbatim.

**Deployment steps (strict SSH, `pct exec` via `pve`):**
1. **CT616 (Blackbox exporter):**
   - Backup `/opt/infra-blackbox/config/blackbox.yml` and `docker-compose.yml` to `/opt/infra-blackbox/.rollback/<ts>/`.
   - Install `config/certs/infra-agent-memory.crt` (`0644`), updated `config/blackbox.yml`, and `docker-compose.yml`.
   - Validate config inside the container binary before recreating: `blackbox_exporter --config.file=... --config.check`.
   - Recreate only the `infra-blackbox` container (`docker compose up -d --no-deps blackbox-exporter`) so the new read-only cert mount is attached (a `SIGHUP` alone cannot add a volume mount). Expected probe gap: ~2 s.
   - Verify `/probe?target=https://192.168.1.76:49374/healthz&module=http_2xx_infra_agent_memory` returns `probe_success 1` and `probe_http_status_code 200`.

2. **CT610 (Prometheus):**
   - Backup `/opt/infra-prom/config/targets/blackbox.json` and `config/rules/ct640-alerts.yml` to `/opt/infra-prom/.rollback/<ts>/`.
   - Update `blackbox.json` (`module: http_2xx_infra_agent_memory`) and `ct640-alerts.yml` (identical to live).
   - Validate rules with `promtool check rules` inside the Prometheus container and send `SIGHUP` (`docker kill --signal=SIGHUP prometheus`); `file_sd_configs` also refreshes the target automatically.
   - Confirm `probe_success{probe_id="infra-agent-memory-healthz"} == 1` and `AgentMemoryDown` transitions to `inactive` (RESOLVED) naturally, without silencing.

---

## Rollback

**Triggers:** Blackbox container fails to start, other Blackbox probes regress (`probe_success` drops for any other target), or Prometheus fails to scrape.

1. **CT616 rollback:** restore `blackbox.yml` and `docker-compose.yml` from `/opt/infra-blackbox/.rollback/<ts>/`, run `docker compose up -d --no-deps blackbox-exporter`, verify all other `probe_success{job="blackbox"}` return to 1.
2. **CT610 rollback:** restore `blackbox.json` from `/opt/infra-prom/.rollback/<ts>/` (`ct640-alerts.yml` is unchanged) and send `SIGHUP` if needed.
3. CT640 is never modified by this rollout.

---

## Files modified

- `services/infra-blackbox/config/certs/infra-agent-memory.crt` (new)
- `services/infra-blackbox/compose/docker-compose.yml`
- `services/infra-blackbox/config/blackbox.yml`
- `services/infra-prom/config/targets/blackbox.json`
- `services/infra-prom/config/rules/ct640-alerts.yml` (new)
- `services/infra-agent-memory/monitoring/alerts.yml` (documentation update)
- `scripts/validate-blackbox-targets.py`
- `tests/monitoring/test_blackbox_catalog.py`
- `tests/monitoring/test_ct640_memory_monitoring.py` (new)

---

## Next steps

1. Ventana de estabilidad completada: **PASS — 15 min 07 s** (`2026-12-10T19:20:23Z` a `19:35:30Z` / 20:20:23–20:35:30 CET); 13/13 muestras de rango en `1`, 25/25 probes UP, `AgentMemoryDown` RESUELTA, 0 reinicios y 0 OOM.
2. Cerrar commit, push y PR (sin auto-merge; revision independiente requerida por sesion ajena, regla 06).
3. Notificacion final enviada por MCA (`--agent mac-ai`) con recibo `DELIVERED`.
4. Seguimiento preventivo: configurar `INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT` y timer de backup cifrado en CT640; revisar `LxcCpuTargetMissing` en CT640.

---

## Cierre definitivo (2026-12-10)

- **PR #381 fusionado** en `main` (`671b7d8be6eea9299ee60c852fc3178a213ee3ff`, merge commit de integracion, 2026-12-10T19:44:56Z). Revision independiente confirmada por el Product Owner.
- **Recibo Telegram `DELIVERED`** enviado por MCA (`--agent mac-ai`): notificacion `f929236d-22ce-4555-b864-4649d9c42392`, mensajes `4507` (resumen) y `4508` (informe completo), `2026-12-10T20:40:47+01:00`.
- **Consumo final medido de MCA en OpenCode:** 8 sesiones, 466570 input / 44491 output / 11405668 cache_read / 0 reasoning; coste local $0.00. Metricas comerciales de Kimi: `NOT_AVAILABLE`.
- **Pendientes de seguimiento:** warning preexistente `LxcCpuTargetMissing` en CT640 y automatizacion del timer de backup cifrado (configurar `INFRA_AGENT_MEMORY_BACKUP_AGE_RECIPIENT`). PR #375 y #379 permanecen abiertos pendientes de sus revisiones independientes.
