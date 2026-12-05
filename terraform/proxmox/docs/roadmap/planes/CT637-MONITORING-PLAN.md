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

## Regresión Profile B · issue #278 · DONE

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

El [PR #279](https://github.com/eduardo152030/mailerblend-platform-infra/pull/279)
se integró como `ece4da8bd530c30d801c3a28e68a7e11ef33777a`. La
[revisión independiente reforzada](https://github.com/eduardo152030/mailerblend-platform-infra/pull/279#issuecomment-7409177567)
aprobó `1ee8e5b0f21ec27b48274867fb3e07806a89d24c` y verificó que ambos commits
comparten el árbol `daa6616cedc53d4b8cca02b0399c98f99deeeb2e`. El propietario
aceptó los hallazgos/condiciones y autorizó expresamente el apply productivo.

Se copiaron únicamente `install.sh`, `install-config.json`, `node-cgroup.sh` y
`rollback-cpu-contract.sh` a `/opt/ct637-monitoring/qa/` mediante SSH estricto;
sus SHA256 coincidieron con el contenido revisado. El preflight descartó drift en
el instalador estándar, binario, unidades, firewall y cAdvisor; el dry-run de
Compose indicó `Container cadvisor Running`. La ejecución usó lock exclusivo y no
reinició CT637, Docker ni containerd.

El criterio corregido por la revisión es `lxc:cpu_contract:valid=4`: la regla
conserva la capacidad de la serie izquierda, no el booleano 1. Se exigieron un
solo conjunto `lxc_cpu_*`, contadores crecientes, `collector_success=1`,
`node_textfile_scrape_error=0`, frescura <=45 s y `lxc:cpu_usage:percent` presente.
También Fleet/Details mediante `verify-lxc-grafana.py`, salida de FIRING en
Alertmanager y RESOLVED aceptado por Telegram sin confundir API con recepción
humana, 600 s/21 muestras y repetición sin escrituras de configuración ni
recreaciones.

### Cierre productivo · 04/12/2026

- Apply `20261204T105414Z`: `configuration_writes=1`, limitado al productor CPU;
  `applications_touched=false` y cAdvisor permaneció en ejecución.
- Backup completo y hashes anteriores verificados en
  `/opt/ct637-monitoring/.rollback/cpu-20261204T105414Z`. Sus subdirectorios de
  contenido tienen modo 0700. Rollback disponible: ejecutar únicamente
  `rollback-cpu-contract.sh` con esa ruta si falla el productor; no recupera por
  sí mismo una CPU válida y exige verificación posterior.
- Prometheus: capacidad 4, contrato válido 4, una serie por métrica, éxito 1,
  error textfile 0, frescura dentro de 45 s y contadores crecientes. Grafana
  Fleet/Details PASS: 4 cores, 6442450944 bytes y 24 contenedores activos.
- `LxcCpuCollectorInvalid` dejó de estar activa en Alertmanager. El receiver
  Telegram aceptó el RESOLVED sin incremento de fallos; aceptación API PASS,
  recepción humana no confirmada independientemente.
- Observación 600 s/21 muestras PASS. Segunda ejecución `configuration_writes=0`,
  sin backup adicional ni recreaciones. Los 26 IDs, imágenes, arranques, estados y
  salud, los cuatro proyectos Compose y seis volúmenes quedaron idénticos a la
  línea base; CT637, Docker, containerd y cAdvisor conservaron identidad/arranque.
- Pruebas de la corrección: 18/18 unittest PASS, sintaxis de tres scripts PASS,
  `py_compile` y `git diff --check` PASS. Checks GitHub ausentes en el PR integrado.

Trazabilidad del cierre documental: rama `docs/ct637-cpu-contract-closeout`,
worktree `../mailerblend-platform-infra-ct637-cpu-closeout`, base e inicio de ronda
`ece4da8bd530c30d801c3a28e68a7e11ef33777a`. No se modificó código ni runtime en
esta ronda. Responsable de ejecución/rollback: propietario o agente autorizado;
ante impacto cruzado, detener, preservar evidencia y no usar restauraciones globales.
