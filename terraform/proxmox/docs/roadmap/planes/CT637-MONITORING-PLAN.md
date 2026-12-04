# CT637 · Monitorización Sistenovo QA

01/12/2026, Europe/Madrid. Fase 7 IN PROGRESS. Worktree
`/tmp/mailerblend-ct637-monitoring`, rama `ops/ct637-monitoring`, base `ab51ed11`.
Continúa [#150](https://github.com/eduardo152030/mailerblend-platform-infra/pull/150).
El propietario autorizó agregar CT637, los dos sockets Docker/containerd en
solo lectura y TCP 8085 exclusivamente desde CT610. CT637 no tenía exporters
ni catálogo Prometheus. La IP 192.168.1.74/24 es DHCP observada, no reservada.

## Resultado

01/12/2026, Europe/Madrid. Node y cAdvisor UP en Prometheus. Verificador de
Grafana PASS desde el datasource real para Fleet Overview y LXC Details:
3 cores cgroup v2, 3 GiB de RAM y 11 series de contenedor (10 de QA y cAdvisor).
CT638 conserva sus cuatro targets UP, incluidas las dos sondas Blackbox.
Prueba de TCP 8085 positiva desde CT610 y negativa desde PVE. Los sockets de
Docker y containerd tienen RW=false.

Incidencia del primer apply: la llamada a restart de la unidad de firewall
propagó una parada a Docker por la nueva dependencia. Los diez contenedores
de QA se recuperaron en el mismo CT con docker start, sin recreación. Preview
requirió un segundo intento tras iniciar sus upstreams. QA 18095 y 18096
respondieron HTTP 200. Se corrigió el instalador para iniciar una unidad
nueva con start y aplicar las reglas de una unidad activa directamente con
nft. La segunda ejecución dio cero escrituras y conservó PID Docker y los
11 IDs. Se verificaron nuevamente los HTTP 200 y las 11 series.

## Aplicación y rollback

El bundle reutiliza render_monitoring, con la concesión del inventario
monitoring.scrape_ip aplicada a service.ip solo en la copia del bundle.
No modifica la configuración DHCP. El instalador versionado se ejecuta en
CT637 después de verificar identidad, IP y disponibilidad de ambos sockets.
Guardar la evidencia de verify-new-lxc.py --cadvisor-via-prom.

En CT610, activate-lxc-monitoring.py consumió ese recibo, validó promtool y
conservó los targets previos. Backup interno
`/opt/infra-prom/.rollback/ct637-20261201T145338Z` y copia externa comprobada
en .runtime/ct610-pre-ct637.tar. La segunda aplicación no recargó.
Para revertir, retirar solo las dos filas CT637 y su regla, o restaurar el
backup si no hay entradas posteriores. Validar promtool y recargar.
Para retirar el exporter, detener solo cAdvisor y Node/TCPU de CT637.
Retirar la dependencia de Docker y ejecutar daemon-reload antes de retirar
la unidad y la tabla inet ct637_monitoring. Evitar reiniciar Docker.

El [runbook de alta](../../runbooks/NEW-LXC-PROVISIONING.md) y el
bundle generado exigen ahora el recibo de cierre de Prometheus y Grafana.
La concesión DHCP debe permanecer vigente para que 192.168.1.74 siga usable.

## Regresión Profile B · issue #278 · IN PROGRESS

[PR #279](https://github.com/eduardo152030/mailerblend-platform-infra/pull/279).

04/12/2026 (Europe/Madrid), Fase 7. Rama `fix/ct637-cpu-contract`, worktree
`../mailerblend-platform-infra-ct637-cpu-contract`, base e inicio de ronda
`98e93db33b8b7eab783f33ebe88ac7c14728d430`. La alerta
`LxcCpuCollectorInvalid` comenzó a las 22:26:51 CET del 03/12/2026.

### Causa raíz y alcance

Profile B dejó CT637 con 4 vCPU, 6144 MiB y 2048 MiB de swap y lo reinició el
03/12/2026 a las 21:23 UTC. El bundle instalado el 01/12 conservaba 3 vCPU y
3072 MiB: el helper exigía tres líneas `cpuN` y publicaba capacidad 3. Al ver
cuatro, `lxc-cpu.service` terminó con status 2 en cada disparo del timer. Node
Exporter, cgroup v2, identidad y permisos de `nobody` eran correctos; el
textfile quedó congelado y Prometheus mantuvo `up=1` sin contrato válido.

Solo se corrigen el bundle y el productor CPU de CT637. No se cambian targets,
reglas, umbrales, aplicaciones, Docker daemon, bases, redes, volúmenes ni otros
CT. No se usa CPU física ni se convierte ausencia en cero.

### Implementación local

- `install-config.json` y `node-cgroup.sh` se generan con `render_monitoring`
  desde el inventario vigente, aplicando `monitoring.scrape_ip` solo a la copia.
- `install.sh` crea un respaldo privado cuando hay diferencias, sincroniza esos
  dos artefactos y delega en el instalador estándar ya existente.
- `rollback-cpu-contract.sh` restaura exclusivamente el productor anterior;
  no contiene operaciones Docker, PVE ni de aplicaciones.
- Las pruebas comparan los archivos con un render nuevo, ejecutan cgroup v2 con
  cuatro CPU, exigen fallo cerrado con tres y comprueban las guardas.

### Puertas y verificación de producción

El despliegue está pendiente de PR, revisión independiente y aceptación explícita
del SHA final de riesgo alto. Tras esa autorización se copiarán únicamente los
cuatro archivos de `monitoring/` a `/opt/ct637-monitoring/qa/` mediante SSH
estricto y se ejecutará `install.sh`. No se reiniciará CT637 ni Docker.

Verificar identidad/4 vCPU, un solo conjunto `lxc_cpu_*`, contadores crecientes,
`collector_success=1`, `node_textfile_scrape_error=0` y frescura <=45 s; después
`lxc:cpu_contract:valid=1` y `lxc:cpu_usage:percent` en Prometheus, Fleet/Details
mediante `verify-lxc-grafana.py`, retirada de FIRING en Alertmanager y RESOLVED en
Telegram. La aceptación API no se presentará como recepción humana. Observar
600 s/21 muestras, repetir el instalador sin escrituras ni recreaciones y comparar
salud/identidades de Sistenovo, LSS, rehearsal, cAdvisor y monitorización.

Si falla el productor, ejecutar únicamente `rollback-cpu-contract.sh` con el
respaldo emitido por el instalador; conservar la alerta y diagnosticar. Si hay
impacto cruzado, detener el paso, preservar evidencia y no usar restauraciones
globales. Responsable de ejecución y rollback: propietario o agente expresamente
autorizado para el SHA y la ventana.
