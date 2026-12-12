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

## CT con disco ajustado y no productivos

Aplicar el perfil compacto versionado en
`templates/provisioning/disk-hygiene/` desde el pipeline IaC del servicio.
El instalador `scripts/install-ct-disk-hygiene.sh --apply DESTINO HOSTNAME`
usa la identidad SSH aprobada, comprueba el hostname y exige que el destino
sea un LXC. `--check` comprueba los ficheros, journald y timer del CT. Registrar
el destino y el perfil en la configuración revisada del despliegue. Para un
CT con política propia, como EVA, revisar precedencia y presupuesto antes de
adoptar el perfil compacto. El perfil limita journal persistente a 256 MiB,
reserva 1 GiB, limita el journal volátil a 64 MiB y fija 14 días de retención.
Las aplicaciones con log propio deben configurar rotación en su Compose,
unidad o configuración. Notificaciones QA usa el driver `local` con tres
archivos de hasta 10 MiB por contenedor.

Ejecutar builds y pruebas desechables con `scripts/with-iac-tmp COMANDO`.
Usa un `TMPDIR` privado, bloquea el directorio durante el trabajo y lo
retira al salir. En el CT, systemd-tmpfiles limpia residuos de siete días
bajo `/tmp/iac-build`. Guardar evidencias fuera de ese árbol. Los históricos
`/tmp/lss-*` requieren un inventario explícito. Ese patrón incluye bloqueos
en uso como `/tmp/lss-qa-heavy.lock`.

## Verificación y aceptación

Comprobar el filesystem del destino y el de Docker antes de copiar o
arrancar. El guardrail pide el mayor margen entre 1 GiB y el 10% de la
capacidad, además del tamaño del archivo al publicar una release. En los
procesos que invocan el helper directamente, se puede versionar un margen
distinto con `IAC_MIN_FREE_MIB` e `IAC_MIN_FREE_PERCENT`. Dimensionar aparte
los picos de pulls, extracción, builds y copias persistentes.

Para Compose, esperar a que arranquen los servicios y que pasen los
healthchecks definidos. Añadir comprobaciones de las publicaciones de
puertos, HTTP, unidades systemd o dependencias que correspondan a cada
servicio. En CT 637, comprobar el estado de los seis servicios QA y HTTP
en los puertos loopback 18120, 18121 y 18122 antes y después de retener. Un
fallo bloquea la aceptación. Conservar la evidencia, comprobar las rutas
privadas y ejecutar la recuperación versionada. Después de la primera
aplicación autorizada, registrar uso de disco y logs, releases protegidas,
estado del servicio y una segunda ejecución sin cambios inesperados.
