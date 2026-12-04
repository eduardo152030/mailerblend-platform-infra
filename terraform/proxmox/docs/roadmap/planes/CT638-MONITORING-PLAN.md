# CT638 · Monitorización de sGTM

01/12/2026, Europe/Madrid. Fase 7 IN PROGRESS. Rama ops/sistenovo-monitoring,
worktree /tmp/mailerblend-sistenovo-monitoring, base 7eb37044. Continúa [#149](https://github.com/eduardo152030/mailerblend-platform-infra/pull/149).
El propietario autoriza Node, Blackbox, publicación Prometheus y el montaje
de solo lectura de /run/containerd/containerd.sock exclusivamente en CT638.
Validar CPU cgroup/LXCFS, métricas individuales, sondas HTTPS y catálogo previo.

## Resultado

01/12/2026, 15:45 CET. Los cuatro targets están UP en Prometheus.
Blackbox reutiliza http_2xx_strict, GET con TLS verificado y sin seguir
redirecciones. No se modificó el exporter Blackbox ni la sonda de Mailerblend.

| Target | Resultado |
|---|---|
| https://data.sistenovo.es/healthz | probe_success 1, HTTP 200 |
| https://data-preview.sistenovo.es/healthz | probe_success 1, HTTP 200 |
| Node Exporter CT638 | UP, 2 cores cgroup v2 y 2 GiB de RAM LXCFS |
| cAdvisor CT638 | UP; series individuales Serving y Preview |

Fleet y Details están provisionados en Grafana. Desde CT611, su datasource
principal devolvió un único CT638 en el inventario, cuatro `up=1` y dos
`probe_success=1`. La verificación se hizo contra el datasource y los
dashboards provisionados, sin sesión autenticada de navegador.

En el primer intento, el generador de cAdvisor montó también
`/var/run/docker.sock`; se detuvo el exporter y el propietario autorizó
ambos sockets de CT638 antes de reactivarlo. Ambos mounts tienen RW=false.
La revisión automática rechazó las primeras solicitudes de cambio de
firewall. Después el propietario autorizó específicamente TCP 8085 desde
CT610 (192.168.1.110). El filtro no acepta el DNAT de cAdvisor desde otros
orígenes. A4 conserva el acceso de CT109 a 18091/18092 y el rechazo desde PVE.
No se recrearon los contenedores sGTM.

## Reproducción y rollback

El YAML de inventario alimenta el renderizador `render_monitoring` de
`scripts/lxc_provisioning.py`, como en el [runbook de alta](../../runbooks/NEW-LXC-PROVISIONING.md).
Generar el bundle con los fragmentos Node/cAdvisor y desplegar únicamente en
CT638 con sus dos sockets aprobados. El fichero nftables forma parte de
`services/infra-sistenovo-edge/provision/`. Verificar con
`verify-new-lxc.py --cadvisor-via-prom` para leer cAdvisor desde su scraper.

La activación acotada usa `scripts/activate-monitoring-638.py` en CT610 con
el directorio config del PR y el helper de CT632–635. Guardó el backup
`/opt/infra-prom/.rollback/ct638-20261201T144508Z` y se verificó la copia
externa de los tres catálogos. Promtool validó la configuración y las reglas
antes del reload. El script conservó el estado UP de los targets previos.
La segunda aplicación confirmó 4 UP y no recargó.

Para revertir esta integración, restaurar los tres catálogos del backup
si su estado actual permite revertir sin perder entradas publicadas después,
retirar solo `rules/ct638-inventory.yml`, validar con promtool y recargar
Prometheus. El filtro anterior de CT638 se conservó como
`/root/sistenovo-sgtm-pre-monitoring.20261201.nft`. En una reversión aprobada,
restaurar el filtro, detener únicamente Node/cAdvisor del CT y conservar
los servicios sGTM.

## Sonda de carga GTM · DONE

01/12/2026. Seguir el [PR web #6](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/pull/6).
Rama ops/sistenovo-gtm-loader-probe, base 86b15e4b. Añadir la URL exacta del
loader y exigir HTTP 200 con GET, TLS verificado y sin redirecciones.
Conservar /healthz y el resto de targets.

19:14 CET. Amplify #85 SUCCEED para 845c5ac, y el HTML público contiene
la ruta /6r6A/. Blackbox config.check y Promtool PASS antes de recargar.
Nueva sonda con GET, TLS y HTTP 200 exacto, probe_success=1. Se conservaron
ambas sondas /healthz y los targets anteriores. Segunda activación
sin recarga; Grafana verificó cinco targets UP y tres sondas.
Backups: CT616 /opt/infra-blackbox/.rollback/gtm-loader-20261201T181440Z,
CT610 /opt/infra-prom/.rollback/ct638-20261201T181442Z y copia externa
del catálogo. Para revertir, retirar solo la fila nueva y el módulo
si no lo usa otro target, validar ambas configuraciones y recargar.
