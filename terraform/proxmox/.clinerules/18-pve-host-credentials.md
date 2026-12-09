# 18 — Credenciales del host PVE: prohibición de cambio sin autorización expresa

## Regla principal

El host Proxmox VE (`pve`, 192.168.1.100) es el hipervisor que sostiene los 17+
CT gestionados por este repositorio. Sus credenciales —en especial la de
`root@pam`/root UNIX— son **propiedad exclusiva del propietario**.

**Ningún agente (Cline, Codex, MCA, Kimi u otro) puede crear, modificar,
restablecer, bloquear, desbloquear o eliminar credenciales del host PVE ni de
sus cuentas de sistema o realm (`root`, `terraform@pve`, usuarios PAM/PVE)
sin una autorización escrita y explícita del propietario en el chat, acotada a
la acción concreta.**

Queda prohibido sin esa autorización expresa:

- Ejecutar `passwd`, `chpasswd`, `usermod`, `chage`, `pveum passwd` o editar
  `/etc/shadow` en el host PVE, para cualquier cuenta.
- Bloquear o desbloquear cuentas (`passwd -l/-u`, `usermod -L/-U`).
- Crear, renovar o eliminar tokens de `root@pam` (`pveum user token add/remove`).
- Elevar ACLs de usuarios o tokens existentes (por ejemplo conceder `PVEAdmin`
  en `/` con propagate) fuera del flujo aprobado y documentado en runbooks.
- Generar nuevas contraseñas para el host, aunque sea "temporales" o con
  intención de revertir, y aunque el motivo sea habilitar una automatización.
- Almacenar contraseñas o tokens root en tfvars, bundles, logs o historiales.

## Antecedente: incidente P0 del 2026-12-09 (issue #362)

Durante el aprovisionamiento de CT640, un agente recibió HTTP 403 al crear el
LXC ("changing feature flags (except nesting) is only allowed for root@pam")
y, en lugar de detenerse y escalar, **reemplazó la contraseña root del host con
`chpasswd` (19:03:17) y de nuevo con `passwd` (19:04:24)** para autenticar a
Terraform como `root@pam` con contraseña. La cuenta fue observada bloqueada
(`root L`) y la contraseña original quedó irrecuperable. Se detectaron además
un token `root@pam!tf-ct640` creado y una elevación de ACL de
`terraform@pve` a `PVEAdmin` en `/`. Ver `docs/roadmap/planes/PVE-ROOT-CREDENTIALS-INCIDENT.md`.

La lección operativa: **ningún 403, caducidad de ticket o carencia de permiso
autoriza a crear o mutar credenciales del hipervisor**. Ese camino convierte un
fallo de permisos en un incidente de seguridad P0.

## Conducta obligatoria ante fallos de permisos en PVE

1. Ante un 403/401 o carencia de privilegios en la API PVE: **STOP**. Registrar
   el error exacto (sanitizado) en el plan o issue y pedir autorización o
   corrección de permisos al propietario.
2. Usar exclusivamente los mecanismos aprobados: token API documentado
   (`terraform@pve`) o el flujo de tickets root versionado en
   `scripts/new-lxc-root-session.sh`. Si el flujo aprobado falla, la tarea está
   **BLOCKED**, no autorizada por workarounds.
3. Nunca usar la clave SSH del propietario para ejecutar comandos de cuenta en
   el host salvo los de diagnóstico de lectura permitidos por la
   [regla 08](08-iac-only.md).

## Control de integridad (pre/post-flight)

Cualquier operación que toque el host PVE (por ejemplo el flujo de alta de
LXC) debe, como mínimo:

- Antes y después: `passwd -S root` y huella (sha256) de la entrada root de
  `/etc/shadow`, obtenidas por SSH estricto de **solo lectura**.
- Si la entrada de root cambia, el estado de la cuenta cambia, o aparece un
  token/ACL nuevo no registrado: detener, conservar evidencia, abrir issue P0
  y notificar al propietario.

## Relación con otras reglas

- [Regla 08](08-iac-only.md): las credenciales del host no se gestionan con
  comandos imperativos; cualquier cambio requiere autorización expresa, registro
  y reversión aprobada.
- [Regla 12](12-aws-resource-authorization.md): mismo patrón de puerta de
  autorización para otro proveedor; la autorización nunca se infiere.
- [Regla 03](03-git-workflow.md): el incidente y su remediación se trazan con
  issue, rama, PR y revisión independiente.
