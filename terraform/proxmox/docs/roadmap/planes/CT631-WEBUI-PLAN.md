# Fase 7 · CT631 bajo demanda · 15/12/2026

Fase B aprobada. Rama `ops/ct631-on-demand`, worktree `/tmp/ct631-demand`, base `cefb836da89175e197963f7b07c0bd9b592e1e14`.
Verificar Docker sin arrancar WebUI. Mantener la sonda y limitar la excepción a
`infra-webui-0`. Validar con promtool, respaldar los dos archivos de CT610,
aplicar y recargar por HUP. Ante fallo restaurar ambos y repetir HUP.
Comprobar reglas, sonda y CT630. Sin cambios en el LLM ni en aplicaciones.

Antes de cada ventana de uso cambiar `expected_active` a true en el inventario
y publicar la etiqueta correspondiente en el catálogo de CT610. Al terminar,
volver a false. Así, incluso si desaparece el contenedor durante la ventana,
el fallo genera WARNING tras dos minutos. Fuera de ventana se sigue midiendo
la salud. La ventana es explícita e independiente del estado de Docker.

## Comprobaciones

Desde `services/infra-prom`, ejecutar `promtool test rules tests/webui.yml`.
PASS local con v3.12.0 para reposo, fallo durante uso, recuperación, CT630
y catálogo sin etiqueta. El inventario reproduce el destino de WebUI.
Publicar primero las reglas y después el catálogo de destinos. La falta de
etiqueta conserva CRITICAL. Verificar que la sonda sigue presente en CT610.

[PR #436](https://github.com/eduardo152030/mailerblend-platform-infra/pull/436) · desplegado, pendiente de revisión.

## Ejecución del 15/12/2026 · Europe/Madrid

Base de la ronda `03e05c5fec70b4b308ebd344898db617e0fdd9fa`.
WSL2 ejecutaba como jainer. Forzar ese usuario remoto omitía el usuario root
de los alias. Revisar `ssh -G` y los Include según el [runbook de acceso](../../runbooks/NEW-LXC-PROVISIONING.md).
Ambos alias heredaban UserKnownHostsFile=/dev/null. Conservar BatchMode=yes
y StrictHostKeyChecking=yes y seleccionar un almacén verificado por comando.
Para infra-prom sirvió ~/.ssh/known_hosts. Para infra-webui se usó un fichero
temporal con la clave pública obtenida por consola PVE estricta tras cotejar
VMID, nombre e IP. Sin cambios en la configuración SSH del propietario.

Docker registró salida 0 de WebUI el 14/12 a las 11:48:16 CET, sin OOM.
No se identificó quién lo detuvo. CT610 coincidía con la base del PR.
Respaldo de reglas y catálogo en `/opt/infra-prom/backup-ct631-XbA4aq9A`.
Hashes aplicados idénticos al PR, promtool correcto y HUP sin reinicio.

A las 10:31:50 CET ambas reglas estaban sanas. WebUI conservó probe_success=0
con expected_active=false y dejó de alertar en Prometheus y Alertmanager.
CT630 mantuvo probe_success=1 y HTTP 200. Sin prueba de recepción en Telegram.
