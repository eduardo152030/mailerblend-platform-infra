# Higiene de disco de servicios y CT Proxmox

Este contrato se aplica a los servicios gestionados en `terraform/proxmox`.
Los cambios de almacenamiento y despliegue pasan por Git, revisión y el flujo
IaC autorizado para el CT. CT 637 es el primer candidato de validación porque
acumuló unos 12 GiB de providers en releases de notificaciones, además de
temporales de LSS y journal. La inspección de Git confirmó que
`git archive` incluía providers binarios versionados en `.terraform/`.
El estándar retira esos archivos del índice, excluye datos de ejecución de
los archivos de despliegue y comprueba el índice en CI.

## Releases y almacenamiento

- Usar un directorio dedicado `releases/<sha-completo>` para árboles de código
  inmutables. Mantener el estado, los secretos, las evidencias, los artefactos
  mutables y los volúmenes en directorios separados o volúmenes con nombre.
  Los binds de código deben ser de solo lectura.
- Usar `scripts/release-storage.py` para publicar desde un archivo Git de
  confianza. El helper comprueba espacio antes de extraer, prepara el árbol
  en el mismo filesystem, registra su inventario y cambia `source` de forma
  atómica. Un nuevo candidato no cambia `active`.
- Tras verificar el servicio, pasar la release a `active` y preservar
  `previous`, `source`, los enlaces de fijación del directorio del servicio
  y toda release referenciada. Conservar otras dos releases por defecto
  según fecha de publicación. Versionar cualquier excepción en el despliegue
  con `IAC_RELEASE_KEEP` o `--keep`, con un mínimo de una adicional.
- Pasar `--docker` para servicios Docker. El recuento incluye contenedores
  detenidos, binds, rutas Compose y volúmenes locales. El helper comprueba
  además procesos y montajes visibles en el CT. Ejecutar con visibilidad de
  los procesos del CT y serializar despliegues y uso de releases en el
  lifecycle. Si una inspección falla, se detiene la limpieza.
- Solo son candidatos los árboles publicados por el helper cuyo inventario
  sigue intacto. Los directorios anteriores al estándar, modificados o sin
  procedencia verificable se conservan. Antes de recuperar ese espacio,
  registrar el inventario exacto, referencias y clasificación de datos en
  un cambio IaC revisado. Quedan prohibidos el borrado de releases activas,
  el borrado de volúmenes de datos, `compose down --volumes` como limpieza
  y los `docker system prune` o `docker volume prune` indiscriminados.
- En CT 637, `qa-push.sh` publica el candidato, `lifecycle.sh build --commit SHA`
  crea su imagen, `up` verifica y activa, y `retain` aplica la misma política
  durante mantenimiento. El rollback conserva la release anterior y
  requiere desplegar su imagen/Compose versionados y repetir la verificación.
  Los deploys que actualizan un directorio fijo no generan historial de
  releases. Conservan sus procedimientos de recuperación.

## Terraform y CI

Ejecutar Terraform desde el checkout IaC o desde un módulo aislado fuera de
`releases/` mediante `make init`, `make validate` o `scripts/terraform-cached`.
La caché por usuario está en
`${XDG_CACHE_HOME:-$HOME/.cache}/mailerblend/terraform-providers`. Un runner
puede fijar `TF_PLUGIN_CACHE_DIR` a una ruta absoluta externa al checkout de
aplicación. Compartir la caché entre módulos de la misma identidad y
serializar acceso con el wrapper. Cada módulo conserva su lockfile y datos
de inicialización propios. Una instalación antigua con providers copiados
requiere reinicialización en el directorio IaC antes de retirar esos datos.
No configurar la caché como mirror ni incorporar `.terraform`, estados o
planes al paquete de releases.

CI restaura la caché por plataforma y hash de lockfile y ejecuta
`init -backend=false -input=false -lockfile=readonly` y `validate`. No
necesita credenciales Proxmox para estas comprobaciones.

## Cobertura y adopción

El [inventario de higiene](../../inventory/disk-hygiene.json) declara el
perfil de cada CT. El flujo de nuevos LXC empaqueta el perfil en el bundle y
lo aplica tras la verificación SSH. Para un CT existente, el paso
`scripts/install-ct-disk-hygiene.sh --check DESTINO SERVICIO` comprueba
convergencia y `--apply` la reconcilia mediante la identidad aprobada. Los
deploys genéricos incluyen ese paso y CT637 lo ofrece en el lifecycle
con `reconcile-storage`, rodeado de verificaciones de salud. El
instalador verifica hostname y tipo LXC. Mantener el destino y el permiso de
ejecución en el flujo autorizado del servicio.

El perfil compacto de QA fija 256 MiB persistentes, 64 MiB volátiles y 1 GB
de caché BuildKit. El estándar fija 512 MiB, 128 MiB y 2 GB respectivamente.
EVA conserva su política de journal. Se mantiene una reserva de journal de
1 GiB y 14 días. Docker admite tres archivos de 10 MiB con los drivers
local/json-file. Los drivers o reglas BuildKit personalizados requieren una
política explícita del servicio. El reconciliador valida el archivo de Docker
antes de instalarlo y muestra cuando queda pendiente un reinicio autorizado.
Las opciones de log de contenedores existentes se activan al recrearlos
mediante su propio Compose. Los datos de modelos, BD, evidencias y backups
conservan su almacenamiento existente.

| CT | Servicio | Perfil | Releases | Terraform | Docker | Logs | Temporales | Adopción | Excepciones |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 610 | infra-prom | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 611 | infra-grafana | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 613 | infra-hola | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 615 | infra-mailerblend-edge | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 616 | infra-blackbox | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 617 | infra-orbit | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 618 | infra-composable-crm | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 619 | infra-pulpo | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 620 | infra-excraper | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 621 | infra-project-gestion | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 622 | infra-eva-assistant-bot | existing-eva | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | Journal propio de EVA, 1 GiB. |
| 623 | infra-gestoria | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 624 | infra-journal-web | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 625 | infra-journal-db | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 626 | infra-journal-api | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 627 | infra-voicebox | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | Artefactos y modelos de Voicebox persistentes. |
| 630 | infra-llm | standard | Según despliegue | Caché del operador | No declarado | Journal | tmpfiles 7d | Perfil definido, reconciliación pendiente | Datos de modelos e interfaz fuera de temporales. |
| 631 | infra-webui | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | Datos de modelos e interfaz fuera de temporales. |
| 632 | infra-mail | standard | Según despliegue | Caché del operador | No declarado | Journal | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 633 | infra-knowledge | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 634 | infra-diagrams | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 635 | infra-modeling | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 636 | infra-eva-ui | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 637 | infra-sistenovo-qa | compact | Gestionadas | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Lifecycle integrado, aplicación pendiente | — |
| 638 | infra-sistenovo-edge | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 639 | infra-auth | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 640 | infra-agent-memory | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |
| 61211 | infra-svc01 | standard | Según despliegue | Caché del operador | GC nativo | Journal + Docker | tmpfiles 7d | Perfil definido, reconciliación pendiente | — |

## Presupuestos, temporales y alertas

`terraform-cached` impone un presupuesto inicial de 2 GiB
(`IAC_TF_CACHE_MAX_MIB`) y reserva margen para un `init`
(`IAC_TF_INIT_HEADROOM_MIB`, 256 MiB) sobre el filesystem real. Comprueba el
consumo antes y después de inicializar, incluidos fallos. Si una descarga
excede el margen, las siguientes inicializaciones se bloquean hasta
reconciliar el espacio. Las operaciones sobre providers ya instalados
siguen disponibles para recuperar el servicio.

Por defecto conserva todas las versiones si no puede acreditar quién las
usa. Para retención automática, crear una caché privada nueva con
`IAC_TF_CACHE_PRUNE=exclusive` desde el primer uso y dirigir **todos** sus
consumidores al wrapper. Bajo flock registra los módulos y `TF_DATA_DIR`,
protege versiones de lockfiles y symlinks, y retira versiones completas que
quedan fuera del conjunto protegido. Un workspace registrado inaccesible
bloquea la limpieza y requiere reconciliar su entrada con evidencia. No
compartir esa caché con Terraform directo ni copiarla a otro entorno con
referencias absolutas. Para límites físicos estrictos por operación, usar
el presupuesto o la cuota que soporte el filesystem del runner junto a
esta comprobación.

Los productores de QA/LSS empaquetan o verifican en `with-iac-tmp` cuando
está disponible. El wrapper crea un TMPDIR privado, bloquea el directorio
y lo retira al salir. En el CT, tmpfiles caduca residuos de siete días
bajo `/tmp/iac-build`. Los bloqueos de coordinación LSS permanecen fuera.

Las alertas existentes `HostDiskFilling` y `HostDiskAlmostFull` avisan al 70 %
y 85 % de uso de la raíz. Usar sus rutas Prometheus/Grafana. Los preflight
y postflight consultan los filesystems de aplicación y Docker por separado.
En notificaciones QA, las imágenes etiquetadas por el lifecycle se retiran
por tag exacto tras verificar salud. Se protegen las imágenes de todas las
releases presentes, la configuración privada actual y los contenedores
activos o detenidos. El GC nativo trata la caché de BuildKit. No se toca
ningún volumen ni se ejecutan prunes globales.

## CT 637 y recuperación histórica

1. Ejecutar `lifecycle.sh historical-plan` con el entorno QA aprobado.
   Clasifica releases sin sello, staging legado, temporales históricos y
   referencias. Emite bytes asignados y huella de cada árbol inspeccionable,
   espacio de raíz, desglose de Docker y tamaño del journal. Complementar
   con medidas leídas en el runner y el almacenamiento PVE autorizado.
2. Identificar propietario, contenido y evidencia de cada árbol. Conservar
   volúmenes, bases, evidencias, secretos, mounts y locks como
   `/tmp/lss-qa-heavy.lock`. Revisar imágenes antiguas en el inventario
   Docker, incluyendo tags compartidos y rollback. El inventario también
   muestra BuildKit y logs para comparar el efecto de aplicar sus políticas.
3. Versionar en [el manifiesto de recuperación](../../inventory/ct637-storage-recovery.json)
   solo los árboles demostrados desechables. Cada entrada exige `path`,
   `fingerprint`, `classification: disposable` y `evidence`. El manifiesto
   inicial vacío es deliberado. `historical-apply` vuelve a verificar
   huellas exactas, ausencia de referencias y salud antes/después.
   `retain-plan` muestra aparte los candidatos sellados y sus bytes.
4. Capturar antes y después de cada ejecución para disco CT, releases,
   providers, caché Terraform, imágenes, builds, logs, temporales,
   filesystem del runner y almacenamiento PVE. Probar servicios y HTTP
   en 18120, 18121 y 18122, y repetir los smoke checks de QA Sistenovo y LSS
   del [runbook de CT637](CT637-SHARED-QA.md). Verificar volúmenes y datos,
   rollback con la release anterior, y segunda ejecución idempotente.

La publicación QA ejecuta retención antes de incorporar otro candidato.
Los árboles gestionados tienen un presupuesto de 2 GiB
(`IAC_RELEASE_BUDGET_MIB`). Si las referencias o árboles modificados
consumen el presupuesto, se bloquean publicaciones y se conservan los datos.
Si hay candidatos sobrantes y la aplicación existente no pasa el health
check, se bloquea la siguiente publicación hasta recuperar el servicio. Un
reintento del mismo SHA verifica el sello. El staging nuevo tiene identidad
explícita y se recupera bajo bloqueo. La aceptación en CT637 requiere
evidencia operativa y autorización de ejecución específica.

| Medición de aceptación | Antes | Después | Diferencia |
| --- | --- | --- | --- |
| Disco total CT637 | Pendiente | Pendiente | Pendiente |
| Releases y providers duplicados | Pendiente | Pendiente | Pendiente |
| Caché Terraform del operador | Pendiente | Pendiente | Pendiente |
| Imágenes y caché de builds Docker | Pendiente | Pendiente | Pendiente |
| Logs y temporales | Pendiente | Pendiente | Pendiente |
| Filesystem del runner IaC | Pendiente | Pendiente | Pendiente |
| Almacenamiento pertinente de PVE | Pendiente | Pendiente | Pendiente |

## Adopción por CT tras el piloto

1. Autorizar un CT cada vez desde la matriz. Anotar su perfil declarado,
   el inventario de datos persistentes, salud inicial y su ruta de rollback.
2. Ejecutar el reconciliador versionado por la identidad aprobada. Registrar
   configuración aplicada al disco y mantener pendiente la configuración
   Docker si requiere una ventana compartida.
3. En la ventana aprobada de ese CT, verificar el estado efectivo de journald,
   tmpfiles, logging y BuildKit. Recrear contenedores mediante su Compose
   cuando sea necesario para aplicar opciones de logging. Registrar tamaños,
   salud de cada proyecto y segunda aplicación antes de avanzar al siguiente.
