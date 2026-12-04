# infra-auth · servicio oficial centralizado de autenticación e identidad

## Estado productivo vigente

CT639 (`infra-auth`) es la autoridad productiva centralizada de identidad para
CRM y EVA y el servicio obligatorio para nuevas aplicaciones compatibles, según
la [regla 14](../../.clinerules/14-centralized-authentication.md). Ejecuta GoTrue
v2.197.0 y PostgreSQL 16.11 dedicado en `192.168.1.75/24`. CT109 publica
únicamente las cinco rutas aprobadas hacia CT639:18090; CT632 proporciona SMTP
con STARTTLS y CT610 recoge exporters y la sonda privada. La entrega SMTP externa
permanece **NOT VERIFIED**, con riesgo aceptado por el propietario.

La [guía oficial de integración y operación](../../docs/runbooks/INFRA-AUTH.md)
define endpoint, rutas, sesiones, JWT, recuperación, aprovisionamiento privado,
seguridad, QA y onboarding. No uses las instrucciones históricas de esta página
para modificar el servicio actual.

El contrato vigente se deriva de [Compose base](compose.yml), su
[overlay productivo de corte](compose.cutover.yml), el
[inventario actual](../../inventory/services/infra-auth.yml), la
[ficha CT639](../../docs/inventory/639-LXC-INVENTORY.md) y los artefactos
versionados de CT109. El contrato productivo prevalece sobre las observaciones
históricas de inventario y sobre el perfil aislado inicial.

## Trazabilidad de producción

- [#188](https://github.com/eduardo152030/mailerblend-platform-infra/issues/188)
  conmutó los consumidores; [PR #270](https://github.com/eduardo152030/mailerblend-platform-infra/pull/270)
  registró la observación y aceptación del corte.
- [#189](https://github.com/eduardo152030/mailerblend-platform-infra/issues/189)
  retiró el GoTrue legado; [PR #271](https://github.com/eduardo152030/mailerblend-platform-infra/pull/271)
  dejó la operación y custodia aprobadas.
- [PR #273](https://github.com/eduardo152030/mailerblend-platform-infra/pull/273)
  registró el cierre operativo final y del
  [EPIC #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183),
  que está completado y no debe reabrirse para integraciones nuevas.
- La evidencia de ejecución está en [#188](../../docs/roadmap/planes/INFRA-AUTH-188-EXECUTION.md)
  y [#189](../../docs/roadmap/planes/INFRA-AUTH-189-RETIREMENT.md).

## Referencia histórica: despliegue inicial aislado

Lo que sigue conserva la evidencia del alta aislada anterior al corte. Describe un
perfil con Mailpit, red interna, secretos sintéticos y sin CT109/CT632; **no es el
estado ni el procedimiento productivo actual**. El seguimiento de backup #250
conserva su condición diferida. Cualquier operación real requiere alcance,
revisión y autorización propios.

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
15 minutos siguen sin demostrarse. La prohibición histórica de activar
tráfico real o ejecutar #188 quedó superada por el corte aceptado; no
autoriza a activar backup ni a modificar el servicio sin un alcance nuevo.
Ante un fallo, detén el paso afectado, preserva volumen y evidencia y
sigue el procedimiento productivo aprobado. Eliminar el CT requiere
autorización específica.

Para el primer arranque, seguir el [procedimiento de CT639](../../docs/roadmap/planes/INFRA-AUTH-639-ISOLATED-EXECUTION.md).
El instalador compartido prepara Docker. El bootstrap de esta carpeta
solo aplica la ACL de infra-auth, sus secretos sintéticos y sus unidades.
Se ejecuta por fases `--firewall` antes de publicar cAdvisor y
`--start` después del install-monitoring estándar. Ambos comandos
reciben las IPv4 verificadas de administración y CT610.
