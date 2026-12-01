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
