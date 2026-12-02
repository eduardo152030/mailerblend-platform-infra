# CT637 · Candidato local L3-P y propuesta de aceptación

02/12/2026, Europe/Madrid. Fase 3I, Draft #159, rama
`feature/sistenovo-crm-attribution-v1`, inicio de ronda `4f434b747272dd85b5783006eddcd25a039cfa3c`.
[Preflight original](CT637-L3-PREFLIGHT.md) · [Plan de fase](SISTENOVO-PHASE-3I.md) ·
[Runtime QA](../../../services/infra-sistenovo-qa/runtime/README.md) ·
[Recuperación](../../../services/infra-composable-crm/recovery/RECOVERY.md).

## Candidato y revisión

Web local exacto `bb7014922cbb8baf1e2e5d9a9db785a5af89bb73`.
Modo `attribution-integrated-qa`, captura y transmisión activadas, origen
`https://qa-web.mailerblend.com`, submit relativo al mismo origen, habilitación
expresa CT637. El perfil local conserva su guarda propia. En el candidato se
eliminan loader e iframe de tags y se fija noindex. El revisor debe verificar
el bundle, comparar el diff completo con la base del Draft #8 y el incremental
con `40e272bc3401c79944687bdf0157b7055addaa4e`, comprobar origin, modo y flag,
y repetir la matriz positiva y las negativas de build. Registrar dictamen, SHA
del commit y SHA del artefacto. Publicación Web sigue BLOCKED por el webhook
activo y la falta de auditoría Amplify autenticada.

El manifiesto del paquete fija `linux/amd64`, revisiones, IDs Docker y SHA-256
por archivo. La API y UI proceden de `5679352dac289c748961b62a3ee72865d4760117`.
Lambda Node 20 procede de `f17705a6f07a380ef0c0bfcc2210ee96cd634ce7`.
El render local usa las mismas tres capas Compose que `candidate-plan`.
El override fija los dos IDs, `pull_policy: never`, perfiles y enlace
`192.168.1.74:18443`. En el futuro usar `--no-build --pull never`; no usar
el comando de arranque heredado, que permite compilar.

## Controles PRE

| PRE | Estado y evidencia L3-P | Aceptación propuesta |
|---|---|---|
| 01–02 | PASS histórico de auditoría | B1 comprueba nuevamente CT, host, montajes y alcance. |
| 03 | BLOCKED. Huellas instaladas observadas; commit Web previo sin identificar. | B1 identifica la fuente o el dueño acepta expresamente restaurar el árbol desplegado byte a byte, verificado por huellas. |
| 04 | Identidades registradas en preflight y manifiesto de ronda. | B1 reconcilia cuatro Drafts y SHAs locales. |
| 05 | Imágenes y archivos candidatos verificables localmente. | B1 verifica transferencia, SHA-256, arquitectura y carga por ID. |
| 06 | BLOCKED. Paquete disponible para revisión independiente. | B1 exige revisión favorable del SHA/artefacto Web exacto. |
| 07–08 | PASS histórico en LAN y TLS. | B1 revalida DNS, host TLS y confianza con los dos nombres QA. |
| 09 | PASS local. Nginx probado para submit, bootstrap, receipt y denegación normalizada. | B2 comprueba rutas reales, incluyendo denegación interna por proxy. |
| 10 | PASS local con rol escritor QA, Auth y fixture segregados. | B2 comprueba catálogo, permisos y negaciones usando roles efectivos. |
| 11 | PASS histórico, secuencia 21 → 22 definida. | B1 revalida versión, baseline y extensiones antes de aplicar. |
| 12 | PASS local de generación y arranque seguro. | B1 prepara custodia; B2 verifica permisos, scope y ausencia de valores en logs. |
| 13 | Dos redes internas, CSP mismo origen y worker opt-in. Egress de CT637 sin probar. | B1 prepara aislamiento; B2 verifica egress efectivo desde namespaces y rutas dual-homed. |
| 14–15 | PASS histórico controles de navegador y topología Mailpit. | B2 revalida allowlist, SMTP y ausencia de puertos; B3 acredita entrega aislada. |
| 16 | BLOCKED. Procedimiento reproducible; backup real QA aún pendiente. | B1 valida backup, legibilidad, material de rollback y compatibilidad. |
| 17 | BLOCKED. Cierre acotado documentado. | B1 acredita cierre antes de instalar; B2 mantiene cierre y B3 registra reapertura. |
| 18 | PASS histórico, 11 GiB libres y BD de unos 15 MB. | B1 mide espacio, RAM y capacidad actuales antes de transferir/cargar. |
| 19 | PASS local de negativos Web; egress efectivo pendiente. | B1 compara montajes y destinos; B2 verifica tráfico efectivo sin conectar a producción. |
| 20 | Render y política candidatos locales. | B1 ejecuta `candidate-plan` en la raíz y host QA verificados; B2 compara con estado aplicado. |

## Propuesta de ejecución, pendiente de aceptación

**L3-P.** Fijar y revisar fuentes, imágenes, evidencia local y esta secuencia.
La matriz local histórica 40/40 se conserva. La verificación aislada local del
candidato no eleva casos a L3.

**L3-B1.** Con revisión Web aprobada y permiso explícito para esta secuencia,
verificar VMID 637, hostname, disco, DNS/TLS y ausencia de destinos productivos.
Validar manifiesto en staging protegido. Con la composición actual y directorio
verificado, detener solo `tls-upstream` para cerrar ambos hostnames privados sin
tocar CT109. Verificar desde LAN que no se cargan preview, CRM ni endpoints de
intake. Mantener el ingreso cerrado durante backup e instalación. Registrar
imágenes actuales y conservar copias de Web, handler, Compose y configuración,
huellas y metadatos de permisos. Guardar `qa.env` anterior en copia protegida
fuera del paquete y de logs. Calcular capacidad usando tamaño comprimido y
expandido de paquetes e imágenes, backup y reserva para conservar las imágenes
anteriores; comprobar `df`, memoria y Docker antes de copiar o cargar.

Con el Postgres QA sano y escribientes detenidos, guardar un dump custom
`docker compose ... exec -T postgres pg_dump -U postgres -d sistenovo_qa -Fc`
en el directorio de backup QA con `umask 077`, sin terminal ni redirección de
credenciales a logs. El servicio `postgres` se verifica con la composición efectiva
antes de ejecutar. Ejecutar `pg_restore -l` con el cliente de la misma versión
sobre el dump, comprobar catálogo y código de salida, calcular SHA-256 y
registrar tamaño, fecha, base y acceso. Correlacionar el dump con el conjunto de
rollback de runtime. Detenerse ante cualquier fallo. Este control no requiere
restauración ni activación de WAL en CT637.

En los archivos de estado protegidos usar `candidate-secrets.py` para autoridad
dedicada y Fernet v1, con scope `ct637`. Los valores permanecen en el archivo
0600 creado de forma exclusiva y se entregan solo a los servicios que los
necesitan. El JS de autenticación pública deriva del JWT anon QA verificado,
sin claves de servicio. Verificar permisos y variables por nombre/presencia.
Cargar archivos Docker por SHA, comparar IDs, renderizar `candidate-plan` y
conservar las redes internas antes de cualquier arranque candidato.

**L3-B2.** Con ingreso cerrado, aplicar 21 → 22 → 26 con `ON_ERROR_STOP=1`,
tras confirmar base y rol administrador. Ejecutar la composición candidata
con `--no-build --pull never` por servicios, excluyendo TLS upstream y worker.
Validar arranque y health, receipts y autoridad privada positiva y negativa,
alcance de permisos y monitoreo de logs redactados. Probar el aislamiento real
de proxy, preview, gateway, API, worker desactivado y TLS upstream, incluyendo
rutas de red dual-homed. Usar canarios QA controlados y metadatos de rutas para
egress; nunca enviar datos, tráfico de prueba ni anuncios a producción.
Revisar la conectividad permitida del puente interno y el bind LAN. Cualquier
fallo retiene el cierre.

**L3-B3.** Solo al aprobar readiness, reabrir el upstream privado controlado y
ejecutar la matriz aplicable con leads sintéticos, Chromium allowlist, UI QA,
SQL y observabilidad. Habilitar el worker únicamente por el perfil
`qa-mailpit-verified` después de inspeccionar destino, red, puertos y ausencia
de relay. Probar Mailpit con correo sintético. Repetir pruebas de egress y
redacción y registrar el manifiesto exacto ejecutado.

| Gates | Etapa que aporta la evidencia |
|---|---|
| G01 | B1–B2, todos los PRE requeridos antes de abrir. |
| G02–G04 | B1, revisión exacta, backup legible e instalación verificada por ID. |
| G05–G06 | B2, migraciones y grant por rol, rutas privadas verificadas. |
| G07–G11 | B3, cadena, Google/Microsoft sintéticos, consentimiento, ambigüedad, bootstrap y claims. |
| G12–G15 | B3, pérdida y reload, concurrencia/replay, retiro/TTL, enlace por formulario y oportunidad. |
| G16–G19 | B3, scoring ADR-22, identidad/supresión, permisos y redacción UI, outbox/Mailpit. |
| G20–G21 | B2 confirma aislamiento y redacción. B3 repite bajo carga sintética. |
| G22 | B1 verifica cierre y protección; B2 retiene cierre y B3 documenta reapertura. |
| G23 | L3-P preserva 40/40 y B3 informa los escenarios realmente ejecutados. |
| G24 | L3-P fija huellas, B1 verifica transferencia y B3 registra lo verificado en ejecución. |
| G25 | L3-P y todas las etapas comprueban alcance, sin producción, merges ni Fase 4. |

**Rollback.** Cerrar TLS upstream de inmediato y aislar candidatos. Conservar
dump, runtime y datos. Restaurar los archivos de runtime y referenciar los IDs
anteriores verificados solo dentro del permiso otorgado. No revertir SQL ni
restaurar la BD con este procedimiento. Si hay IDs reservados o cambios de
compactación que el binario previo no entiende, conservar ingreso cerrado hasta
resolver compatibilidad y conciliación. Verificar no duplicación y registrar el
estado antes de cualquier reapertura.

Pendientes de autorización: revisión favorable Web para SHA y build exactos,
aceptación explícita de esta secuencia, decisión de rollback sobre procedencia
Web anterior si sigue sin identificarse y permiso acotado a CT637 para backup,
cierre, custodia, instalación, migraciones, validación y reapertura privada.

## Regresión y recursos locales

Los ocho perfiles Web y negativos de producción, fixture sin flag y origen
ajeno se comprobaron en Chromium y en builds separados. Los casos E2E-09-A–H
y E2E-24 pasaron en Chromium, nginx, gateway, handler Node, CRMAPI y PostgreSQL
16 de laboratorio. La prueba cubrió autoridad directa con 200/404,
denegaciones normalizadas por proxy, receipt público reducido a estado,
CSP de mismo origen, rol escritor sin lectura de cifrado y rol Auth sin
lectura de intentos. El entorno de laboratorio redirigió el hostname QA a loopback.

Los árboles QUALITY-02 se probaron por separado del paquete. CRM, candidato
`5679352d` más lint `d754d239`, árbol
`dffce17070f9ea0744b1b24bf4361a4970184f59`, 0/12. Web,
`bb701492` más lint `c7cf27cc`, árbol
`b50c9d9dedc57aebf8729a65b3a384f326a7cf4a`, 0/8.
Ambos pasaron TypeScript, build y pruebas existentes. Huellas del listado
SHA-256 de dist: CRM `5fe6f0d581cf186413c1fe3a1e0402f1a4a4d4bff88d14934a456ab338b003e0`,
Web `0d9924c1ecc0e5862d7d07212e1c077d002cc2217aadbd1acf5c7dae21f4538d`.
CRM-G29 y WEB-G14 siguen FAIL en HEADs sin la corrección independiente.

Las dos imágenes Docker ocupan juntas 231 MiB de archivos sin comprimir.
Reservar 2 GiB para staging, descompresión, carga y copias temporales, además
del espacio de rollback y de los volúmenes existentes. La cifra histórica
de 11 GiB proviene del preflight y debe comprobarse de nuevo. La carga con
Docker y la conectividad efectiva de las redes en CT637 quedan por validar.

## Ejecución L3 del 02/12/2026

Ronda iniciada en `8c787ee5c4fa8ba4311c2643cfa4a6ea3dc9136e`, worktree
`/tmp/sistenovo-crm-phase3`, rama `feature/sistenovo-crm-attribution-v1`,
[Draft CRM #159](https://github.com/eduardo152030/mailerblend-platform-infra/pull/159).
El Product Owner aprobó L3-EXEC y ROLLBACK-02. El revisor separado reprodujo
el build Web `bb7014922cbb8baf1e2e5d9a9db785a5af89bb73` a partir de Git
y comparó todo el árbol byte a byte con la transferencia
`289f38991adaae57ad32a36935d94d8183f91256414d187d033ca9326d437f6e`.
Comprobó las guardas QA, capability, origen y los perfiles positivos y
negativos en Chromium. Script Web SHA-256
`61e98a6c1ef61ea435fe8670a749dbb4286bc77802e04c99453341e6ec83bb10`.

### B1 y B2

B1 PASS. Host y LAN verificados por SSH estricto y TLS. Con los escritores
detenidos, se verificó el backup custom QA por `pg_restore -l` y SHA-256,
así como el tar de runtime, IDs anteriores y manifiesto Web archivo a
archivo. El dump de 378.290 bytes quedó protegido en CT637, fuera de Git.
El puerto CT637 18443 quedó cerrado antes del backup y de instalar.
Se preservaron imágenes anteriores, archivos exactos del runtime, TLS
e inventario. Se conservaron los secretos previos y se generaron claves
QA separadas con `candidate.env` en 0600.

B2 PASS. PostgreSQL 16.16 en `sistenovo_qa` con `archive_mode=off`.
Migraciones 21 → 22 → 26 aplicadas con `ON_ERROR_STOP=1`. Verificados
API ready, UI, Web por hash, autoridad 200/404, denegaciones normalizadas
del proxy, bootstrap y lookup mínimo, escritura QA y aislamiento de Auth
y del texto cifrado. Nginx validó configuración.

Docker 29 asignó IDs de manifiesto a las imágenes cargadas. Se verificó
en un export del daemon que los manifiestos cargados referencian los
bytes exactos de configuración del paquete. Identidades efectivas:

| Componente | Fuente o SHA-256 | ID efectivo |
|---|---|---|
| Web | `bb7014922cbb8baf1e2e5d9a9db785a5af89bb73` | HTML `7190f6f89b7609acfb0a4982175d80258175d6e5dab23a95a9fb065122756b43` |
| Lambda | `f17705a6f07a380ef0c0bfcc2210ee96cd634ce7` | bundle `3e79b96663819ed2322e75efce8aeb65c3ae0c542e4f32c64c8a10a2526f8b70` |
| CRM API | `5679352dac289c748961b62a3ee72865d4760117` | `sha256:2d7bfa68ed350ef7fd01766724ba5d93a99a3f36edee72e54bd8517dc2e00517` |
| CRM UI | `5679352dac289c748961b62a3ee72865d4760117` | `sha256:60504603d079bec755ba7d568b3c5fc9e789e65c8679a261ed2234f3025c124d` |

Docker 29 omitió la publicación desde redes internas. El ajuste
versionado conserva los servicios en red interna y conecta únicamente
el TLS upstream a un bridge IPv4 dedicado. La tabla nft de CT637
descarta conexiones nuevas desde ese bridge y limita el ingreso a CT109
por el bind LAN de CT637. El upstream admite el cierre B2 con
`candidate-edge-check` y la reapertura con `candidate-ingress`.
Dos canarios sintéticos probaron bloqueo hacia el host y otro bridge.
Los demás namespaces carecen de ruta por defecto. Se corrigió asimismo
el modo del JS que contiene solo el JWT anónimo QA, para que nginx pueda
leerlo con umask 077. No cambiaron el Web revisado, Lambda ni las imágenes.
El overlay habilita avisos comerciales a un único destinatario sintético
y el worker opt-in entrega exclusivamente en Mailpit.

### B3 y límites de aceptación

La LAN resolvió ambos nombres a CT109 y verificó TLS. CRM respondió 200,
DB ready y ruta reservada 404. La preview mantuvo Basic Auth 401 para el
caso anónimo. El acceso TCP directo a CT637 desde otro cliente LAN quedó
bloqueado. Chromium autenticó un operador en CRM UI por LAN, abrió el
listado y comprobó una proyección sin datos privados.

Chromium ejecutó el Web con el origen QA y transporte administrativo
SSH hasta la preview real de CT637. La cadena siguió por nginx, gateway,
Lambda, CRMAPI y PostgreSQL. Pasaron E2E-09 A–H, GBRAID y WBRAID. Cada
intento exitoso produjo un recibo, un formulario y una oportunidad.
Hubo seis snapshots con proveedor, uno ambiguo sin ganador y tres casos
con cero snapshots. La prueba asertó el bono ADR-22 en los casos pagados.
Con el outbox habilitado, el replay y la pérdida de respuesta con recarga
de la misma pestaña dejaron un recibo, un formulario, una oportunidad,
un snapshot y un evento. La fixture privada resolvió y suprimió la
identidad E2E-24 preservando el recibo, formulario y oportunidad. Dos
peticiones concurrentes con la misma capability respondieron 200/200 con
un recibo, un formulario, una oportunidad y un outbox. Mailpit confirmó un
mensaje y un evento enviado en un intento para el formulario del replay,
sin duplicados. Un control de salud intermedio verificó dos eventos
sintéticos enviados en un intento y cero pendientes. Dos envíos del
mismo contacto mantuvieron formularios, oportunidades, recibos y snapshots
independientes. Una evidencia expirada produjo recibo, formulario y
oportunidad sin snapshot ni bono Ads. En los servicios candidatos se
verificó ausencia de claves, cabecera capability y emails de fixture en
la muestra de logs revisada.

B3 BLOCKED para aceptación completa. La prueba Web autenticada desde LAN queda pendiente de
acceso Basic Auth de QA. Los demás escenarios de la matriz conservan su
evidencia L2 previa. No se repitió PITR ni se inició Fase 4. R6 #113 sigue
abierto. Publicación de Web/Amplify y merges permanecen pendientes de su
proceso de release.

### Custodia Basic Auth y siguiente paso

El vhost de CT109 `/etc/nginx/conf.d/sistenovo-qa.conf` usa
`/etc/nginx/sistenovo-qa/preview.htpasswd` (0640, root:www-data).
El directorio protegido de staging original conserva una copia .htpasswd.
El runner histórico `runtime/test-equivalence.py --state <directorio>`
espera un archivo protegido `preview-pass` bajo ese directorio. La
referencia se comprobó en Git, CT109 y el aprovisionamiento. La búsqueda
acotada de metadatos de PVE, CT109, CT637 y el equipo de trabajo no localizó
ese archivo ni una referencia a un gestor en el deploy original. Ningún
hash, valor o credencial se volcó ni se modificó. Se mantiene la misma
configuración de autenticación en CT109.

CT637 queda sano y con ingreso privado. Para cerrar B3 falta recuperar
la credencial original por el canal de custodia y ejecutar el ensayo Web
autenticado por LAN. Mantener Fase 4a pendiente hasta aceptar B3 y resolver
los gates de release aplicables.


## Cierre L3-B3 desde LAN

02/12/2026, Europe/Madrid. Ronda iniciada en
`29f892daa1915a184c84c011531215c81639a6d1` en la rama
`feature/sistenovo-crm-attribution-v1` del [Draft #159](https://github.com/eduardo152030/mailerblend-platform-infra/pull/159).

El Product Owner autorizó agregar exclusivamente `sistenovo-qa-runner`
en el vhost Web QA de CT109. Se verificó una única referencia activa al
archivo `/etc/nginx/sistenovo-qa/preview.htpasswd`, exclusiva del vhost
`qa-web.mailerblend.com`, con ACL LAN vigente. El archivo conserva
`root:www-data` y modo 0640. Se conservó byte a byte el contenido previo
y se añadió una entrada. La validación `nginx -t` pasó y la autenticación
funcionó sin reload. Las huellas del archivo antes y después se guardaron
junto al backup en el estado protegido. La credencial queda en CT109,
`/root/sistenovo-qa-runner/preview-pass` (0600, directorio 0700).
El [runbook](../../../services/infra-sistenovo-qa/runtime/README.md)
documenta cómo recuperarla en memoria por SSH estricto.

**L3-B3 PASS. Aceptación integrada L3 y Fase 3I funcional DONE.**
Desde LAN se verificó DNS privado, TLS válido y HTTP 401/401/200 con
acceso anónimo, incorrecto y autorizado, respectivamente. Chromium
navegó de landing a Contacto por el ingreso HTTPS real. Se reutilizaron
E2E-09-A/B/C. Los tres casos tuvieron un recibo, un formulario, una
oportunidad y un evento outbox por envío. Google GCLID y Microsoft MSCLKID
persistieron cada uno un snapshot y obtuvieron el bono de 10 puntos
ADR-22. El caso denegado conservó la alta comercial y tuvo cero
snapshots y cero bono. El replay de Google conservó la identidad
comercial y la recarga reconcilió el recibo. CRM UI autenticado comprobó
la proyección redacted y el 404 de autoridad. Mailpit registró tres
mensajes para tres eventos, todos enviados en un intento, sin duplicados.

CT637 queda operativo y la matriz funcional local 40/40 se conserva.
Fase 4a queda preparada para el siguiente encargo autorizado. Sus
entradas serán el modelo y los recibos de atribución validados, el
snapshot de consentimiento de cada envío y los requisitos ADR-08/09/10
para vista SQL, idempotencia y exportación manual sintética.
Release productivo, Amplify y R6 #113 conservan su propio seguimiento.
