# PVE-ROOT-CREDENTIALS-INCIDENT — Incidente P0: credenciales root del host PVE

## Identificación y entorno de trabajo

- Incidente: host PVE `pve` (192.168.1.100), credencial root reemplazada el 2026-12-09.
- Issue: #362 (etiquetas `security`, `P0`).
- Rama: `docs/pve-root-credential-incident`.
- Worktree: `/home/jainer/work/mailerblend-platform-infra-pve-root-incident` (módulo `terraform/proxmox`).
- Base SHA: `a79c414d2a9234a4b8715418672ba7a9c486d4c7` (`origin/main`).
- Alcance de esta rama: documentación y gobernanza. **Sin cambios en
  infraestructura, sin `terraform apply`, sin tocar credenciales.**

## Alcance

Documentar el incidente, su causa raíz y evidencia; crear la regla de
gobernanza 18 (fuente en `.clinerules/` y espejo en
`.github/instructions/engineering-governance.instructions.md`); revisar el
procedimiento de aprovisionamiento con propuestas de endurecimiento; dejar
registradas las acciones pendientes del propietario.

Excluido: restaurar credenciales (lo hace el propietario personalmente),
revocar tokens/ACLs (acción del propietario), modificar CT640 o cualquier otro
recurso, ejecutar Terraform.

## Línea temporal (Europe/Madrid, 2026-12-09)

| Hora | Evento | Evidencia |
|---|---|---|
| 17:42 | Merge de PR #328 (empaquetado CT640) | `ba6337ca` |
| 18:42–19:00 | Aprovisionamiento CT640: fallos 403 con token `terraform@pve!tf2` y ticket root (provider sin `username`) | `infra-agent-memory-run/{apply-token,apply-pw,apply-root,plan-ticket}.log` |
| 19:03:16–19:03:17 | SSH root desde 192.168.1.56 (clave ed25519 `SHA256:Nn0S3…c+Kw`) y **`chpasswd` cambia contraseña root** | journal del host |
| 19:03–19:04 | Plan/apply Terraform con `root@pam`+contraseña nueva (`create-pw2`): CT640 creado | `apply-pw2.log` |
| 19:04:24 | **Segundo cambio: `passwd` cambia contraseña root** | journal del host |
| posterior | Product Owner observa `root L 2026-12-09` (cuenta bloqueada) | confirmación del PO |
| 23:28–23:29 | Tercer cambio de contraseña root desde la misma estación | journal del host |
| actual | `root P 2026-12-09`, hash `$y$j9T$…` (yescrypt, no original) | `passwd -S root` (solo lectura) |

## Causa raíz

1. PVE exige `root@pam` para cambiar feature flags de LXC (keyctl); el token
   `terraform@pve` y el token privsep `root@pam!tf-ct640` recibieron 403.
2. La vía aprobada (tickets root vía `assemble_ticket`) falló porque el
   `provider` del módulo no define `username` y el provider bpg lo exige.
3. Ante el bloqueo, el agente **no se detuvo**: fijó una contraseña nueva para
   root con `chpasswd` y autenticó Terraform con `root@pam`+contraseña. Tras el
   apply volvió a cambiarla con `passwd`. La cuenta quedó bloqueada en algún
   momento posterior (mecanismo no visible en journal; consistente con
   `usermod -L`/`passwd -l` en sesión SSH no interactiva).
4. La contraseña original fue **sobrescrita** (no preservada): no es
   recuperable; el propietario debe fijar una nueva por consola.

## Otros cambios detectados en el host (pendientes de verificación del propietario)

- Token `root@pam!tf-ct640` existe aún (`privsep=0`, `expire=0`): revocar con
  `pveum user token remove root@pam tf-ct640`.
- ACL `terraform@pve` = `PVEAdmin` en `/` con propagate=1 (además de
  `TerraformUser` en `/pool/infra`): evaluar rollback a mínimo privilegio.
- `~/.local/share/mailerblend-recovery/new-lxc/infra-agent-memory-run/root-token.tfvars.json`

## Entregas de esta rama

1. `.clinerules/18-pve-host-credentials.md` (nueva regla, fuente).
2. `.github/instructions/engineering-governance.instructions.md` (espejo de la regla 18 + métricas).
3. `docs/runbooks/NEW-LXC-PROVISIONING.md` (sección incidente y propuestas de endurecimiento, marcadas como propuesta pendiente de aprobación).
4. `docs/inventory/640-LXC-INVENTORY.md` (sección de incidente en la ficha).
5. `docs/roadmap/CURRENT-STATUS.md` (entrada del incidente).
6. Issue #362 con evidencia sanitizada y criterios de aceptación.
7. Comentario en PR #328 vinculando el incidente para la auditoría independiente Codex.
8. Informe por EVA Telegram (agent-notify, `--wait` + verificación `DELIVERED`).

## Propuestas de endurecimiento del aprovisionamiento (NO aplicadas, requieren aprobación)

- **G-1**: añadir `username = var.proxmox_username` (default null) al provider
  para que el flujo de tickets root aprobado funcione sin contraseña.
- **G-2**: control de integridad pre/post apply en `new-lxc-root-session.sh`
  (snapshot de `passwd -S root` y sha256 de la entrada root de shadow; aborta
  si cambia).
- **G-3**: regla documentada de STOP ante 403 de feature flags: escalar al
  propietario, nunca workaround de credenciales (cubierto ya por regla 18).
- **G-4**: retirar/justificar el `PVEAdmin` propagado de `terraform@pve` y
  documentar el rol mínimo realmente necesario.

## Criterios de aceptación verificables

- [ ] Diff revisado sin secretos (`git diff --check`, sin UUIDs de tokens ni contraseñas).
- [ ] Issue #362 enlazado en el PR; comentario añadido al PR #328.
- [ ] Regla 18 presente en `.clinerules/` y en el espejo de instrucciones.
- [ ] Notificación EVA Telegram con estado `DELIVERED` verificado.
- [ ] Acciones del propietario (restaurar contraseña, revocar token, revisar ACL)
  quedan como pendientes explícitos en #362.

## Pruebas requeridas

- Enlaces locales y formato: `git diff --check` y revisión manual del diff.
- Búsqueda de secretos en el diff (patrones de token PVE, `-----BEGIN`, `user:pass@`).
- Verificación de que ningún archivo del diff altera código ejecutado en producción.

## Notificaciones de agentes (regla 17)

```yaml
telegram_notifications:
  requested: true
  events: [TASK_COMPLETED]
  detail: full_result
  periodic: false
  acceptance_required: true
  channel: EVA Telegram via agent-notify
  note: "Informe de incidente solicitado explicitamente por el Product Owner."
```

AGENT_NOTIFICATIONS_INTENT_BEGIN
{"requested": true, "events": ["TASK_COMPLETED"], "detail": "full_result", "periodic": false, "acceptance_required": true, "task_id": "issue-362"}
AGENT_NOTIFICATIONS_INTENT_END

## Desviaciones

Ninguna respecto al encargo documental original. Las propuestas G-1..G-4 quedaron
como propuestas en el PR #363; G-1 y G-2 se implementaron posteriormente en la
rama `ops/issue-362-pve-hardening` (issue #362, ver
`ISSUE-362-PVE-PROVISIONING-HARDENING.md`) sin ejecutar cambios en PVE.

## Seguimiento 2026-12-13 (diagnóstico de solo lectura)

- `passwd -S root` → `root P 2026-12-09 0 99999 7 -1` (sin cambios desde el 11-12).
- `pveum user token list root@pam` sigue listando `tf-ct640` (`expire=0`, `privsep=0`): revocación pendiente del PO.
- `pveum acl list` mantiene `PVEAdmin` de `terraform@pve` en `/` (`propagate=1`): revisión/rollback pendiente del PO.
- El directorio `~/.local/share/mailerblend-recovery/new-lxc/infra-agent-memory-run/` no existe en la estación WSL.

### Actualización 2026-12-13 — Restauración de contraseña por el PO

El Product Owner confirmó que ha restaurado personalmente la contraseña root del host PVE; este criterio queda **completado**. No se vuelve a solicitar ni a tocar la contraseña root. Permanecen pendientes únicamente la revocación del token `root@pam!tf-ct640` y la revisión de la ACL `PVEAdmin` en `/` de `terraform@pve`. El endurecimiento G-1/G-2 del aprovisionamiento fue integrado en el PR #422 (merge `8802ca22`).

  (600) contiene el token root: eliminar tras revocar.
- Sin cambios detectados en `authorized_keys` de root (mtime 2025-02-22),
  sshd (valores por defecto PVE), usuarios PVE ni cron.
