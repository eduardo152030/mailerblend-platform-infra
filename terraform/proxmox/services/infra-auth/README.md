# infra-auth · operación inicial aislada

[Alta CT639](../../docs/roadmap/planes/INFRA-AUTH-639-ISOLATED-EXECUTION.md).
GoTrue v2.197.0 y PostgreSQL 16.11 con volumen propio. Mailpit captura
recuperación. Los servicios comparten una red Docker interna, sin
puertos publicados. El issuer sintético usa el mismo path, algoritmo,
audiencia y TTL que CRM. CT109, CT632, la firma productiva y CT618
quedan fuera del entorno inicial.

## Activación y observación

Usar el [runbook de alta](../../docs/runbooks/NEW-LXC-PROVISIONING.md) y
aplicar únicamente el plan aceptado. Descubrir la concesión DHCP desde
PVE, cotejar MAC, gateway y alcance, verificar que no hay conflicto y
validar SSH estricto. CT639 conserva su volumen local al reiniciar
Compose. Mantener `archive_mode=off` en la instancia inicial y los
valores PostgreSQL normales de fsync, full_page_writes y synchronous_commit.

En CT639 aprobado, preparar Docker, Python y nftables según el patrón
LXC. Verificar los orígenes SSH y CT610 antes de cargar el ejemplo de
nftables con los orígenes reales. Dejar puertos GoTrue/PostgreSQL/Mailpit
sin publicar. Instalar el bundle existente de Node Exporter, CPU cgroup
y cAdvisor solo bajo el alcance y las ACL aplicables. No tocar el
firewall global PVE ni la configuración de CT109.

Preparar directorio root 0700 fuera de Git. Generar para la instancia
aislada tres secretos sintéticos independientes en hex. Archivos
`postgres_password` 0:0:0400, `auth_db_password` 999:999:0440,
`jwt_secret` 1000:1000:0400. GID adicional 999 permite leer solo el
password SQL compartido. Definir rutas en `/etc/infra-auth/runtime.env`
según `.env.example`. Activar la unidad versionada `infra-auth.service`
y el timer de métricas. Mantener desactivado el timer de backup externo.
No habilitar restart automático de Compose; systemd verifica identidad,
secretos y cadena nftables antes de iniciar el stack base.

Verificar health, base dedicada, puertos y redes, login, refresh,
revocación y Mailpit. Repetir después de un reinicio de servicios sin
borrar el volumen y después de ejecutar Compose por segunda vez.
`test-pitr.sh --isolated` reproduce la prueba en Docker Linux
desechable con pruebas de durabilidad, sin tocar el CT permanente. El
probe opcional usa un archivo 0400 `synthetic_probe.json` con email
`@example.test` y contraseña sintética. Se registran duración de
health/login, Postgres, conexiones y WAL sin emitir tokens ni filas.
El scraper CT610 solo se habilita tras verificar su origen y la
concesión. Probar alerta y resolución con la ruta autorizada.

| Flujo | Política inicial |
|---|---|
| Administración → CT639 TCP 22 | Solo orígenes de administración aprobados. |
| CT610 → CT639 TCP 9100/8085 | Solo scraper aprobado cuando se habiliten exporters. |
| DHCP/DNS/hora | Usar mecanismos existentes; documentar concesión. |
| GoTrue → PostgreSQL y Mailpit | Red interna Docker y destino local. |
| CT109, CT632 y repositorio externo | Desactivados en el perfil inicial. |

## Respaldo externo diferido · #250

El [issue #250](https://github.com/eduardo152030/mailerblend-platform-infra/issues/250)
conserva NFS, pgBackRest, WAL continuo externo y PITR operativo. La
evidencia sintética del [run #248](https://github.com/eduardo152030/mailerblend-platform-infra/actions/runs/47126186623)
se conserva. `compose.backup.yml` activa la configuración probada
solo al seleccionarla explícitamente. En un laboratorio desechable,
`test-pitr.sh --pitr` prueba el overlay, backup base, archivado cifrado
y recuperación a una marca; la limpieza solo alcanza su proyecto
sintético.

Para activación real futura, confirmar el repositorio independiente,
montaje NFSv4, UID, ACL, capacidad y clave cifrada custodiada fuera de
PVE. Usar origen exacto `INFRA_AUTH_BACKUP_SOURCE`, ruta esperada
`/mnt/infra-auth-backup`, clave 999:999:0400 y
`INFRA_AUTH_EXTERNAL_BACKUP_ENABLED=1`. Requerir el montaje en la unidad
systemd y ejecutar `deploy.sh --with-backup` con autorización separada.
Solo entonces habilitar el timer de backup y alertas externas. Ante
incidente, congelar origen y recuperar desde repo en un entorno
desechable usando `infra-auth-pgbackrest` con destino de recuperación
y `archive-mode=off`, nunca destruyendo el volumen permanente.

Sin respaldo externo, la pérdida del volumen local implica pérdida
de su estado. Los objetivos SLO 99,9 %, RTO 30 minutos y RPO operativo
15 minutos siguen sin demostrarse. No activar tráfico real ni corte
#188 hasta aprobar recuperación y reversión de identidad. Ante un fallo
de la instancia aislada, detener el servicio nuevo y preservar volumen
y evidencia. Eliminar el CT requiere autorización específica.

Para el primer arranque, transferir esta carpeta versionada a
`/opt/infra-auth` y el instalador versionado de Docker al CT639 por
SSH estricto. Ejecutar `bootstrap-isolated.sh` con las direcciones
IPv4 verificadas de administración y CT610 y la ruta del instalador.
Instalar por separado el bundle nativo de métricas del template LXC.
Verificar la IP de administración antes de cargar nftables. Para
cambiar ACL después del alta, validar de nuevo su alcance y recargar
la unidad de firewall.
