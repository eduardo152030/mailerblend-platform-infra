# Fase 7 · Condiciones de despliegue de infra-auth CT639 (#185)

**Decisión posterior del propietario, 3 de diciembre de 2026.**
El alta aislada de CT639 usa persistencia local y DHCP. NFS/S3,
backup externo y PITR operativo se difieren a #250. La evidencia
de preparación anterior sigue disponible. El RTO/RPO operativo
queda sin verificar y el corte #188 requiere estrategia de recuperación
y rollback aprobada. [Alcance de ejecución vigente](INFRA-AUTH-639-ISOLATED-EXECUTION.md).

3 de diciembre de 2026, Europe/Madrid. [Issue #185](https://github.com/eduardo152030/mailerblend-platform-infra/issues/185) ·
[Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183) ·
[Preparación integrada #248](https://github.com/eduardo152030/mailerblend-platform-infra/pull/248).
Rama `docs/infra-auth-185-readiness`, worktree `/tmp/infra-auth-185-readiness`,
SHA inicial `8b7daf46a19e61e6af6c6c85b2a77f2b1a4c7eea`.
[Plan inicial](INFRA-AUTH-185-PROVISIONING-PLAN.md) ·
[ADR-INFRA-AUTH-001](INFRA-AUTH-ADR-PROPOSAL.md).

**BLOCKED para despliegue.** #248 está aceptado e integrado. No se
identificó un export verificado fuera de PVE para pgBackRest. La
autoridad de DHCP tampoco se ha verificado. El plan anterior solo
creaba el CT y queda excluido de la autorización de apply. No se
creó un destino, se reservó una concesión ni se repitió CI sintético.

## Candidatos y dominios de fallo

Lecturas de solo lectura por SSH estricto a PVE, API PVE, fstab,
montajes, catálogo de backups y unidades de CT618/632/633. Se
contrastaron el inventario IaC, la documentación y los metadatos de
la copia de Knowledge en el equipo operador. No se leyeron copias,
claves, credenciales ni datos de identidad. «No identificado» acota
la evidencia al clúster, CT y documentación consultados.

| Candidato | Ubicación y capacidad | Accesos, retención y recuperación | Dictamen |
|---|---|---|---|
| PVE local, `/var/lib/vz` | Host PVE en `192.168.1.100`, raíz XFS `pve-root`, 43.302.452 KiB libres. Fuera del rootfs de CT639, comparte host y disco de sistema con el pool local. | Directorio PVE, sin export ni registro de backups para 618/632/633. Acceso local del operador; sin cifrado ni segunda copia verificados. | Insuficiente para independencia de pool/host. |
| PVE storage, `/mnt/storage` | XFS en USB `/dev/sdb` de 1,4 TiB, 1.228.517.812 KiB libres. Separa rootfs y disco primario, comparte PVE y emplazamiento. | Dos archivos de CT618, último 20 nov 18:39:32 UTC. Jobs programados solo para CT631 y CT630. Sin copias PVE 632/633 registradas. El runbook CRM documenta `vzdump` y bundle frío; no se verificó PITR continuo, cifrado del medio ni copia remota. | Útil como copia secundaria o staging con autorización propia. Incumple independencia del host. |
| Knowledge CT633–635, equipo operador | Repositorio local `~/.local/state/knowledge-platform-backups`, ext4 `/dev/sdc`, 868 GiB libres y siete generaciones visibles. El runbook lo sitúa fuera de PVE. Ubicación física y dependencia eléctrica/site sin verificar. | Directorio protegido, backup lógico y ficheros AES256, cron 04:40 y 30 días de retención con verificación. Clave custodiada por operador. Sin endpoint/export, disponibilidad continua, fase de WAL ni tasa de replay comprobados. | Reutilizar el patrón de custodia. El repositorio de CT633 no queda aprobado como destino de identidad. |
| NFS/NAS/CIFS/PBS | PVE registra dos dir y un lvmthin. Sin montajes NFS/CIFS activos en host o CT618/632/633 ni entradas NFS/CIFS en fstab de PVE. | Sin export, dirección, capacidad, ACL, retención, credenciales o restauración verificables. No se identificó un servidor PBS en la configuración PVE. | Candidato requerido, aún sin identificar. |
| CT632 | Sin montaje remoto ni copias listadas en local/storage. | La documentación describe relay y CA. No se identificó una cadena de backup de servicio; el timer de dpkg no acredita recuperación. | CT632 es dependencia futura de correo. Su destino de respaldo queda desconocido. |

La auditoría local del CRM contiene un ensayo de WAL para un entorno
sintético y un procedimiento de copia fría, con la segunda copia fuera
de PVE como condición. El repositorio cifrado del operador cubre copias
de Knowledge, con disponibilidad condicionada a ese equipo.
[Recuperación CRM](../../../services/infra-composable-crm/recovery/RECOVERY.md) ·
[Backup Knowledge](../../runbooks/KNOWLEDGE-PLATFORM.md#copia-cifrada-externa).

**Requisito de almacenamiento.** Confirmar un servicio NFSv4
independiente del nodo y pool, siempre disponible, con export exclusivo
para infra-auth, ACL de origen, UID/GID aplicables, capacidad retenida
para dos copias completas y sus WAL, y permisos de recuperación. Si
también se exige continuidad fuera del emplazamiento, el servidor debe
estar en otro site o replicar allí con plazos y restauración probados.
Alternativas sujetas a decisión aparte: repositorio pgBackRest S3
dedicado con TLS y credencial mínima, o pgBackRest a servidor remoto
por canal autenticado. Ambos cambian la conectividad y la prueba de
recuperación. Un PBS remoto puede cubrir protección de CT; por sí solo
no sustituye la cadena de WAL y la reclamación de PITR/RPO.

## Preflight de PVE y red

- VMID 639 disponible en API PVE. Cero coincidencias de la MAC
  `02:4D:42:00:06:39` en la configuración de LXC y VM. Debian 12 amd64
  disponible. PVE 8.3, reloj sincronizado, zona Africa/Ceuta. La hora
  de seguimiento utiliza Europe/Madrid.
- 4 CPU, load 2,47/2,32/2,17. PSI avg10 CPU some 8,60 %, memoria
  some/full 0,06/0,05 %, IO some/full 6,70/5,35 %. 22.565 MiB RAM y
  9.583 MiB swap disponibles. Thin pool 68,94 % datos y 2,82 %
  metadatos, 130.303.071 KiB disponibles. Lectura puntual, no reserva.
  Repetir al solicitar apply y antes de arrancar la recuperación.
- Envolvente aprobada: 2 vCPU, 2048 MiB RAM, 512 MiB swap, 12 GiB
  y local-lvm. Validar espacio real tras Debian, imágenes y logs antes
  de habilitar tráfico. El volumen local contiene PG y WAL pendientes.
  Para un incidente de duración T, presupuestar WAL pendiente previo
  más tasa pico observada × T, con margen para segmentos y restauración.
  La tasa sintética de #186 no dimensiona una caída bajo carga.
- vmbr0 en `192.168.1.0/24`, PVE `.100`, gateway `.254`. Ningún
  DNS para infra-auth desde PVE ni DHCP activo en los tres servicios
  locales comunes comprobados. La puerta de enlace no prueba identidad
  de la autoridad DHCP. Confirmar ámbito, exclusiones, MAC y concesión
  con su operador. Preferir reserva versionada y documentar lease
  observado antes de habilitar scrapes o un futuro proxy. Sin publicar
  ni proponer una IP fija.
- Firewall PVE sin política activa registrada en la consulta del
  clúster. La NIC lleva flag firewall y el candidato usa nftables
  en el CT para ingreso. Confirmar ACL reales de administración,
  monitorización y backup en sus puntos de aplicación. CT109 y
  CT632 siguen fuera de la activación. El acceso SSH estricto actual
  a PVE devuelve UID 0. No acredita permiso para crear un CT vía el
  token Terraform. Verificar los privilegios de nesting/keyctl y bind
  en PVE 8.3 con el [runbook de alta](../../runbooks/NEW-LXC-PROVISIONING.md).

## Contrato del bind y fallos

Una vez seleccionado el export, incorporar su montaje versionado al
host, su orden de arranque y el bind de alcance exclusivo de CT639.
Validar NFSv4 sobre TCP, montaje `hard`, identidad exacta de servidor y
export, y política de transporte y ACL en una red autorizada. Mantener
root squash y directorio del repositorio 0700. La base de mapeo observada
en `/etc/subuid` y `/etc/subgid` es 100000:65536 y CT633 no declara
idmap propio. El Postgres del contenedor Docker usa UID/GID 999, por lo
que el mapeo esperado del CT al host es **100999:100999** si Docker no
añade otro mapeo. Confirmar en ambos límites antes de fijar propietario
servidor y verificar permisos como usuario de servicio con una ruta
aislada de prueba. Conservar LXC no privilegiado.

Verificar en PVE que el mount efectivo precede al CT y en el CT que
`findmnt` devuelve el mismo SOURCE que la guarda del servicio.
En fallo de montaje, ni systemd ni el script de arranque deben iniciar
el stack. Probar también el caso de directorio local con el mismo
nombre. Mantener el montaje duro durante el servicio. Una caída de NFS
puede bloquear IO y producir WAL pendiente; probar degradación en un
laboratorio desechable y medir recuperación, sin limpiar `pg_wal`.
Guardar la clave de cifrado en custodia independiente de PVE y del
repositorio, con acceso de restauración verificado y secreto fuera de
Git. Probar descifrado en recuperación desechable.

Alertas candidatas: WAL pendiente más antiguo a 5 min mantenidos 3 min,
errores de archivado en una ventana de 10 min, WAL por encima de 2 GiB
o raíz por debajo del 20 % durante 5 min, backup fallido o más de 26 h
sin éxito. Antes de activar la instancia, verificar aviso y resolución.
Ante crecimiento sostenido, archivar o reparar el destino y detener
escrituras de ensayo antes de perder margen. Retener dos copias completas
con sus WAL. Ante aislamiento prolongado, escalar al propietario y
mantener la base recuperable.

La guarda existente se ejecutó en cuatro fixtures locales sin Docker
ni red. Montaje ausente, origen incorrecto y fallback ext4 devolvieron
1; NFSv4 con origen exacto devolvió 0. La prueba comprueba el rechazo
en software. La semántica real de SOURCE, el bind y su comportamiento
ante fallo se deben validar sobre el export elegido.

## Secuencia de preparación y ejecución futura

1. Confirmar export, dominio de fallo, tamaño, responsable, transporte,
   ACL y mapeo; confirmar autoridad DHCP y política de reserva. Montar
   y comprobar solo en el alcance que el propietario autorice. Registrar
   la custodia de la clave y verificar recuperación.
2. En rama de despliegue desde main actualizado declarar bind y cualquier
   dependencia IaC necesaria. Ejecutar validaciones, inventario, checks
   de seguridad y un plan de alcance completo si la política lo permite.
   Registrar deriva de recursos ajenos sin incorporarla al apply. Revisar
   el plan acotado y comprobar exactamente una creación CT639 y cero
   cambios/recreaciones ajenos, con memoria, disco, MAC y bind correctos.
   Si el bind requiere un recurso adicional, enumerarlo y justificarlo.
3. Guardar binario y salida privada con permisos 0600 fuera de Git.
   Publicar solo resumen redactado y SHA256. Revisar independientemente
   el SHA, la base, los controles de red, el fallo NFS, las claves,
   el plan y el rollback. Solicitar aceptación del SHA exacto y del hash
   del plan con autorización explícita de apply y activación aislada.
4. Tras autorización, verificar coincidencia SHA/hash, ausencia de deriva
   e identidad de backend. Aplicar solo el plan revisado con el
   [flujo LXC](../../runbooks/NEW-LXC-PROVISIONING.md). Verificar estado,
   recursos, boot, MAC, lease/reserva y acceso SSH estricto. Validar
   SOURCE, permisos y mapeo antes de desplegar el [servicio](../../../services/infra-auth/README.md).
5. Arrancar con secretos y usuarios sintéticos. Probar salud,
   persistencia, login, refresh, revocación y Mailpit. Confirmar
   conexión a PG dedicado y rechazo a PG CT618, sin tocar su estado.
   Ejecutar copia cifrada y WAL; restaurar hasta una frontera conocida,
   usando un entorno desechable que lee el repositorio real. Validar
   UUID, credenciales, RTO, RPO y error seguro con NFS ausente.
6. Activar monitorización autorizada y verificar alerta real,
   notificación y resolución. Ejecutar segunda aplicación de Compose
   y segundo plan sin cambios imprevistos. Registrar evidencia, cierre
   de #185 y readiness de #187. Ante fallo, detener solo infra-auth,
   preservar volumen/WAL/copias y revertir cambio autorizado. No
   destruir el CT o su volumen para simular una recuperación.
