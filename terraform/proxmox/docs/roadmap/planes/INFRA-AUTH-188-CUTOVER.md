# Fase 7 · Implementación y preflight de corte CRM #188

[Issue #188](https://github.com/eduardo152030/mailerblend-platform-infra/issues/188) ·
[Autorización](INFRA-AUTH-188-AUTHORIZATION.md) ·
[Compatibilidad #187](INFRA-AUTH-187-CONSUMER-VALIDATION.md).

Worktree `/tmp/infra-auth-cutover-188`, rama `ops/infra-auth-cutover-188`,
base `97cb08c3f3f02ad4de852ef6e925108f0d82f608`. Estado **BLOCKED para el
corte**. Evidencia de solo lectura y validación de candidato el 4 de diciembre de
2026, Europe/Madrid.

## Preflight verificado

| Control | Evidencia y decisión |
|---|---|
| GoTrue, JWT y grants | Misma imagen en CT618/639. Comparación en memoria: clave e issuer de GoTrue legado coinciden con CRMAPI. El firmante satisface el mínimo del wrapper CT639. PostgreSQL 16.11, 27 tablas auth, todas de `crm_auth` en ambos CT. Los atributos del rol coinciden y no tiene membresías en ninguno. #187 comprobó cero SELECT sobre tablas auth y ausencia de USAGE del rol CRMAPI. La clave sintética permanece activa en CT639. |
| CT109 | Vhost actual SHA256 `12d8d121dc7e7e6379c0b1fa8cc95da3e617d803bf15f560208744bde98807b1`. Cinco rutas exactas `token`, `recover`, `verify`, `user`, `logout` hacia `192.168.1.118:18090`. Renderizados y comparados el candidato destino y freeze sobre el vhost observado, sin instalar. |
| CT639 | Lease observado `192.168.1.75/24`, PVE declara DHCP. Falta demostrar reserva persistente. GoTrue carece de puerto publicado. Candidato propone `18090` solo desde CT109 `192.168.1.71`, y SMTP saliente a CT632 `192.168.1.65:587`. Compose y sintaxis nft validados sin apply. Falta prueba de conectividad de esos flujos desde los contenedores y ACL antes de abrir tráfico. |
| Consumidores | CRM UI y CRMAPI aceptados en #187. EVA web en CT622 está activo y su código valida `/auth/v1/user` del mismo origen CRM. Falta confirmar sesión sintética y aceptación del dueño de EVA. Blackbox consulta directamente `192.168.1.118:18090/health`. Antes del corte, validar y sustituir esa sonda por una medición funcional privada de CT639 sin publicar `/health`. Faltan confirmaciones de consumidores externos/no inventariados. |
| SQL dinámico y tareas | Sin `pg_cron` en las dos BBDD. Dos rutinas dinámicas en `public`, `crm_set_contacto_nombre` y `crm_propagate_contacto_nombre_update`, sin texto auth/JWT; cero coincidencias cualificadas auth/JWT en rutinas public/crm. Diez timers por CT y cero coincidencias de destino en cron/unidades inspeccionados de CT618/639. Falta confirmación de cron externos, orquestadores y rutas de código indirectas del propietario. |
| Aprovisionamiento | `crm-auth/bootstrap.py` invoca el endpoint administrativo directo de CT618. `crm-notifications/release.py` administra la configuración auth de CT618. Identificar propietario y suspender ambos flujos durante la ventana. Su desbloqueo requiere probar una ruta administrativa privada al destino autorizado, sin añadir rutas admin públicas. |
| SMTP | #187 verificó CT632/587, STARTTLS, CA, credenciales y remitente. El overlay fija el mismo origen, issuer y ruta de recuperación; monta la CA aprobada y lee el secreto SMTP desde un fichero privado. Revalidar desde el contenedor candidato. Entrega externa NOT VERIFIED. Falta destinatario controlado o aceptación explícita del riesgo residual para #188. |
| Recuperación | PVE encontró cero snapshots CT618, cero backups de CT618 en `local` y dos en `storage`, el más reciente del 20 de noviembre de 2026 a las 19:39 CET. No acreditan una imagen recuperable del estado congelado del corte. Falta identificar y verificar el medio existente aplicable a esa ventana y el procedimiento de recuperación sin perder mutaciones confirmadas. |
| Impacto CT618 | Aloja CRMAPI, UI, notificaciones y PostgreSQL de negocio además de GoTrue. Se propone sustituir la parada total por detener y mantener parado exclusivamente `crm-auth-auth-1` durante las comprobaciones de independencia. Requiere aceptación explícita como modificación del criterio de #188. |

## Procedimiento para la ventana aprobada

Los siguientes pasos son para la ventana de #188. Cada fase requiere el
SHA y plan aprobados, confirmación de las puertas anteriores, operadores
identificados y SSH verificado. Evidencia agregada en GitHub. Dumps,
configuraciones vivas y secretos permanecen privados.

1. Preparar en un directorio privado los candidatos de CT109 mediante
   `python3 scripts/infra-auth/cutover-188.py render-proxy ORIGINAL CANDIDATO --sha256 SHA`.
   Generar el candidato de mantenimiento con `--freeze`. Confirmar que
   solo cambian las cinco directivas de upstream o su respuesta 503.
   Conservar el vhost original, su SHA y permisos en CT109. Cada instalación
   usa archivo temporal en el mismo filesystem, reemplazo atómico,
   `nginx -t` y recarga controlada. Si falla la validación, restaurar la
   versión previa antes de cualquier recarga.
2. En CT639 preparar los ficheros versionados del perfil de corte y los
   drop-ins `systemd/cutover/`. El entorno privado `/etc/infra-auth/cutover.env`
   referencia el directorio privado del firmante original y contraseña SMTP,
   CA, remitente, usuario y host CT632. Comparar firmante y parámetros con
   CT618 en memoria. Preservar el volumen de PostgreSQL, clave sintética y
   entorno original. Cargar el drop-in de firewall primero, validar nft y
   comprobar ACL antes de habilitar el perfil productivo. Preparar pero no
   arrancar GoTrue destino todavía. Crear `/etc/infra-auth/cutover.freeze`
   antes de recargar systemd. La condición persiste en disco y evita la
   reactivación automática; el drop-in detiene solo auth y conserva la
   BBDD. Durante el freeze usar parada Docker acotada, nunca detener la
   unidad aislada anterior que pararía todo el proyecto.
3. Congelar el acceso público con el candidato 503. Drenar peticiones en
   curso, suspender aprovisionadores/automaciones confirmados y verificar
   ausencia de escritores alternativos. Desactivar reinicio automático de
   ambos contenedores GoTrue y detener solo ambos GoTrue. Verificar que sus
   estados son `exited no`. Ejecutar `ALTER ROLE crm_auth NOLOGIN` en
   ambos PostgreSQL como operador autorizado y verificar que no quedan
   conexiones del rol. Comprobar que los supervisores/automatizaciones
   no pueden reabrir la admisión y que
   CRMAPI, UI, notificaciones y PostgreSQL en CT618 siguen operativos.
4. En PVE ejecutar `python3 cutover-188.py transfer forward --authorization AUTORIZACION --private-directory DIRECTORIO`.
   El directorio privado reside bajo `/run`. PVE mostró 3,35 GB libres y la
   huella de tablas auth de CT618 era de 1,72 MB. Revalidar antes de congelar.
   El manifiesto de ejecución contiene `issue: 188`, `direction: forward`,
   `script_sha256`, `valid_from` y `valid_until` ISO con offset, y las
   verificaciones humanas `freeze_verified: true`, `recovery_verified: true`.
   Se genera únicamente a partir de la autorización registrada como
   archivo regular privado de root. La ventana se comprueba de nuevo
   inmediatamente antes de restaurar. La rutina
   reutiliza `pg_dump -Fc -n auth` y `pg_restore --single-transaction` del
   ensayo #186. Compara tablas completas mediante huellas calculadas en
   PostgreSQL, secuencias, columnas, permisos, funciones y objetos del
   catálogo. Los dos escritores deben seguir parados al terminar. Si
   expira el proceso o falla pct, mantener los dos roles NOLOGIN, verificar
   si el backend de restauración sigue activo y medir el estado efectivo.
   No repetir a ciegas. Se probó la misma función de transferencia y sus
   sentencias PostgreSQL 16 contra dos bases sintéticas: alta, secuencia,
   mutación de revocación y reconciliación inversa preservadas.
5. Con el acceso público aún congelado, verificar NOLOGIN en CT618.
   Reabrir LOGIN solo en CT639, retirar su sentinel y arrancar únicamente
   el destino con el perfil de corte. Comprobar salud, firmante, networking y CA desde
   el contenedor. Instalar el candidato destino en CT109 y revalidar TLS,
   login de prueba autorizado, sesión/refresh/logout y recuperación de
   prueba permitida. Comprobar CRM UI, CRMAPI, EVA y alertas. Mantener el
   GoTrue legado parado con el rol en NOLOGIN y los servicios de negocio
   CT618 disponibles. Validar rechazo desde otros orígenes, acceso al
   host CT639 y egress distinto de CT632, y rechazo de TLS sin CA válida.
6. Propuesta de ventana **02:00–03:00 Europe/Madrid**, fecha a acordar
   tras cerrar puertas. Operaciones PVE/CRM ejecuta; propietario ejerce
   go/no-go. Interrupción estimada **5–10 minutos**, no medida en CT618.
   Decisión de rollback **a más tardar a los 10 minutos** desde freeze,
   antes ante cualquier error. Observar al menos **30 minutos** tras
   reabrir, con salud, errores de autenticación, permisos, renovación,
   alertas y recuperación. Obtener aceptación final del propietario.

## Reversión con cero pérdida reconocida

Antes de aceptar escrituras en destino, mantenerlo parado y verificar
que el estado original de CT618 sigue autoritativo. Restaurar el vhost
original, habilitar exclusivamente GoTrue legado y verificar contrato.

Si el destino pudo aceptar una mutación, asumir que hay estado que
reconciliar. Restaurar primero la barrera 503, reinstalar el sentinel
CT639, detener el escritor destino, volver a cerrar su rol con NOLOGIN,
confirmar ausencia de clientes de escritura y ejecutar
`transfer rollback` con autorización explícita para la dirección inversa.
Revalidar el resultado antes de devolver LOGIN a CT618 o restaurar el upstream
original. Ante divergencia o error de restauración, mantener el freeze y
escalar al propietario. No usar la copia histórica como sustituto del
estado autoritativo ni devolver tráfico a una fuente desactualizada.

## Comprobaciones tras la integración de #265

Base de esta ronda `cfba2468dc613a0cf4089851b9e095d16870c065`, rama
`ops/infra-auth-cutover-gates-188`, worktree `/tmp/infra-auth-cutover-gates-188`.
El propietario autorizó ejecutar al pasar las puertas, el stop acotado y
la reconciliación inversa, y aceptó entrega SMTP externa NOT VERIFIED.

- El propietario confirmó que la dirección de CT639 es DHCP automático
  sin reserva. CT109 carece de resolución en ambos sentidos para
  `infra-auth` / `192.168.1.75`. El puerto candidato aún está cerrado.
  Falta un mecanismo estable verificable antes de autorizar un upstream
  literal, o un candidato que siga el DHCP con validación de identidad y
  reversión controlada. Un lease observado no satisface esta puerta.
- El sujeto configurado de EVA existe exactamente una vez en auth de
  CT618. El código desplegado en CT622 usa el endpoint público existente.
  Mantener el sujeto y probar el flujo de producción con su propietario
  autorizado. Copia del handler desplegado probada con JWT sintético de CT639: admitió el sujeto de ensayo, rechazó sin token y rechazó un sujeto ajeno (200/401/403). La cuenta temporal se retiró y CT622 conservó su configuración.
- CT610 ve CT639 con `job=node_exporter` y `job=cadvisor` UP. El perfil
  candidato usa una sonda privada por el bridge interno, verifica proyecto
  y servicio, el bind exacto y el firewall. El fichero de cuenta sintética
  de prueba será privado y separado del perfil aislado. Activar reglas
  específicas de CT639 y verificar sonda y recuperación antes de retirar
  de CT610 el target legado y su expectativa de contenedor. No retirar los
  targets CRM UI/API/notificaciones. CT632/587 es accesible desde el host CT639;
  quedan por validar el bridge candidato y los rechazos de red.
- En CT618, desplegar la versión revisada de `release.py` en la ruta
  operativa y escribir en privado `/etc/crm-auth/cutover-authority` con
  `frozen` antes de abrir la ventana. Serializar ese cambio con el
  mismo `flock` de `/run/lock/crm-auth-cutover-authority.lock` y verificar
  que el marcador permanece como archivo regular root:0600. Confirmar que no hay lanzamientos en
  curso ni copias antiguas activas. Con `ct639`, las releases de CRM
  omiten toda gestión de GoTrue legado. Mantener `NOLOGIN` en el rol
  legado como barrera ante versiones antiguas. `bootstrap.py --ct639`
  solo usa el bridge privado desde CT639, sin seguir redirects. Validar en
  dry-run con el custodio sin crear o editar la cuenta de tipo operador.
- Salvaguarda puntual autorizada: en PVE, usar almacenamiento temporal
  privado y protegido para un `pg_dump -Fc -n auth` coherente. Verificar
  hash, inspeccionar catálogo, probar `pg_restore --single-transaction`
  del mismo artefacto en una base desechable del PostgreSQL existente
  con roles equivalentes y comparar la integridad. Retirar solo esa base
  desechable. Tras congelar escritores, verificar que el estado de la
  salvaguarda corresponde a la fuente congelada. Si cambió, capturar y
  verificar la revisión final antes de transferir. El artefacto queda con
  el operador durante la ventana y reversión. No activar un job de backup.

La salvaguarda puntual autorizada se cifró en PVE y se restauró en una
base temporal del PostgreSQL existente de CT639. Coincidieron huellas
de datos, secuencias, catálogo, roles y grants con CT618 antes y después
de la captura. La base temporal fue retirada. Revalidar la misma huella
con la fuente congelada antes de usarla como punto de recuperación final.

## Plan dirigido de IP fija · 4 de diciembre de 2026

El propietario autorizó IP estática 192.168.1.75/24, gateway y DNS
192.168.1.254, vmbr0 y MAC 02:4D:42:00:06:39. Aceptó el riesgo de un
conflicto DHCP futuro porque no está confirmada la exclusión del pool.
El preflight ARP observó únicamente esa MAC. Las configuraciones PVE no
mostraron otro huésped con la IP o MAC.

- Rama `ops/infra-auth-static-188`, worktree `/tmp/infra-auth-static-188`,
  base `89038301e2a43ba5d0724ac680874d6d0f91aa9c`.
- Plan dirigido por TLS verificado: un update de `initialization`
  (IP, gateway y DNS), cero altas, bajas o reemplazos. Consola y
  MAC conservadas con la declaración explícita de consola e interfaz.
- SHA256 del plan privado
  `b458d68c293ce9262c9ac766069f2a6ae3565f5357015eab5e653bd511f554e0`.
- Antes de aplicar, comprobar SHA, vigencia de estado, ausencia de
  cambios remotos y revisar el plan exacto. Operaciones PVE verifica
  el acceso por consola si queda interrumpido SSH. Verificar configuración
  PVE, IPv4, DNS, SSH, salud, scrapes y plan final sin cambios.
  Si es necesario volver a DHCP, hacerlo en CT639 con un plan inverso
  dirigido y verificado. Mantener congelación y corte fuera de esta fase.
