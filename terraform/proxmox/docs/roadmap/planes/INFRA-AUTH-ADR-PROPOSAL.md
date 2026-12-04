# ADR-INFRA-AUTH-001 · Extracción de GoTrue y su estado PostgreSQL

**Decisión posterior del propietario, 3 de diciembre de 2026.**
El alta aislada de CT639 usa persistencia local y DHCP. NFS/S3,
backup externo y PITR operativo se difieren a #250. La evidencia
de preparación anterior sigue disponible. El RTO/RPO operativo
queda sin verificar y el corte #188 requiere estrategia de recuperación
y rollback aprobada. [Alcance de ejecución vigente](INFRA-AUTH-639-ISOLATED-EXECUTION.md).

3 de diciembre de 2026, Europe/Madrid. Fase 7. [Issue #184](https://github.com/eduardo152030/mailerblend-platform-infra/issues/184), [Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183).
[PR #236](https://github.com/eduardo152030/mailerblend-platform-infra/pull/236).
Ronda implementation, rama `docs/infra-auth-adr-184`, worktree
`/tmp/infra-auth-adr-184`, base origin/main
`f56f64bf01a38dcd7d12c61cdf55ef89dc8df7bc`. Antecedente [PR #182](https://github.com/eduardo152030/mailerblend-platform-infra/pull/182),
integrado en `8f4844dc2b5048d9e8bbf3dd8d73721a175b1ce5`. El propietario
aprobó esta decisión y sus objetivos el 3 de diciembre de 2026.

## Decisión aprobada

Extraer GoTrue v2.197.0 y PostgreSQL 16.11 dedicado a identidad al mismo
CT independiente infra-auth, conservando
CRMAPI, las tablas de negocio y sus permisos en CT618. **Adoptar la extracción nativa.** La inspección encontró cero dependencias SQL
cruzadas en los controles ejecutados. GoTrue y CRMAPI usan la misma base
`postgres`, pero el rol de CRMAPI carece de USAGE sobre auth y de SELECT
sobre sus 27 tablas. Esto demuestra separación de permisos en el camino
actual. La independencia funcional requiere un restore y prueba de contrato.

Preservar origen `https://infra-svc01.mailerblend.com/auth/v1`, las cinco
rutas CT109, issuer, audiencia `authenticated`, TTL 120 s, claves y
verificación simétrica existente, UUID, roles y asociaciones. Mantener el
contrato de recuperación y CT632. Dex v2.46.1 conserva su issuer y SQLite
en CT633. La plataforma podría alojar más proveedores si se aprueban
límites de blast radius, almacenamiento y operación independientes.
Una futura extracción de Dex exige ADR propia, incluyendo continuidad
de issuer/sub, cliente Outline y claves. No forma parte de este Epic.

## Evidencia PostgreSQL de producción

SSH estricto a PVE, ejecución no interactiva en CT618 y cliente PostgreSQL
con credenciales existentes cargadas en memoria. Catálogos en
REPEATABLE READ READ ONLY con statement timeout 5 s y lock timeout 1 s.
Recuentos en transacción independiente con el rol GoTrue tras denegación
del rol inicial. Destinos de las conexiones contrastados con configuración
de los contenedores vivos y confirmados con current_database(). Sin
consultas de filas de identidad, dumps ni cambios. PostgreSQL 16.11;
base 15.290.851 bytes. Hay cuatro esquemas de aplicación: auth,
crm, crm_notifications y public. El catálogo no mostró relaciones
en crm, y mostró 5 tablas y 8 índices en crm_notifications, y 34 tablas,
160 índices, cuatro vistas y una secuencia en public.

| Control | Evidencia y resultado |
|---|---|
| FK cruzadas | pg_constraint con un solo extremo en auth: **0**. Hay 24 FK internas de auth. |
| Dependencias tipadas | pg_depend + pg_identify_object, pares distintos auth ↔ esquema de aplicación: **0**. |
| Automatización | pg_trigger sin internos, en auth o con función auth: **0**. pg_views/pg_matviews fuera de auth con referencia textual cualificada: **0**. |
| JWT en SQL | pg_proc.prosrc fuera de auth para referencias cualificadas o request.jwt: **0**. pg_policies con referencias equivalentes: **0**. Las 4 funciones helper dentro de auth sí leen contexto JWT. La búsqueda textual no cubre SQL dinámico construido, consultas no cualificadas ni trabajos externos. |
| Dueños y grants | auth y sus relaciones y funciones son de crm_auth. El rol tiene LOGIN, NOINHERIT, NOSUPERUSER y NOBYPASSRLS, sin membresías halladas en la muestra. Tiene USAGE/CREATE en auth, solo USAGE en public y ninguno en crm/crm_notifications. El rol CRMAPI tiene 0 tablas auth seleccionables. Vistos defaults de objetos public para un rol administrativo; no replicarlos como parte de auth. |
| RLS y extensiones | 16 tablas de auth con RLS habilitada y 0 políticas de auth listadas. pg_trgm 1.6, pgcrypto 1.3 y uuid-ossp 1.1 en public, plpgsql 1.0 en pg_catalog. Sin arista auth→extensión de esquema de aplicación en el barrido. Instalar solo el conjunto requerido por el restore y por las migraciones GoTrue. |
| Superficie | 27 tablas, 108 índices, 1 secuencia, 9 enums, 4 funciones. Sin particiones, vistas ni vistas materializadas en auth. 110 constraints: 47 CHECK, 24 FK, 27 PK, 12 UNIQUE. |
| Tamaño y actividad | 1.720.320 bytes en tablas auth incluyendo TOAST e índices, más secuencia de 8.192 bytes. Tres backends cliente en una muestra, incluida la sesión diagnóstica, máximo configurado 300. pg_stat_wal es global y no atribuible a identidad. |
| Estado | 1 usuario y 1 identidad, 7 sesiones en tabla, 33 filas de refresh, 75 migraciones, 1 token de un solo uso, 604 entradas de auditoría y 7 AMR. Estos recuentos no identifican tokens o sesiones vigentes. Sin filas de factores MFA, clientes OAuth, SSO/SAML, SCIM o credenciales WebAuthn en la muestra. |

[Matriz de objetos](INFRA-AUTH-PG-DEPENDENCIES.md) ·
[Preparación versionada](../../../services/infra-composable-crm/compose/crm-auth/recovery/prepare-ct618.py)
· [Compose](../../../services/infra-composable-crm/compose/crm-auth/recovery/docker-compose.yml).
Se contrastaron referencias cualificadas a auth y PostgREST en fuentes y
scripts del CRM. No apareció un camino directo de CRMAPI a tablas auth
en esa búsqueda. Queda por cerrar provisión externa, SQL dinámico,
funciones invocadas por rol privilegiado, tareas programadas y accesos de
otras aplicaciones. La ausencia de aristas observadas no demuestra
ausencia de acoplamiento fuera del catálogo.

## Opciones, riesgos y límites de operación

| Opción | Dictamen |
|---|---|
| A · Extracción nativa | Preferida. Mantiene DB de negocio, permisos y contrato actuales. Restore lógico de auth con objetos y roles explícitos. Menor coste y buen aislamiento CT618. Principal riesgo: dependencia implícita de extensión, rol o contrato de aplicación. |
| B · Compatibilidad CRM | Activar solo si el ensayo detecta FK, hook, RLS o acceso oculto. Mantener UUID y rediseñar explícitamente consistencia/provisión antes de extraer. Mayor coste operativo y riesgo de divergencia. |
| C · Transición | Si A no pasa y B requiere trabajo, conservar temporalmente la ruta y la autoridad en CT618 mientras se corrige y se repite el ensayo. No iniciar doble escritura. Retirar al aceptar B. GoTrue remoto con DB en CT618 no cumple independencia. |

Riesgos principales: pérdida de sesiones/revocaciones por copia obsoleta,
permisos más amplios durante restore, cambio inadvertido de firma/claims,
dependencias implícitas que rompan login o recuperación y fallo compartido de
PVE, edge o SMTP. Plataforma/IaC mantiene CT, edge, observabilidad y backups.
El propietario CRM valida asociaciones y autorización. Operación de
identidad custodia el secreto de firma, acceso de DB y recuperación.
Separar gestión, accesos al proxy, tráfico de sonda y salida SMTP. DB sin
publicación externa; TLS verificado donde cruce host y ACL por origen.
No reutilizar el rol administrativo CRM. Una sola autoridad de escritura,
configuración y datos recuperables antes de cambiar rutas. La custodia y la
ventana productiva requieren autorización operativa específica.

## Objetivos operativos aprobados

| Objetivo | Objetivo y criterio de comprobación |
|---|---|
| Disponibilidad | 99,9 % mensual del flujo de autenticación observado desde el edge. Definir ventana, exclusiones y medición antes del corte. |
| RTO operativo | 30 minutos hasta recuperar login, refresh y verificación de permisos tras un incidente. Medir desde declaración del incidente. |
| RPO operativo | 15 minutos. Backup base cifrado externo y archivado continuo de WAL, o mecanismo equivalente. Alertar por retraso y falta de continuidad; probar restauración al punto objetivo y comprobar transacciones recuperadas. Un backup periódico sin WAL no acredita el objetivo. |
| RPO de migración y reversión | Cero pérdida de mutaciones confirmadas. Sellar el estado final tras congelar escrituras, comprobar la copia antes de conmutar y devolver el estado autoritativo si hubo escrituras en destino. El RPO operativo no permite descartar el delta durante un corte planificado. |
| Ubicación | GoTrue y PostgreSQL dedicado en el mismo CT como primera opción. Alta disponibilidad queda para otra decisión; el fallo del CT o su almacenamiento requiere recuperación. |

El backend primario preferido aprobado es un volumen persistente dedicado
en local-lvm, condicionado al margen de datos y
metadatos y a la compatibilidad con backups, o almacenamiento dedicado
independiente con mayor separación de fallo y coste operativo. El
almacenamiento externo cifrado de las copias debe tener una ruta de
recuperación independiente del CT y del volumen primario. Probar pérdida
del volumen activo y recuperación desde copia y WAL antes de acreditar
RTO/RPO. Los objetivos aprobados carecen todavía de mediciones de cumplimiento.

## Entrada al ensayo y al corte

El SQL dinámico y los consumidores nativos o externos sin propietario
confirmado son incertidumbres fuera del barrido de catálogos. El ensayo
sintético debe incluir el contrato CRMAPI y las pruebas de permisos con
datos sintéticos. Estas incertidumbres no requieren conexión a producción
para ensayar. Como condición obligatoria del corte #188, cerrar consumidores y rutas de provisión,
revisar consultas indirectas y trabajos programados, y repetir el examen
de dependencias sobre el esquema vigente. El propietario autorizó
expresamente diferir esas comprobaciones para el ensayo aislado, que
queda condicionado a cerrar #184.

GitHub Actions está habilitado con permisos por defecto de lectura.
CRM security checks usa ubuntu-latest y checkout fijado a SHA. El PR de
ensayo puede reutilizar esa convención con un evento pull_request de
rutas acotadas, permisos de lectura, timeout, concurrencia, contenedores
fijados, evidencias redactadas y limpieza incondicional. Validar Docker
y Compose en el runner; usar pg_dump y pg_restore de PostgreSQL 16 en
contenedor. La cuota disponible no se pudo observar. La evidencia de
ejecuciones CRM confirma el servicio de Actions, pero no acredita todavía
el runner ni el workflow de #186.

## Experimento de restauración propuesto · #186

1. Crear un laboratorio efímero con PostgreSQL 16.11, GoTrue fijado al
   digest observado, datos sintéticos, red cerrada y DNS de ensayo.
   Bloquear acceso a DB de CT618, SMTP productivo, webhooks y servicios
   externos. Usar sumidero SMTP y claves sintéticas independientes.
2. Generar en origen sintético usuarios, credenciales, sesiones, refresh,
   revocación y recuperación representativas. Capturar manifiesto de
   objetos, roles y extensiones. Ensayar pg_dump en formato custom con
   filtro auth y snapshot consistente, más manifiesto sin contraseñas de
   roles, grants, extensiones y configuración. Un dump de esquema filtrado
   puede omitir dependencias externas. Cotejar TOC, migraciones, blobs
   si aparecen y permisos con la matriz. Custodiar y cifrar copias.
3. Preparar DB nueva, instalar solo extensiones requeridas y recrear
   propietario/servicio y grants antes del restore. Restaurar esquema,
   datos, secuencia y post-data con errores fatales. Probar restauración
   repetible desde destino vacío. Comparar catálogos y recuentos, UUID
   sintéticos, versión de migración, flags RLS y límites de rol.
4. Arrancar GoTrue sin acceso a CT618. Login positivo/negativo, refresh
   previo a la copia, replay y revocación, logout y recovery en sumidero.
   Validar con CRMAPI aislado issuer, audiencia, subject y firma,
   cuenta y propiedad, perfil y permisos 401/403. Comparar rutas y
   baseline. Verificar ausencia de llamadas y correo productivos.
5. Medir RTO/RPO, espacio temporal, memoria y conexiones. Simular
   conmutación y vuelta con escrituras de identidad en destino y un
   único escritor. Conciliar antes de reabrir el origen. Aceptación:
   cero pérdida de mutaciones confirmadas durante corte y reversión,
   ningún UUID duplicado y ningún acceso ampliado. Medir aparte si la
   recuperación ante incidente cumple el RPO operativo de 15 minutos. Cualquier ensayo posterior con estado real requiere protocolo
   separado de acceso, red, cifrado, retención y eliminación aprobado.

## Consumidores y dimensionamiento

Confirmados: CRM UI por SDK, CRMAPI por contrato JWT, CT109 por proxy;
CT632 es dependencia SMTP y no se observó evidencia de login desde él.
Outline es cliente de Dex. En CT630 se verificaron llama-server, node
exporter, cron y postfix; en CT632 se verificaron Dovecot, Postfix, Mailpit,
política de correo, cron y node exporter. Ambos carecen de Docker en
ejecución y el comando Docker no existe. Sus unidades, cron, mounts y
repos externos requieren cierre de inventario, al igual que clientes
externos y tráfico agregado. Mantener UNKNOWN para esos posibles
consumidores. La inspección anterior del proxy y repos respalda el tráfico
esperado, pero no mide el volumen.

PVE reportó 43.312.440 KiB libres en local, 130.512.831 en local-lvm
y 1.228.551.608 en storage; estas cifras son una muestra, y el thin pool
requiere comprobar su margen de datos y metadatos. Punto de partida para
ensayo: 2 vCPU, 2 GiB RAM, 512 MiB swap y 12 GiB disco para SO, imágenes,
PostgreSQL, WAL y temporales de restore; backup cifrado fuera del CT.
Dimensionar en #186 con picos, copia real bajo aprobación, restauración,
crecimiento, cuotas y reservas PVE/DNS/DHCP. La muestra de capacidad no
autoriza ni justifica aún reservar VMID o dirección. Picos de host,
consumo por servicio y volumen de login permanecen sin medir.

**Siguiente paso:** completar la revisión e integración de #236, cerrar #184
e iniciar #186 con laboratorio efímero. Mantener #185 condicionado a un
PASS del ensayo. Los consumidores pendientes y rutas de provisión quedan
como puertas de #188. No se autorizó ningún cambio de producción.
