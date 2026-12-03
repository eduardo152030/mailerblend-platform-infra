# Fase 7 · Alta aislada CT639 (#185)

3 de diciembre de 2026, Europe/Madrid. [Issue #185](https://github.com/eduardo152030/mailerblend-platform-infra/issues/185)
· [Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183).
Rama `feat/infra-auth-isolated-639`, worktree `/tmp/infra-auth-isolated-639`,
base `d9d5cf739b007c989cd090fc159ad36002756830`.
[ADR](INFRA-AUTH-ADR-PROPOSAL.md) · [Investigación histórica](INFRA-AUTH-185-DEPLOYMENT-READINESS.md).

El propietario autorizó provisionar exclusivamente CT639 y comenzar el
servicio aislado tras revisión reforzada y aceptación final de SHA y plan.
Se difieren el respaldo externo y PITR operacional a [#250](https://github.com/eduardo152030/mailerblend-platform-infra/issues/250).
Inventario aprobado: Debian 12, 2 vCPU/2048 MiB/512 MiB/12 GiB local-lvm,
vmbr0 DHCP, MAC 02:4D:42:00:06:39. GoTrue v2.197.0 y PostgreSQL 16.11.
No reservar una IP fija. Confirmar el lease tras el alta. Estabilidad
de IP y recuperación real siguen como puertas de #188.

1. Revalidar VMID, MAC, capacidad y acceso. Preparar plan privado de
   alcance único. Comprobar create CT639 y ausencia de modificaciones,
   eliminaciones o recreaciones. Registrar el hash y el SHA de
   implementación sujetos a revisión.
2. Una vez aceptados, aplicar exclusivamente ese plan. Descubrir por
   SSH estricto a PVE la concesión del CT, cotejar MAC, gateway y rutas,
   probar SSH del propietario y registrar la IP.
3. Preparar Docker y nftables según el [runbook de alta](../../runbooks/NEW-LXC-PROVISIONING.md)
   y aplicar el [servicio](../../../services/infra-auth/README.md)
   con secretos sintéticos. Instalar únicamente health, métricas y
   exportadores autorizados. Perfil base sin backup externo y con WAL
   local y durabilidad normal de PostgreSQL.
4. Verificar límites, Docker, ambos healthchecks, login/refresh/revocación,
   Mailpit, volumen persistente tras reinicio y red interna sin acceso a
   PostgreSQL de CT618. Verificar visibilidad de monitorización, segunda
   aplicación de Compose y plan repetido sin cambios no deseados.
5. Conservar evidencia y cerrar #185 solo con aceptación de CT real.
   #187 es exclusivamente compatibilidad no productiva tras esa
   aceptación. Si falla el alta, detener infra-auth y preservar datos.
   No destruir el CT ni activar tráfico real.

## Plan y preflight de esta ronda

Terraform 1.14.3 / bpg 0.94.0, estado de operación leído sin apply
y TLS verificado. Plan real acotado: una creación de CT639, cero updates y
cero deletes, sin bind. SHA256
`26792b2460f0c2e01c23e1bf85cbe73532e4d77349fbc932d1061f01c2de26cb`.
Binario y variables en staging privado fuera de Git. Estado de
operación sin cambios.
PVE confirmó VMID libre, cero colisiones de MAC, plantilla Debian 12,
22.465 MiB disponibles, 9.581 MiB libres de swap, thin pool al 68,94 %
de datos y 2,82 % de metadatos. Revalidar justo antes del apply.

Plan final usa el flujo de sesión efímera del runbook para la guarda
keyctl de PVE 8.3 y el estado de operación, con API autenticada
comprobada y sin credenciales persistidas en Git. Antes de aplicar,
verificar nuevamente el hash, SHA, estado y VMID, renovar la sesión
efímera y usar el mismo binario con TLS verificado. El wrapper legado
que genera y aplica otro plan en un paso queda fuera de esta aceptación.

Base reconciliada: `9e587283b23dc1d658cf0988240abe87ac222ba4`.
El plan anterior se sustituye por el de esta ronda.

## Resultado de alta y convergencia · 3 de diciembre de 2026

#251 integrado en `4742a407a00efd70004a44d1dc5dc1f82a302dfc`. El
plan aceptado añadió CT639 exclusivamente. PVE verificó Debian 12,
2 vCPU/2048 MiB RAM/512 MiB swap/12 GiB local-lvm, modo no privilegiado,
MAC aprobada y DHCP `192.168.1.75/24`. El bootstrap versionado verificó
la llave SSH del propietario mediante identidad obtenida desde la
consola PVE confiable. La concesión es observada, no reservada.

El segundo plan inicial solo quitaría la etiqueta automática de IP
de PVE. Se registra la IP observada en el inventario manteniendo DHCP
para converger sin apply correctivo. El Debian nuevo carece de Docker.
El instalador existente se amplía de forma acotada para aceptar
infra-auth. El bootstrap de servicio versionado prepara secretos
sintéticos, ACL nft, unidades y Compose. La ejecución queda pendiente
de revisar y aceptar el SHA de esta nueva automatización.

Con la IP observada declarada, el plan dirigido posterior verificó
cero acciones. La ficha generada sigue basada en su captura histórica;
la evidencia de creación vigente está en este plan. Sin apply de
reconciliación ni ejecución del bootstrap ampliado.

## Reconciliación con el alta estándar · revisión #255

Fuentes: [runbook de alta](../../runbooks/NEW-LXC-PROVISIONING.md),
[declarante de ejemplo](../../../examples/new-lxc/docker-service.yml),
[alta](../../../scripts/new-lxc.py), [render](../../../scripts/lxc_provisioning.py),
[Notes](../../../scripts/generate-lxc-inventory.py), [SSH](../../../scripts/bootstrap-new-lxc-ssh.py),
[instalador Docker](../../../scripts/knowledge-platform/install-docker.sh),
[recuperación AppArmor](../../../scripts/knowledge-platform/apparmor-exception.py)
y [verificador](../../../scripts/verify-new-lxc.py).
Comparados los inventarios de CT633/634/635 y CT638. El flujo Knowledge
documenta las altas Debian, Docker y recuperación condicionada. CT638
es la referencia reciente: [run](../../../services/infra-sistenovo-edge/provision/run.sh),
[prepare](../../../services/infra-sistenovo-edge/provision/prepare.sh),
[start](../../../services/infra-sistenovo-edge/provision/start.sh) y
[activación de monitorización](CT638-MONITORING-PLAN.md).
Historial de referencia: `576e2c71`, `fb6a2d02`, `ba99819f`,
`7eb37044` y `ab51ed11`.

| Control | Estado | Evidencia previa a la activación |
|---|---|---|
| Declaración | PASS | YAML del módulo común, VMID/MAC/DHCP y lease observado. |
| Template | PASS | Plan #251 usa template Debian 12, lectura del CT confirma 12.12. |
| Terraform | PASS | Apply #251 de un create. Plan posterior con lease versionado: cero acciones. |
| SSH bootstrap | PASS | Recibo del bootstrap del módulo, llave obtenida por PVE y nueva conexión estricta al lease. |
| Prerrequisitos Docker | PASS | Lectura CT639: Debian 12, cgroup2fs, cpu.stat legible, nft, Python y OpenSSL disponibles. |
| Instalación Docker | MISSING | Docker ausente. Compartido con las altas de referencia. Se añade solo el hostname al instalador. |
| Nesting y keyctl | PASS | `pct config 639` confirma `keyctl=1,nesting=1`, no privilegiado. |
| AppArmor recovery | NOT APPLICABLE | Sin intento de arranque Docker ni error runc que califique. |
| Aplicación | MISSING | Unidad inactiva, GoTrue/PG sin desplegar. |
| Node Exporter | MISSING | Unidad inactiva y sin escucha 9100. |
| CPU cgroup | MISSING | Fuente disponible, timer inactivo y ninguna muestra acreditada. |
| cAdvisor | MISSING | Docker ausente y sin escucha 8085. |
| Prometheus | MISSING | Sin target CT639 en los catálogos versionados consultados. Falta prueba de scrape real. |
| Blackbox HTTP | NOT APPLICABLE | Health GoTrue es interno al bridge; este alcance carece de endpoint HTTP host. Usar health y textfile de Node. |
| Grafana Fleet y Details | MISSING | Sin recibo de scrape ni comprobación de datasource para CT639. |
| Alerting | MISSING | Sin activación, umbrales ni entrega real verificados. |
| Inventario y Notes operativos | DEVIATION | La captura generada conserva la etiqueta histórica de no desplegado. Actualizar con recibo tras verificar. |
| Idempotencia de despliegue | MISSING | Sin segunda ejecución en el CT. La prueba CI es sintética. |

### Orden autorizado para la siguiente ejecución

1. Confirmar lease y SHA. Transferir el instalador compartido versionado
   y ejecutarlo con `infra-auth` por SSH estricto. Comprobar Engine,
   containerd y Compose contra sus pines. Cargar solo la ACL de la app
   mediante `bootstrap-isolated.sh --firewall IP_ADMIN IP_CT610`.
   Confirmar otra sesión SSH. Como en CT638, limitar 8085 antes de DNAT y exigir la
   unidad de firewall mediante el drop-in de Docker antes de publicar
   cAdvisor. Verificar el orden efectivo y que un fallo en la carga
   de la ACL impide arrancar Docker.
   Node 9100 admite el CT610 y la IP administrativa que usa el verificador.
2. Generar en staging privado el bundle Docker estándar con
   `lxc_provisioning.render_monitoring`, desde el YAML real, y su
   manifiesto de hashes. Transferir solo ese bundle. Ejecutar su
   `install-monitoring.py --confirm-new-ct 639 --approve-containerd-socket`
   únicamente con permiso para `/var/run/docker.sock` y
   `/run/containerd/containerd.sock`, ambos ro. El instalador conserva
   el Node Exporter nativo, CPU cgroup y cAdvisor del template común.
3. Ejecutar `bootstrap-isolated.sh --start IP_ADMIN IP_CT610`. Usar
   recuperación AppArmor compartida solo ante el runc documentado y
   después de validar sus guardas. Si ya hay cargas Docker en
   ejecución, detener el avance y evaluar las condiciones del runbook.
   Verificar auth sintética, persistencia, aislamiento y segunda aplicación.
4. Ejecutar `verify-new-lxc.py --cadvisor-via-prom` con el bundle
   y recibo. Usar candidatos de activación aditivos en jobs existentes,
   con respaldo y rollback de su configuración, promtool y permiso de
   recarga. Seguir `activate-lxc-monitoring.py` y
   `verify-lxc-grafana.py --ct 639 --service infra-auth --docker --probes 0`.
   Verificar filesystem, RAM, métricas por contenedor, Fleet, Details,
   alerta y resolución. No editar dashboards ni targets de otros CT.
5. Con el recibo y la aceptación, refrescar Notes con el flujo común
   y plan dirigido, con cambio de descripción únicamente si procede.
   Cerrar #185 tras salud, estabilidad y convergencia. Continuar #187.

## 3 de diciembre de 2026 · Ejecución estándar de CT639

- PR #255 integrado en `1c3978f8e24738c95312cae346e427afba779a31`.
  Docker 29.9.3, containerd 2.4.2 y Compose 5.7.1. El arranque de cAdvisor
  devolvió `net.ipv4.ip_unprivileged_port_start: permission denied`.
  Se aplicó la recuperación AppArmor documentada solo a CT639 y el
  instalador estándar completó el alta.
- GoTrue v2.197.0, PostgreSQL 16.11, Mailpit y cAdvisor sanos. Login
  sintético, rotación del refresh, logout, revocación y persistencia de
  la identidad tras reiniciar PASS. PostgreSQL dedicado en red interna
  Docker sin ruta por defecto. GoTrue y PostgreSQL sin puertos publicados.
- Verificación estándar PASS a las 19:03:59 UTC. DHCP 192.168.1.75/24,
  2 vCPU, 2048 MiB RAM, 512 MiB swap y 12 GiB. Node Exporter 1.10.2,
  CPU cgroup v2 textfile y cAdvisor 0.60.6 con sockets Docker y containerd
  montados ro. El ACL de cAdvisor está activo antes de Docker y permite
  el acceso desde CT610.
- CT610 validó con promtool y añadió dos targets UP. Grafana Fleet y
  Details PASS, cuatro contenedores observados, CPU válida y una entrada
  de inventario. Root FS 12.573.614.080 bytes y uptime PVE 382 s
  observados a las 20:09 CET. Blackbox HTTP no aplica.
- Segunda aplicación de servicio y exporters PASS sin recreaciones,
  con cero escrituras de configuración en el instalador. Segunda
  activación en CT610 PASS sin cambios ni recarga.
- Prueba controlada `ct639-standard-20261203`, basada en CPU real,
  enrutada a `telegram`. Contador de envíos +1 en FIRING y +1 en
  RESOLVED, contador de errores +0 en ambas transiciones. Regla
  temporal retirada y targets previamente UP preservados. Sin alertas
  activas de CT639 tras la prueba. El propietario confirmó la recepción
  de FIRING y RESOLVED.
- Plan Terraform dirigido por TLS verificado después del despliegue:
  cero acciones de recursos. El output `services` detectó la IP DHCP.
  El plan separado de Notes modifica solo `description` de CT639.
  SHA256 `1bfd033fff05eb1980976e9f735aacba940b8a32c83422f3e0e866d50e86e662`.
  El propietario autorizó aplicar este binario si conserva su hash y vigencia.
- #185 sigue IN PROGRESS hasta integrar la evidencia y verificar Notes en PVE. #187 se inicia después de la aceptación de #185.

## Cierre de #185 · 3 de diciembre de 2026, Europe/Madrid

PR #257 integrado en `dad5a41aae87404c34d14560cf24fb2dc63d36b0`.
El binario aprobado y revalidado aplicó cero altas, un cambio de
descripción de CT639 y cero bajas. La lectura de PVE coincidió con el
plan. El plan dirigido posterior arrojó cero cambios de recursos y de
outputs. [#185 cerrado](https://github.com/eduardo152030/mailerblend-platform-infra/issues/185).
[Validación de consumidores #187](INFRA-AUTH-187-CONSUMER-VALIDATION.md) iniciada.
