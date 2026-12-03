# CT637 — plan de backup y restauración previa a LSS

## Ejecución autorizada 03/12/2026 — BLOCKED

- Tres intentos `vzdump` no produjeron archivo completo. Primero faltó `--tmpdir`; después el tar del namespace no pudo abrir el workspace, incluso con grupo mapeado 100000. Proxmox retiró snapshots temporales. Se detuvieron reintentos; artefactos/logs fallidos conservados.
- Dumps lógicos nuevos y metadatos sin entornos existen en `/mnt/storage/ct637-gateb-*`; no constituyen Gate B. No ciphertext off-host, restauración ni RTO medidos. No se autoriza resize/deploy.
- El PR del runner queda DRAFT hasta revisión y solución del permiso. No se cambió CT637 ni firewall/servicios.

## Causa raíz y corrección acotada — 03/12/2026

- `lxc-usernsexec` ejecuta tar como UID/GID internos 0, mapeados a 100000. `VZDump.pm:1048` ejecuta `mkdir` sin modo para `vzdumptmp...`; heredó `umask 077` del runner y creó root:root 0700. Los padres eran accesibles, pero ese hijo denegaba lectura/búsqueda al identity mapeado.
- Corrección: padre dedicado root:100000 modo 2770 y umask 0007 solo para `vzdump`; hijo root:100000 0770, sin acceso para otros. El archivo final vuelve a 0600. Sin privileged, chmod 777, ACL global, cambios de storage ni reinicios.
- `gate-b-userns-probe.sh` reproduce control 0700 denegado y setgid/grupo 0770 permitido antes de otro backup. Revisión independiente del HEAD final sigue separada.

## Evidencia de recuperación y bloqueo de baseline — 03/12/2026

- Probe PASS. Full backup `vzdump-lxc-637-2026_12_03-21_32_57.tar.zst`: 2.370.001.175 bytes, modo 0600, 5,0 GiB leídos en 1m43s; SHA/zstd/tar íntegros. Dump lógico 454.494 bytes, `pg_restore --list` PASS.
- Copias GPG AES256 fuera del host PVE verificadas por descifrado/SHA: archive plaintext SHA256 `1685d4b48c3e0d268734f3c94ffd43092717934d5c6e44d1fc601c89fe992bc4`; dump `cac678ac8a51e35eba9b41e3048dec25e6cafe7a37155c7405f2d9907174ffaf`. Key privada 0600, sin valores en logs.
- Restore aislado `phase3`, TCP off, no-owner/no-privileges: **60 passed, 0 failed, 0 skipped**, RTO medido **8 s**. Stable `sistenovo_qa` no fue target; plaintext/data desechables eliminados. Evidencia `/tmp/lss-gateb-restore-execution-r2.log`.
- Baseline vivo inicialmente NO PASS: el runner abortaba el nuevo POST consent-v2 `/api/leads/reconciliation/bootstrap`; no llegaba al submit. Se permitió únicamente ese bootstrap same-origin y el submit; validación nativa se movió antes del reset de éxito. Resultado final **6/6 PASS**, log `/tmp/lss-gateb-baseline-final-r2.log`. Stable no fue modificado.
- Gate B receipt: `CT637-GATE-B-RECEIPT.json`. La matriz completa de diez casos sigue siendo obligatoria para Gate E, sin confundir este receipt con aceptación Wave 1 completa.

- Rama/worktree: `feat/ct637-gate-b`, `/home/jainer/work/mailerblend-platform-infra-ct637-gate-b`; base `e8b2f7088598fccf5cc1824d2c4700a5051eead3`.
- Reutiliza `vzdump` en el destino PVE aprobado `/mnt/storage` y `scripts/secure-backup-copy.py` para ciphertext GPG AES256 fuera del host PVE. SSH usa configuración temporal estricta y known_hosts existente, nunca los defaults inseguros de `pve`.
- Runner versionado `services/infra-sistenovo-qa/gate-b-backup.sh`: preflight de identidad/actividad, dump PostgreSQL, metadata sin entornos, full backup con límite I/O y checksums. Restore usa PostgreSQL 16 desechable `phase3` y nunca `sistenovo_qa` en ejecución.
- Implementación/prueba y ejecución QA no constituyen revisión independiente; PR y revisión separada siguen siendo obligatorios para integrar cambios.

Estado: **BLOCKED / NO EJECUTADO**. Coordina #193 y Gate B; no programa jobs ni restaura datos. Los objetivos aprobados son RPO 24 h, RTO 4 h, retención 30 días y frecuencia mínima diaria. No prueban cumplimiento de producción.

## Evidencia actual

Existen artefactos manuales locales de recuperación L3/L4/4a. El manifiesto `CT637-PRESERVATION-MANIFEST.json` registra PostgreSQL 16.16, `sistenovo_qa`, volumen protegido, imágenes/config y checksums de identidad. No se evidenció schedule CT637, copia off-host, recuperación protegida de secretos ni restore aislado cronometrado; `archive_mode=off`.

## Plan de ejecución futuro

1. **Autorización y alcance.** PO aprueba fecha/ventana, operador, destino off-host cifrado, capacidad y acceso. Revisar #193, manifiesto, clasificación y retención. HALT si el destino o propietario no están decididos.
2. **Runner versionado.** Implementar/revisar un runner específico CT637 que fije VMID/proyecto/volumen/base y falle ante cualquier otra identidad. Sin comandos manuales sobre producción ni secretos en Git/logs.
3. **Consistencia.** Suspender solo escritores sintéticos si la ventana lo exige, sin reiniciar Docker. Ejecutar dump PostgreSQL `pg_dump -Fc` con rol de mínimo privilegio y transacción consistente; registrar TOC, tamaño, versión, inicio/fin y SHA-256. No incluir registros en evidencia.
4. **Configuración e imágenes.** Copiar Compose/runbooks/config no secreta, revisiones OCI/digests y descripción del volumen. Referencias de secretos, nunca valores. Preservar imágenes de rollback.
5. **Secret recovery.** En el almacén aprobado, verificar acceso y recuperación de GoTrue/JWT, n8n encryption key y credenciales de servicio mediante prueba no reveladora. La ausencia de cualquier clave requerida = BLOCKED.
6. **Copia protegida.** Transferir por canal autenticado/cifrado al destino off-host aprobado; verificar tamaño/checksum, permisos, retención 30 días y capacidad para full/incremental medidos. No usar PVE snapshot como única copia.
7. **Restore aislado.** Crear PostgreSQL 16 desechable con nombre/volumen/red únicos; nunca restaurar sobre `sistenovo_qa`. Restaurar `pg_restore`, reconciliar esquema/tablas/constraints y fixtures sintéticos, arrancar candidatos con secretos recuperados y medir hasta servicio validado.
8. **Aceptación.** Restore point ≤24 h, restore validado ≤4 h, checksums y pruebas funcionales PASS, cero datos suprimidos resucitados. Registrar tiempos, SHA del runner, entorno y riesgos. Repetir prueba de acceso/negación de secretos sin exponer valores.
9. **Schedules/alertas.** Solo en cambio operativo separado: job diario versionado, retention, monitoring de éxito/edad/capacidad y drill FIRING/RESOLVED con #194. La segunda ejecución no debe duplicar ni borrar copias fuera de política.

## Recuperación y rollback

Ante fallo, conservar backup original y evidencia, detener el paso dependiente y no continuar a resize/LSS. El rollback del scheduler deshabilita solo el nuevo job y conserva copias. La restauración de stable QA requiere otra autorización; este plan solo permite un target desechable futuro.

## Autorizaciones pendientes

- Seleccionar y acceder al destino off-host cifrado.
- Crear backups/copias de CT637 y leer secretos mediante el mecanismo aprobado.
- Crear recursos desechables de restore y ejecutar pruebas sintéticas con escritura.
- Programar/alterar jobs, retention o monitoring.

Ninguna está concedida por esta preparación. Gate B permanece BLOCKED hasta evidencia real.
