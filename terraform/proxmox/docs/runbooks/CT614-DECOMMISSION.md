# CT614 · producción, backup y rollback

**Estado:** procedimiento preparado, no ejecutado. Issue #320 / PR #321.
**Responsable:** operador de infraestructura designado por el propietario.
**Autorizaciones independientes:** (1) backup y ensayo, (2) CT109/Prometheus,
(3) `terraform apply` del plan exacto. Ninguna se infiere de este documento.

## Secuencia obligatoria

1. Revisión independiente favorable del SHA final y aceptación exacta para merge.
2. Preflight de identidad CT614 y drift; detenerse si difiere del Plan aprobado.
3. Nuevo backup completo CT614 y copia off-host verificada.
4. Restauración aislada CT90614 detenida y sin red, con lectura funcional de archivos.
5. Backup/apply acotado del candidato CT109 y despliegue Prometheus por el procedimiento existente.
6. Apply del plan Terraform guardado y revisado, con `-parallelism=1` y target CT614.
7. Verificación posterior y cierre del issue. No usar `make deploy-all`, `pct destroy`,
   `pct set` ni borrados manuales.

## Backup completo y retención

El backup D044 se conserva como evidencia, pero no satisface esta puerta: contiene
configuración/imagen y no un LXC completo actual. Ejecutar el script versionado en PVE,
tras autorización expresa de backup:

```bash
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile="$HOME/.ssh/known_hosts" pve \
  'bash -s -- --snapshot-614' < scripts/backup-ct614-decommission.sh
```

El script comprueba identidad, rootfs, locks/montajes, soporte snapshot y capacidad;
crea un vzdump completo sin detener CT614, valida zstd y `etc/vzdump/pct.conf` y
emite ruta y SHA-256. Registrar la evidencia en un directorio privado 0700.

Copiar el archivo al operador mediante el transporte SSH estricto existente y exigir
el mismo SHA-256 en PVE y operador. Repetir `zstd -t` y `tar --zstd -tf` en la copia.
No continuar si falta alguna copia, difiere el hash o no se lee la configuración.
Conservar permisos 0600, sin secretos en logs/Git.

**Retención mínima:** 30 días desde la verificación posterior. **RTO objetivo:** 4 h.
No podar D044, el nuevo vzdump, el estado/plan, el backup CT109 ni las evidencias durante
ese plazo. Su eliminación posterior requiere decisión del propietario.

## Ensayo de restauración aislada

Requiere autorización específica de creación de CT90614. El ensayo no arranca el CT,
no conecta su red y no sustituye CT614:

```bash
ssh -o BatchMode=yes -o StrictHostKeyChecking=yes \
  -o UserKnownHostsFile="$HOME/.ssh/known_hosts" pve \
  'bash -s -- --archive /ruta/vzdump-lxc-614.tar.zst --sha256 SHA256 \
    --approved-rehearsal CT614-RESTORE-90614' < scripts/rehearse-ct614-restore.sh
```

El script exige hash, VMID inexistente, archivo íntegro y restaura CT90614 detenido con
`link_down=1`. Monta temporalmente su filesystem, comprueba Compose y healthcheck y
desmonta. Conservar CT90614 detenido; borrarlo solo con autorización de limpieza posterior.
Un checksum sin este ensayo no completa la puerta.

## CT109 y Prometheus

Aplicar `services/edge-router/nginx/ct614-decommission/` solo tras revisar su hash y
con autorización CT109. Conserva CT617 `/orbit/healthz` y `/orbit/ingest`, TLS y demás
vhosts; devuelve 410 únicamente en rutas CT614. Su `apply.sh` crea backup y revierte
ante fallo; `restore.sh` es el rollback.

Desplegar Prometheus con `services/infra-prom/deploy-prom.sh` únicamente tras validar
`validate-monitoring.sh` y con autorización específica. El procedimiento conserva backup
previo. Comprobar que Node/cAdvisor/Blackbox CT614 desaparecen, `SgtmHealthFailed` y las
ausencias previas quedan RESOLVED y desaparecen de ALERTS, y que CT615/CT617 y las demás
reglas siguen evaluando. No borrar series históricas ni editar Alertmanager manualmente.

## Destroy Terraform y verificación

Confirmar de nuevo backup/ensayo y `Plan: 0 to add, 0 to change, 1 to destroy` con la
única dirección `proxmox_virtual_environment_container.svc["infra-nucleoedge"]`.
Aplicar el mismo plan guardado mediante Terraform, nunca `pct destroy`. Segunda ejecución
del plan dirigido: sin cambios. Verificar:

- VMID 614 ausente en PVE y en state; ningún otro recurso cambiado.
- CT109 sin upstream `192.168.1.114`; CT617 responde en sus dos rutas.
- Prometheus sin targets ni alertas CT614; configuración/reglas válidas.
- CT615 conserva Serving/Preview, receta de recuperación y alertas compartidas.
- Inventario/dashboards sin CT614 activo; documentación D043–D049 y backups preservados.

## Rollback y disparadores

**Detener/revertir** ante identidad o backup inválido, cualquier cambio no CT614,
`nginx -t`/Prometheus inválido, fallo CT617/CT615, pérdida de datos o ausencia de alertas
de otros servicios. El responsable registra hora, causa, plan y evidencias.

- **Antes del destroy:** restaurar backup CT109 y configuración Prometheus; no hay baja LXC.
- **Después del destroy:** con autorización de recuperación, restaurar el vzdump como VMID 614,
  reconciliar el YAML/Notes y configuración Git previos, recuperar CT109/Prometheus desde
  backups y validar servicio/monitorización. Git revert por sí solo no restaura datos.
- **Ensayo CT90614:** mantener detenido/aislado; no arrancar como sustituto ni limpiar sin permiso.

El cierre productivo solo se declara cuando todas las comprobaciones posteriores pasan.
La revisión técnica de esta implementación no prueba despliegue ni aceptación productiva.
