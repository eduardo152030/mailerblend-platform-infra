# Higiene de disco de Proxmox

Rama `ops/proxmox-disk-hygiene`, worktree `/tmp/mailerblend-proxmox-disk-hygiene`,
base `861d919dc8e657c3452151d3befa54d69fd94a03`.
[PR #410](https://github.com/eduardo152030/mailerblend-platform-infra/pull/410).

El incidente de CT 637 motiva retención segura, caché compartida, límites de
logs y temporales, y validación posterior. El alcance es código y CI local
al repositorio. La aceptación exige pruebas sintéticas sobre releases
referenciadas, estado ajeno, fallo de salud y presión de disco. El despliegue
y la comprobación en CT 637 se harán mediante el flujo IaC aprobado.

## Evidencia local y aceptación pendiente

- Se identificaron diez archivos de providers versionados bajo `.terraform/`.
  La entrega retira esas entradas y añade una aserción del índice en CI.
- Siete pruebas de almacenamiento y temporales aprobadas. Compose se validó
  con valores sintéticos. Terraform inicializó con lockfile de solo lectura y
  validó con un `TF_DATA_DIR` vacío y los tres providers enlazados a la caché.
- El inventario generado presenta una diferencia que también falla en el
  checkout base. Una prueba independiente de PromQL requiere la copia
  privada de `promtool` ausente en este entorno.
- Pendiente de CI y de aceptación en CT637 mediante el flujo IaC aprobado.
  Las releases históricas requieren inventario de datos y referencias antes
  de ampliar la limpieza a árboles sin sello.

## Ronda review-01

Base `9026393ae26dddf982399208781e0f1b30557356`. Resolver los cinco puntos de
la [revisión independiente](https://github.com/eduardo152030/mailerblend-platform-infra/pull/410#pullrequestreview-6312063583)
en la misma rama. Validar límites, conservación de referencias, cobertura de
inventario y plan de recuperación. El despliegue generalizado queda fuera de
esta ronda.

- P1. Presupuesto bajo flock y prueba de conservación por lockfile y enlace.
  Terraform valida con directorio de datos vacío y reutiliza el provider bpg.
- P2. Simulación de 22 candidatos fallidos, retención de activa y rollback,
  reintento concurrente, rechazo de cambios y recuperación de staging.
- P3. 28 CT con perfil y cobertura contrastada en test. Integración en SSH
  bootstrap, despliegues comunes de servicio y reconciliación de notificaciones
  QA. Los CT existentes quedan pendientes de aplicación efectiva.
- P4. Configuración de GC nativo comprobada con `dockerd --validate`.
  La activación en CT requiere reinicio aprobado y recreación por Compose.
- P5. Inventario histórico y simulación por huella y manifiesto revisado.
  El manifiesto vacío preserva el entorno hasta su clasificación operativa.

Validación local de la ronda: 13 pruebas de almacenamiento, 10 de bootstrap
SSH, 5 de distribución OCI, Bash, YAML/JSON/Python, Compose y Terraform.
Los fallos de inventario y promtool se reprodujeron en el checkout principal.
No se dispone todavía de mediciones antes/después, rollback real ni segunda
aplicación en CT637. La revisión de este SHA y la aceptación operativa son
pasos separados.

## Ronda review-02 y aceptación CT637

Base `a1a2c9e421f2048f313bebfa9e6399184de5aa06`.
[Segunda revisión independiente](https://github.com/eduardo152030/mailerblend-platform-infra/pull/410#pullrequestreview-6313113863).
El propietario autoriza la aceptación de CT637. La activación que pueda
interrumpir otros proyectos requiere la aprobación específica de la regla 13.

- Bloqueo: mantener flock exterior durante monitorización y recuperación.
  Prueba con Docker simulado y timeout, incluida comprobación de exclusión.
- CI: el `git archive origin/main` en `861d919d` reproduce la diferencia en
  `lxc-notes.json`. La regeneración aislada atribuye la diferencia de ese
  archivo a CT640, fuera del alcance de CT637.
- Baseline real: 12.615.421.952 bytes usados en CT637, 256.249.856 en releases,
  68.087.808 en providers del árbol legado, 65,6 MiB de journal, 2.592.768
  bytes en /tmp, 86 imágenes (6,973 GB), caché BuildKit 526,9 MB y 11
  volúmenes. PVE raíz 24.619.409.408 bytes usados, local-lvm 77 % por
  `pvesm status`. Runner 38.259.400.704 bytes usados y caché de prueba
  Terraform 64.708.608 bytes asignados.
- Rollback inicial: release `76c0be7e40089bcc382dd2c58d1cf8f4902d697e`,
  tag `eva-agent-notifications:qa-76c0be7e4008`, ID
  `sha256:91619852a08a40975f1a46b9209996dd8dfa773240fe00ab78b56045670f7685`.
  La publicación fija el source legado en previous antes de mover source.
  El lifecycle restaura el tag en el env compartido y verifica el ID
  efectivo de agent-api, worker y mock-telegram.
- Dry-run real: el único árbol de release histórico es el activo. Hay
  certificados y configuraciones de pruebas, árboles de código y evidencias
  en los temporales inspeccionados. Se conservan por falta de prueba de
  baja y el manifiesto permanece vacío. `LiveRestore=false` con 30
  contenedores en marcha delimita el impacto de reiniciar Docker.

<!-- AGENT_NOTIFICATIONS_INTENT_BEGIN -->
{"telegram_notifications":{"requested":true,"events":["TASK_COMPLETED","TASK_BLOCKED"],"detail":"summary","periodic":false,"acceptance_required":true}}
<!-- AGENT_NOTIFICATIONS_INTENT_END -->

## Activación controlada de Docker en CT637

El propietario autorizó explícitamente la ventana de Docker en CT637. El
lifecycle toma un inventario de IDs y volúmenes, arranca primero bases y Redis
y después restaura el resto de los 30 contenedores previos. Los dos fixtures
detenidos quedan detenidos. El piloto no requiere instalar Buildx para
comprobar si el constructor integrado del Engine está disponible.
