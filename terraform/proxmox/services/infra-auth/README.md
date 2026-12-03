# infra-auth · operación inicial aislada

[Plan #185](../../docs/roadmap/planes/INFRA-AUTH-185-PROVISIONING-PLAN.md).
GoTrue v2.197.0 y PostgreSQL 16.11 con volumen propio. Mailpit captura
recuperación. Los tres servicios comparten una red Docker interna, sin
puertos publicados. El issuer sintético usa el mismo path, algoritmo,
audiencia y TTL que CRM. CT109, CT632 y la firma productiva quedan fuera
del entorno inicial. No hay DSN ni conexión a CT618.

## Preparación y activación

Seguir el [alta IaC](../../docs/runbooks/NEW-LXC-PROVISIONING.md). Antes
de aplicar, verificar la concesión DHCP/MAC y los accesos, el margen de
PVE, el repositorio externo y el plan privado de alcance único. El flag
firewall de la NIC PVE no activa el firewall global. Aplicar reglas
de acceso del CT y comprobarlas desde los clientes antes de habilitar
exporters. Mantener sin escucha LAN a GoTrue, PostgreSQL y Mailpit.
El despliegue no modifica CT109 ni destinos de monitorización ya activos.

En el CT aprobado, preparar Docker y nftables. El montaje NFS se
prepara en PVE y se presenta al CT no privilegiado mediante un bind
declarado y revisado. El host y export exactos, la ruta de montaje y
el mapeo de UID deben confirmarse en otra ronda antes de añadir ese
mount al inventario y repetir el plan. El plan de esta ronda solo
crea la base del CT. Queda bloqueado el arranque permanente hasta
validar origen, independencia física, transporte, ACL y permisos.
La guarda exige coincidencia exacta de `findmnt` con
`INFRA_AUTH_BACKUP_SOURCE`, ruta NFS explícita y MAC de CT639.

Usar directorio root 0700. Los secretos de contraseña admin y la
clave de backup son root:root y postgres:postgres respectivamente,
0400. JWT sintético va a UID:GID 1000:1000, 0400. La contraseña del
rol auth es 999:999, 0440, con GID adicional 999 solo en GoTrue.
Usar hex aleatorio independiente y custodiar la clave de repo fuera
del CT. Antes de ejecutar `./deploy.sh`, cargar las rutas privadas y
comprobar la tabla nftables del servicio que limita el ingreso de
eth0 a administración, DHCP y scrapes aprobados. Ejecutar dos veces
y verificar que las identidades de contenedores permanecen.

## Backup y restauración

Programar `backup.sh` diariamente bajo systemd/cron con las rutas
privadas y `flock`, y recoger su código de salida. pgBackRest conserva
dos backups completos y sus WAL; dimensionar almacenamiento para ese
horizonte. Postgres intenta cerrar el segmento cada 60 s cuando hay
actividad. Medir entrega y continuidad desde el repositorio. Validar
la edad del backup, el progreso de WAL bajo actividad y los errores.
Una ventana sin escrituras puede carecer de nuevos segmentos.

PITR se prueba en CI con `test-pitr.sh`, que destruye solo un volumen de
laboratorio después del backup y replay a una marca de recuperación.
Para un incidente real, congelar origen y mantener copias, elegir la
marca o instante y un PostgreSQL 16.11 limpio, montar el repo cifrado
y ejecutar `infra-auth-pgbackrest --type=name --target=<marca> --target-action=promote --archive-mode=off --recovery-option="restore_command=infra-auth-pgbackrest archive-get %f %p" restore`
como postgres. Para recuperación por hora, usar `--type=time` y una
hora con zona explícita. Usar un volumen vacío, sin rutas ni correo de
producción. Verificar replay, UUID, login, límites de rol y RTO/RPO en
ese entorno. El lab usa un repositorio ajeno al volumen activo en el
runner y no acredita la latencia o la independencia física del NFS.

## Observabilidad y reversión

Cada minuto ejecutar `monitoring/collect.sh` por el propietario del
directorio textfile de Node Exporter. Activar el fragmento de alertas
solo tras verificar scraper, IP y ACL. Añadir CPU cgroup, RAM, swap y
disco con el bundle existente y cAdvisor solo cuando los sockets y
su ACL estén aprobados. Medir latencia y errores de login con
identidades de ensayo; el chequeo interno mide disponibilidad y
latencia de health. Validar el recorrido de alertas y paneles desde
CT610, CT611 y el canal de notificación después de autorización.

Si falla el alta de servicio, detener GoTrue y conservar PostgreSQL,
el volumen y las copias. Restaurar configuración revisada y repetir
checks internos. Detener o retirar el CT requiere una operación
separada, con copia verificada y alcance explícito.

Los timers versionados de backup y métricas se activan en el CT tras
validar el montaje y la primera copia. `/etc/infra-auth/runtime.env`
contiene las rutas privadas y el directorio textfile; no contiene
contraseñas. Para el probe opcional, un archivo root 0400
`synthetic_probe.json` en la carpeta privada contiene email
`@example.test` y contraseña de una cuenta sintética exclusiva. Las
reglas y tests Prometheus se conservan en este servicio hasta validar
su activación y ruta de alertas. Revisar la raíz, WAL y backups antes
de subir tráfico. No activar URLs de CT109 ni usar CT632 aquí.

Instalar `infra-auth.service` junto a los timers y habilitarlo tras
aprobar el montaje. No habilitar restart automático de Compose. Tras
reinicio del CT, systemd exige el montaje y `deploy.sh` vuelve a
verificar origen, MAC, firewall y secretos antes de iniciar PostgreSQL.
Si se detiene el servicio, se preservan el volumen y el repositorio.

| Flujo inicial | Política y finalidad |
|---|---|
| Administración → CT639 TCP 22 | Solo orígenes administrativos aprobados; clave SSH y consola de recuperación. |
| CT610 → CT639 TCP 9100/8085 | Solo origen scraper aprobado. Instalar exporters y habilitar el acceso en una ronda verificada. |
| DHCP de vmbr0, DNS y hora | Concesión por MAC y servicios de red existentes; comprobar leases/reservas y resolver antes de abrir tráfico. |
| PVE → servidor de backup NFS | Solo export dedicado y red de almacenamiento autorizada; comprobar mapeo de UID, pruebas de pérdida y controles del servidor. |
| GoTrue → PostgreSQL y Mailpit | Red interna Docker, sin rutas ni puertos en eth0. |
| CT109 → GoTrue y GoTrue → CT632 | Cerrados en el candidato. Activación y comprobación con el titular en el alcance futuro. |

Grafana debe seleccionar `service="infra-auth"` tras el alta. Verificar
CPU cgroup, RAM, swap y disco en Fleet/Details; para servicio, usar
`infra_auth_health_up`, `infra_auth_synthetic_login_duration_seconds`,
`infra_auth_postgres_connections` y la edad del último backup y WAL.
El check de alerta en CI prueba retardo WAL y ausencia de falsa alarma
para un scraper sano. La visibilidad y el recorrido real hasta
notificación se verifican bajo autorización, con alerta y resolución.
