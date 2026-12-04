# Auditoría de crm-auth y propuesta de infra-auth

3 de diciembre de 2026, Europe/Madrid. Fase 7, seguridad, IaC y recuperación.
Ronda implementation en `docs/infra-auth-audit`, worktree `/tmp/infra-auth-audit`.
[PR #182](https://github.com/eduardo152030/mailerblend-platform-infra/pull/182) · [Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183).
Base remota verificada y SHA inicial `f56f64bf01a38dcd7d12c61cdf55ef89dc8df7bc`.
Alcance autorizado: diagnóstico de solo lectura y entrega documental. Implementación,
asignación de recursos y corte pendientes de aprobación.

## Resumen ejecutivo

**crm-auth es Supabase GoTrue en CT618. Outline usa otro proveedor, Dex en CT633.**
El aislamiento de GoTrue requiere independizar también su base de identidad.
Mover únicamente GoTrue deja el login, la renovación y la recuperación sujetos
a PostgreSQL de CT618. El diseño recomendado conserva GoTrue y su contrato
actual, con PostgreSQL dedicado y una única autoridad de escritura. Dex
permanece separado. Unificar identidades o extraer Dex requiere otra decisión.
La trayectoria de menor riesgo conserva el origen público y los UUID de
usuario, y demuestra continuidad mediante restauración y ensayo controlado.

## Fuentes y método

**VERIFIED** significa observación directa de Git o producción según se
indica. **PARTIALLY VERIFIED** indica evidencia parcial o histórica.
**UNKNOWN** requiere evidencia adicional. **NOT APPLICABLE** marca
comprobaciones ajenas al contrato observado.

Búsqueda en todo el árbol versionado por nombres de servicio, OIDC/OAuth,
Dex, issuers, JWKS, callbacks, IDs y autenticación, seguida de búsqueda
por rutas y referencias concretas. Se revisaron inventario, Compose, plantillas,
scripts del proxy y despliegue, políticas de alertas, fuentes de UI, ensayos,
documentación y workflows. La inspección viva usó SSH estricto al PVE,
`pct exec` de solo lectura, metadatos Docker filtrados, configuración Nginx
filtrada y GET HTTPS con validación de certificados. No se volcaron valores
privados, se iniciaron sesiones ni se alteró estado de producción.

- GoTrue se ensayó en `ca2d01f2` (#53) y se integró en `d371092e`
  (#56, issue #25) el 20 de noviembre para sustituir Basic Auth en CRM UI.
  `41f7b24b` (#72, issue #68) añadió recuperación y aviso por correo.
  `117d05e1` (#82) documentó el aprovisionamiento idempotente.
  [Release de CRM](CRM-AUTH-RELEASE.md) · [Decisiones](../DECISIONS.md).
- Dex se eligió para Outline. `fb6a2d02` (#87) validó el entorno privado
  y `4bd13663` (#90) publicó su origen HTTPS. El portal actual no implica
  una dependencia con CRM. [Runbook Knowledge](../../runbooks/KNOWLEDGE-PLATFORM.md).
- [Inventario CT618](../../../inventory/services/infra-composable-crm.yml)
  · [Inventario CT633](../../../inventory/services/infra-knowledge.yml)
  · [CI de seguridad CRM](../../../../../.github/workflows/crm-security.yml)
  · [Recuperación CRM](../../../services/infra-composable-crm/recovery/RECOVERY.md).

## Reconciliación Git y producción

| Aspecto | Clasificación y observación del 3 de diciembre | Referencia Git |
|---|---|---|
| GoTrue | VERIFIED. `crm-auth-auth-1` activo desde 2026-12-02T23:01:46Z. `supabase/gotrue:v2.197.0`, digest `sha256:1736a63078f5922b198c4cbe50f80ab9a2d3b54fe8b7b6cfb2e9dc5dbbc12c6b`. `192.168.1.118:18090→9999`. Sin healthcheck Docker informado. | [Compose 1–42](../../../services/infra-composable-crm/compose/crm-auth/recovery/docker-compose.yml#L1) |
| Estado y red CRM | VERIFIED. `nucleo_network` compartida con CRMAPI y destino `supabase-db:5432/postgres`, namespace `auth` previsto. Único montaje GoTrue: bundle de CA de solo lectura, procedente de la release real. PostgreSQL 16 activo y saludable. Redis, CouchDB y Budibase ausentes de `docker ps` en CT618. | [Compose 9–13 y 30–42](../../../services/infra-composable-crm/compose/crm-auth/recovery/docker-compose.yml#L9) |
| Proxy CRM | VERIFIED. Nginx CT109 conecta por HTTP al backend y publica exactamente token, recover, verify, user y logout en `https://infra-svc01.mailerblend.com/auth/v1`. Desde PVE, TLS validado y GET health, discovery y JWKS públicos devuelven 404. La sonda interna es distinta. DNS externo y caducidad de certificados quedan por contrastar desde un segundo punto. | [Corte](../../../services/infra-composable-crm/compose/crm-ui/proxy/activate-gotrue.py) · [Recuperación](../../../services/infra-composable-crm/compose/crm-ui/proxy/enable-password-recovery.py) |
| Dex | VERIFIED. `dexidp/dex:v2.46.1`, digest `sha256:65b72ca0f4b0bf6d4ada84ec21da8851782563404ac7b8f926923d27ceced9ab`, desde 2026-11-21T00:02:10Z, sin puerto público propio. `infra-knowledge_frontend`, bind JSON de solo lectura y volumen `infra-knowledge_dex-data` en `/var/dex`. SQLite, dos identidades estáticas, cero conectores externos y un cliente estático. | [Compose privado 11–18](../../../services/infra-knowledge/private/compose.yml#L11) · [Generador 48–76](../../../scripts/knowledge-platform/prepare-private-outline.py#L48) |
| Proxy y metadata Dex | VERIFIED. CT109 envía al gateway CT633 HTTPS 18444. Issuer `https://infra-doc.mailerblend.com/dex`; discovery 200 y `/dex/keys` 200 con cinco claves públicas; RS256, respuesta code, grants code/refresh/device/token-exchange anunciados. Los metadatos anunciados no demuestran habilitación o uso efectivo de device y exchange para Outline. | [Corte edge](../../../scripts/knowledge-platform/cutover-edge.py) · [Gateway](../../../services/infra-knowledge/edge/nginx.conf) |
| Capacidad | VERIFIED. Muestra Docker: GoTrue 0,02% CPU / 17,09 MiB; Dex 0,14% / 20,21 MiB. `pct config` CT618: 2 cores, 6144 MiB RAM, 1229 MiB swap, 50 GiB. CT633: 2 cores, 3072 MiB RAM, 512 MiB swap, 30 GiB. Una muestra no dimensiona PostgreSQL ni picos. | Inventarios enlazados arriba |
| Monitorización y backup | PARTIALLY VERIFIED. Blackbox y reglas CRM versionados; cAdvisor activo en ambos CT. Runbooks describen recuperación de CRM y copia cifrada externa de Knowledge. Quedan por validar la serie viva, retención, última copia de auth, cifrado CRM y ensayo de restore. | [Blackbox](../../../services/infra-prom/config/targets/blackbox.json) · [Reglas CRM](../../../services/infra-prom/config/rules/crm-618-health.yml) |

## Funcionalidad, identidad y autorización

GoTrue es una imagen upstream con automatización local de preparación,
bootstrap, ensayo y recuperación. El contrato CRM usa contraseña por correo,
refresh, logout y recuperación mediante SMTP. Registro público desactivado,
audiencia `authenticated`, expiración JWT de 120 s, ruta permitida
`/restablecer`. DB y secreto JWT se inyectan por entorno. Contrato HS256
documentado por bootstrap y ensayos, compatible con la configuración viva
del emisor y con la variable de verificación compartida en CRMAPI. El
algoritmo de un JWT vivo no se inspeccionó. El SDK de la UI conserva la sesión
en memoria y usa refresh automático. GoTrue administra identidades, hashes,
sesiones y renovación en PostgreSQL. El API aplica permisos de negocio.
La receta administrativa provisiona usuarios por API privada. La evidencia
histórica acredita logout y recuperación; invitaciones, política efectiva
de sesiones, roles activos, recuento actual y rotación de claves siguen
sin verificar. Discovery, scopes OIDC, conectores Dex y validación mediante
JWKS quedan fuera del contrato CRM desplegado. [Código GoTrue v2.197.0](https://github.com/supabase/auth/tree/v2.197.0)
· [Sesión UI](../../../services/infra-composable-crm/compose/crm-ui/crm-core-main/src/lib/crm-session.ts#L11)
· [Bootstrap](../../../services/infra-composable-crm/compose/crm-auth/bootstrap.py).

Dex autentica las identidades locales configuradas y emite tokens OIDC
mediante código. Los hashes bcrypt y UUID se generan en IaC privado. SQLite
persiste estado OAuth y claves; la rotación de claves pertenece a Dex.
Discovery anuncia `openid email groups profile offline_access`. La lista
anunciada no acredita grupos efectivos. Outline mantiene su sesión,
asociaciones y permisos en su propio sistema. El JSON vivo carece de bloque
`expiry`; no se midieron TTL efectivos. La cuenta estática se administra por
configuración custodiada. Las invitaciones y permisos de Outline pertenecen
a Outline. [Almacenamiento Dex](https://dexidp.io/docs/configuration/storage/)
· [Procedimiento Knowledge](../../runbooks/KNOWLEDGE-PLATFORM.md).

## Consumidores y dependencias

| Aplicación | Relación y contrato | Evidencia y repercusión |
|---|---|---|
| CRM UI, CT618 | Directa a GoTrue, SDK Supabase en mismo origen, clave anon; sin OAuth client ID ni scopes OIDC. Recuperación en `/restablecer`. | UI viva y rutas CT109, SDK versionado. Crítica. Conservar origen y probar refresh, recuperación y cierre. |
| CRMAPI, CT618 | Directa como verificador JWT, vía UI; configuración runtime de issuer, secreto y activación; contrato de audiencia/identidad/roles en ensayo. Sin callback, introspección o client ID observado. | Contenedor activo y variables filtradas; release #25. Crítica. Comparar UUID, claims y decisiones 401/403. |
| CT109, CT610/616 | CT109 es proxy; Blackbox y reglas son consumidores operativos, sin identidad de usuario. | Proxy vivo y targets versionados. Redirigir upstream y alertas al nuevo CT durante el corte. |
| Outline, CT633 | Directa a Dex, OIDC `outline-knowledge`, issuer público `/dex`, callback `https://infra-doc.mailerblend.com/auth/oidc.callback`. | Cliente y issuer vivos; scopes efectivos, validación exacta del token y clave de asociación en Outline quedan por comprobar. Crítica en su dominio; prueba de no regresión durante CRM. |
| Draw.io y PlantUML, CT634/635 | Integración funcional con Knowledge según runbook. No hay registro de cliente estático Dex para estos servicios. | PARTIALLY VERIFIED. Revisar config fuera de Docker antes de delimitar alcance si se extrae Dex. |
| Budibase, n8n, scraping, EVA, Sistenovo QA, externos | UNKNOWN como consumidores del GoTrue de CT618. El checkout contiene contratos GoTrue separados para EVA y Sistenovo QA; coincidencia tecnológica no acredita uso de CT618. | Revisar montajes, unidades nativas, credenciales de automatización y logs agregados autorizados. Los identificadores de servicio LinkedIn y webform documentados son independientes del login CRM. |

El único cliente estático Dex identificado es Outline, también configurado
en vivo. No hay cliente registrado identificado como aparentemente ocioso.
El barrido de variables Docker en los CT activos devolvió coincidencias exactas
solo en 618 y 633. CT630 y CT632 quedaron inaccesibles al barrido; CT105 y
CT636 no devolvieron contenedores Docker. CT619/620/634/635 devolvieron
4/5/3/2 contenedores, sin referencias exactas en valores de entorno.
El inventario no certifica integraciones externas, configuración en archivos
no inspeccionados ni uso reciente. No se extrajeron logs de identidad.
Consultar contadores agregados por ruta/cliente y confirmar con propietarios,
sin registrar IP, correo, tokens ni parámetros de callback.

| Dependencia | Momento, estado y efecto | Tratamiento |
|---|---|---|
| PostgreSQL Supabase CT618 | Obligatoria y compartida. Arranque/migraciones, login, refresh y recuperación. Estado de auth separado lógicamente. | Separar todo el estado de identidad y comprobar extensiones, funciones, grants y dependencias cruzadas. |
| Docker y red `nucleo_network` | Arranque y runtime, compartidos. DNS local `supabase-db`. El bind a la IP de CT618 acopla el proxy. | Red dedicada, DNS interno y allowlist de flujos. |
| Nginx CT109, DNS, certificados | Runtime; edge compartido y crítico para ambos orígenes públicos. | Conservar origen, paths, cabeceras, límites y TLS; validar upstream y ACL. |
| SMTP CT632 y bundle CA | Runtime; necesario para recuperación por correo. Puerto 587 configurado. Falla recuperación mientras el relay no está disponible. | Conservar relay y CA, verificar TLS y credencial de menor privilegio con correo de ensayo. |
| Secretos JWT, DB, SMTP, anon y aprovisionamiento | Arranque/runtime; material sensible con acoplamiento a validadores y roles. Su pérdida afecta continuidad. | Custodia privada, permisos mínimos, respaldo y prueba de equivalencia sin revelar valores. |
| PVE, storage, reloj y backups | Fallos de nodo/almacenamiento siguen siendo compartidos si se usa placement común. Hora afecta expiración. | Capacidad y redes verificadas, copia fuera del CT y restauración probada. |
| Prometheus, Grafana, Blackbox, cAdvisor | Operación; su fallo reduce visibilidad y no sustituye pruebas de login. | Métricas de disponibilidad, error y latencia; alerta y panel por servicio. |
| Redis, CouchDB, Budibase, CRMAPI | No se observó dependencia saliente directa de GoTrue. CRMAPI depende de su contrato para acceso de usuario. | Verificar dependencias indirectas del esquema antes de independizar DB. |
| Dex, SQLite, Outline DB/Redis y gateway | Dex depende de su configuración, SQLite y edge/gateway CT633. Outline necesita además su PostgreSQL y Redis. | Conservar el circuito separado. Una eventual extracción de Dex debe eliminar también el salto del issuer por CT633. |
| Conectores externos, APIs externas | Ningún conector externo en JSON Dex; GoTrue externo no evidenciado. | Confirmar flags GoTrue, repositorios externos y automatizaciones antes de congelar el inventario. |

Si CT618 cae hoy, caen GoTrue, su PostgreSQL y el propio CRM. La ruta observada
de Outline discurre por CT109 y CT633. La independencia física de ambos frente
a la caída del host PVE no está demostrada.

## Riesgos y continuidad

| Riesgo | Impacto | Control previo al corte |
|---|---|---|
| Cambio de `sub`, issuer o firma | Alto. Cuentas duplicadas, propiedad perdida o JWT rechazados. | Mantener UUID de auth y contrato JWT; comprobar mapeo de identidad con cuentas de ensayo y relación usuario/datos. |
| Estado divergente tras rollback | Alto. Se pierden resets, revocaciones, altas y refresh rotados. | Una sola autoridad, congelación de escrituras durante transferencia, reversión ensayada con resincronización antes de reabrir. |
| Roles compartidos y red sin TLS interno | Alto. Secreto simétrico compartido y DB con `sslmode=disable` en Git. | Limitar ACL, separar roles de migración/servicio y exigir TLS verificado fuera de red privada local. |
| Respaldo incompleto o sin restauración | Alto. Usuarios, claves o sesiones no recuperables. | Probar backup cifrado externo, RPO/RTO y restore incluyendo permisos, claves y objetos SQL. |
| Cambio de versión o esquema | Alto. Migración automática e incompatibilidad de rollback. | Fijar digest observado y separar upgrades. |
| Consumidor sin inventariar o recuperación rota | Alto. Fallo silencioso en aplicaciones o cuentas. | Confirmar propietarios, logs agregados, alta de alertas y recuperación con SMTP. |
| Único host, proxy o relay | Medio/alto según objetivo. Un CT dedicado separa ciclo de vida, pero no garantiza HA. | Fijar SLO, placement y recuperación en ADR. |

Para GoTrue es viable preservar identidad si se restauran UUID,
credenciales verificables y referencias de negocio, con el mismo issuer,
audiencia y firmante. La supervivencia del refresh requiere estado
consistente, versiones y configuración equivalentes; una recarga de la UI
puede descartar su sesión en memoria. Para Dex, si se autoriza otra
migración, preservar issuer, UUID/identidad del conector local, ID y secreto
de cliente, callbacks, claves y SQLite. Verificar el par issuer/sub y la
asociación de Outline antes de tocar su origen. No se compararon sujetos
reales ni se ensayó continuidad en esta auditoría.

## Alternativas y recomendación propuesta

| Alternativa | Coste, ventaja y condición |
|---|---|
| A. CT con Dex y SQLite local | Traslado de la implementación de CT633 con poco cambio de estado; requiere mover la ruta pública y probar recuperación/rotación. SQLite limita concurrencia y HA según upstream. Esta alternativa aplica al servicio de Outline. |
| B. CT con DB independiente | **Recomendada para crm-auth con GoTrue y PostgreSQL dedicado**. Puede residir inicialmente en el mismo CT si SLO y capacidad permiten; no depende de CT618. Si se estudia Dex con PostgreSQL, la conversión SQLite es otro proyecto con prueba de migración de estado y claves. |
| C. CT con DB compartida | Menor administración, mayor acoplamiento operativo. Usar Supabase de CT618 incumple la aceptación. Una base externa a CT618 puede ser viable con separación de roles, backup y SLO, a cambio de la dependencia residual. |

Propuesta IaC: inventario YAML y módulo Terraform existente, LXC no
privilegiado sujeto a ensayo de compatibilidad; Compose con digest fijo,
red dedicada y persistencia de PostgreSQL separada, secretos fuera de
Git, etiquetado y respaldos externos. Firewall: permitir CT109 al puerto
auth, CT610/616 a métricas/sondas, salida SMTP a CT632 y gestión autorizada.
DB local sin publicación o enlace TLS verificado si se aloja fuera.
Configurar checks internos, Blackbox TLS público, panel latencia/errores
y prueba de alerta; logs agregados con retención y exclusión de secretos.
Probar arranque DB → migraciones → health → proxy, segunda aplicación
sin recreaciones y upgrade/rollback en aislamiento. El dueño asignará
VMID, IP y recursos tras validar inventarios PVE/DNS/DHCP y margen de
storage. No se propone un dominio nuevo.

Orden de magnitud para planificar el ensayo, sin reserva: laboratorio
con 1–2 vCPU y 1–2 GiB para GoTrue más PostgreSQL, sujeto a RSS pico,
conexiones, tamaño real de auth, WAL y concurrencia. Swap y disco quedan
pendientes de medir presión y calcular datos + WAL + temporales de restore
+ margen operativo. Los 17,09 MiB instantáneos de GoTrue excluyen DB.
Inventario vivo observado llega al CT638 y contiene CT9618/9619, pero eso
no prueba disponibilidad de VMID o dirección. Consultar reservas, recursos
del clúster y ocupación efectiva antes de seleccionar placement.

## Migración, reversión y aceptación propuestas

1. Cerrar el inventario e identificar tablas, funciones, extensiones,
   grants, migraciones y dependencias del esquema. Definir SLO, ventana,
   RTO/RPO, disponibilidad de correo y umbrales de corte.
2. Capturar configuración privada, imagen, cadena TLS, enlace proxy,
   roles SQL, material JWT y respaldo coherente de identidad. Ensayar
   restauración cifrada antes de preparar corte. No copiar una DB activa
   como archivos ni probar con secretos/usuarios productivos expuestos.
3. Provisionar tras aprobación por Terraform acotado y Compose versionado.
   Ensayar con estado aislado y ruta/CA de prueba. Verificar equivalencia
   del contrato con el origen canónico sin publicar el upstream alternativo.
4. En ventana aprobada, congelar las mutaciones de identidad, transferir
   el delta final, validar consistencia y habilitar un único escritor.
   Validar Nginx, conmutar el upstream, conservar origen y cinco rutas,
   probar sintéticos más usuarios de aceptación, monitorizar y observar.
   La pausa de escrituras y el TTL corto pueden causar interrupción.
5. Declarar aceptación solo después de comprobar continuidad y realizar
   una prueba controlada con CT618 fuera de servicio. Mantener el despliegue
   previo recuperable. Retirarlo en otra intervención, con backup y aprobación.

**Reversión** ante fallo en login/refresh/reset, UUID o cuenta distinta, rechazo
de tokens previamente válidos dentro del TTL, caída de health o ausencia
de señales operativas. Detener tráfico y escrituras antes de devolver el
proxy. Si el destino nunca escribió, restaurar upstream anterior validando
config y recarga controlada. Si hubo escrituras, conservar copia de ambos,
reconciliar o restaurar el estado final al origen según el ensayo y el RPO
aprobado. Evitar reactivar sesiones revocadas o aplicar dos escritores.
Validar login, claims, refresh y estado de cuenta tras volver; mantener
evidencia y backups hasta aceptación formal.

| Prueba | Criterio |
|---|---|
| Superficie y TLS | Cinco rutas y métodos esperados, TLS y cadena válidos, DNS desde redes de uso. CRM discovery/JWKS siguen 404 si así lo exige el contrato. Dex discovery y JWKS 200 y sin cambio de issuer. |
| CRM autenticación | Contraseña correcta/incorrecta, token fresco/caducado, refresh, reutilización rechazada según política, logout y reset. Redirect ajeno denegado y registro público desactivado. |
| Identidad y permisos | Cuenta existente conserva UUID y datos, claims/audiencia/roles iguales. Sin duplicados. 401/403 cruzados. Webform, LinkedIn y notificaciones sin regresión. |
| Outline/OIDC | Código, intercambio, logout, scopes, claims, JWKS, refresh si el cliente lo solicita y denegación de callback inválido en ensayo autorizado. Misma asociación de cuenta y propiedad. Repetir para cada consumidor adicional confirmado. |
| Operación | Reinicio controlado mantiene estado; restauración limpia recupera identidad, claves y sesiones esperadas; alertas verificadas; segundo plan sin cambios, segunda aplicación sin recreación. |
| Desacoplamiento | Con CT618 detenido en ventana aprobada, el proveedor independiente sigue emitiendo/renovando tokens mediante un cliente o sonda fuera de CT618; Outline sigue autenticando. Al recuperar CT618, CRM vuelve a usar sus cuentas existentes. Prueba de caída de nodo solo si el SLO la exige. |

## Revisión documental

Los siete diagramas se renderizaron como PNG con PlantUML de CT635 y se
inspeccionaron visualmente el 3 de diciembre de 2026. Los circuitos de
GoTrue y Dex aparecen separados. El objetivo, la migración y el rollback
se rotulan como propuestos. Las automatizaciones externas están indicadas
como no verificadas. GitHub no reportó checks para este PR. La aprobación
y la integración siguen pendientes del propietario.

## Pendientes que condicionan el diseño y la ejecución

Necesarios: inventario de usuarios e identidades por recuentos, grants y
dependencias del esquema consultados en solo lectura; estado y restore de
copias, capacidad/picos, TLS interno y DNS vistos por consumidores; titular
y método de validación de cada integración; estado efectivo de scopes,
asociación de cuentas y rotación cuando afecten a continuidad. Confirmar
qué alcance prefiere el propietario si su objetivo real es centralizar OIDC
de Outline. Infra-auth GoTrue y federación de identidades son decisiones
distintas. Siguiente paso: ADR de alcance y prueba aislada de separación
de PostgreSQL. Ver [backlog](INFRA-AUTH-EXTRACTION-BACKLOG.md) y
[diagramas](infra-auth-extraction.puml).
