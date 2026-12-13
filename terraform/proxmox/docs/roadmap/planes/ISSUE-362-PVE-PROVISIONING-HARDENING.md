# ISSUE-362 — Diagnóstico PVE y endurecimiento G-1/G-2 del aprovisionamiento LXC

- **Estado:** READY_FOR_INDEPENDENT_REVIEW (sin despliegue en PVE)
- **Issue:** [#362](https://github.com/eduardo152030/mailerblend-platform-infra/issues/362) (Part of #309, Related to PR #328)
- **Rama:** `ops/issue-362-pve-hardening`
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-issue-362`
- **SHA base:** `5aae2211cce69c3464e8d26c42fff01df7d30ad6` (`origin/main`)
- **Fecha:** 2026-12-13 (Europe/Madrid)

## Alcance

- **Incluido:**
  - Diagnóstico de solo lectura del host PVE (`pve`, 192.168.1.100) vía SSH estricto (`StrictHostKeyChecking=yes`, `UserKnownHostsFile=$HOME/.ssh/known_hosts`, `BatchMode=yes`).
  - **G-1:** variable opcional `proxmox_username` (`default = null`, `nullable = true`) y `username = var.proxmox_username` en el provider `bpg/proxmox`; el script de tickets pasa `proxmox_username = "root@pam"` en `auth-override.tfvars.json`.
  - **G-2:** en `scripts/new-lxc-root-session.sh`, baseline en memoria previo al ticket y verificación post-plan/post-apply (y tras fallo) de `passwd -S root` + sha256 de la entrada `root:` de `/etc/shadow`, sin imprimir ni persistir hashes; aborto P0 (exit 3) si falta evidencia o cambia; STOP sin reintentos ante 401/403.
  - Pruebas unitarias con mocks (`tests/provisioning/test_new_lxc_root_session.py`).
- **Excluido:** `terraform plan`/`apply` contra PVE real, revocación de tokens, cambios de ACL, restauración de contraseña root y cualquier modificación en producción (Regla 18).

## Diagnóstico de solo lectura (2026-12-13)

Sin cambios respecto al checkpoint del 2026-12-11:

- `passwd -S root` → `root P 2026-12-09 0 99999 7 -1` (cuenta desbloqueada; fecha del último cambio sin variar desde el incidente).
- Token `root@pam!tf-ct640` sigue existiendo (`expire=0`, `privsep=0`) → **pendiente de revocación por el PO**.
- ACL `terraform@pve` mantiene `PVEAdmin` en `/` (`propagate=1`) además de `TerraformUser` en `/pool/infra` → **pendiente de revisión/rollback por el PO**.
- `~/.local/share/mailerblend-recovery/new-lxc/infra-agent-memory-run/` no existe en esta estación WSL.

## Criterios de aceptación verificables

- [x] Provider acepta `proxmox_username` con default `null` sin romper la autenticación por `api_token` (`terraform validate`).
- [x] Baseline fallido o post-check cambiado/ausente aborta con código 3 y mensaje P0 sanitizado.
- [x] 401 en plan o 403 en apply detiene el flujo sin reintentos ni mutación de credenciales/ACL.
- [x] `bash -n`, `terraform fmt -check` y 7/7 pruebas unitarias con mocks OK.
- [ ] Revisión independiente (Mecanismo B con Codex) del SHA final.
- [x] Product Owner: contraseña root restaurada personalmente (confirmado por el PO el 2026-12-13; PR #422 integrado en `8802ca22`).
- [ ] Acciones exclusivas del PO pendientes en #362: revocar `root@pam!tf-ct640` y revisar la ACL `PVEAdmin` en `/` de `terraform@pve`.

## Pruebas ejecutadas

- `bash -n scripts/new-lxc-root-session.sh` → PASS.
- `python3 -m unittest discover -s tests/provisioning -p 'test_new_lxc_root_session.py' -v` → 7/7 OK.
- `terraform init -backend=false -input=false && terraform validate` → `Success! The configuration is valid.`
- `terraform fmt -check main.tf variables.tf` → PASS.

## Desviación de ejecución (MCA)

Se lanzó MCA mediante `launch-mca-run.sh` (`run_id 20261213T155917Z-c2f9d085de1d`), pero el modelo local (`qwen4-35b-a3b-ud-iq4_xs`) entró en un bucle de repetición de resultados de `memory.search` sin emitir tool calls durante >11 min. Se detuvo el proceso local, se registró en AI-Memory (`failures/mca-issue-362-search-loop-2026-12-13.md`) y Kimi completó directamente el cambio acotado bajo los mismos controles, dejando la revisión independiente para Codex.

## Reversión

Revertir el commit/PR en Git restaura el provider sin `username` y el script sin los checks de shadow. No se aplicó ningún cambio en PVE.
