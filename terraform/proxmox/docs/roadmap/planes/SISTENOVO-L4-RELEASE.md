# Sistenovo · L4 de producción

02/12/2026, Europe/Madrid. Preparación autorizada y regresión CT637
pendiente de autorización. Fase 3I y Fase 4a conservan su aceptación QA.
[ADR y criterios](SISTENOVO-ATTRIBUTION-PLAN.md) · [Fase 4a](SISTENOVO-PHASE-4A.md).

## Candidatos y dependencias

Rama CRM `feature/sistenovo-l4-release`, worktree `/tmp/sistenovo-l4`.
Se partió del Draft #161 `f6a187c7e607d86f433a628600baea00093075ad`,
apilado sobre #159 `640c43c449fd7bdf01c4267c1f865126ca087121`. Se
integró localmente #160 `d754d239609484e055f6aabe40225233503f6b2b`
con su historial. El main remoto comprobado fue
`6e2a57d650937cba9919144bb0f86fbb27de53be`. El paquete QA usa las
siguientes revisiones ejecutables. Las huellas de imágenes y archivos del
paquete quedan en su manifiesto.

| Candidato | Commit | Árbol |
|---|---|---|
| CRM API/UI | `c8def932302c865477c46b399dc8cc40d34f5bc8` | `c191ef99e2074985925338ca1498fe876fe70f62` |
| Web | `e81f9641af3f3574e57a492020111ab2c2df1b6b` | `cd2013c3dec03d677a9e87ef3a46b19f3008d204` |
| Lambda | `6ca6b07debc06c3896d54eaa10b7b6fcd4138cf9` | `ace7087644469fc934f00121129da7e25c9f6dfb` |

Web conserva el candidato local `bb701492` y la corrección independiente
`c7cf27cc`; la integración local aplica esa corrección una vez. Lambda
parte de `f17705a6` y añade TLS verificado. Se verificaron los main remotos Web `c9cfca02f366025b3c509e2965e59165cff14f7b` y Lambda `f42c1a999cc3d1e31ef701b6791d296931563a49`. Se mantienen los cinco Drafts
originales. Para el merge eventual, el propietario integra primero #159,
reorienta #161 a main y verifica que el diff conserva solo 4a. Integra
#160 y #161 en el orden reconciliado y finalmente los cambios exclusivos
L4, comparando el árbol con el candidato ensayado. Si el historial cambia,
verificar nuevamente el árbol y main. Coordinar Lambda y Web por separado
porque sus publicaciones tienen disparadores externos.

## Captación y consentimiento · enmienda ADR-19

PR Web #7 está implementado. El objeto exacto
`c9cfca02f366025b3c509e2965e59165cff14f7b` fue auditado. Amplify #86
y 01/12/2026 corresponden al despliegue reportado.

| Fuente exacta Web #7 | Comportamiento |
|---|---|
| [index.html:4–14](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/index.html#L4-L14) | Defaults Google Consent Mode v2 y UET denegados. |
| [index.html:16–38](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/index.html#L16-L38) | Clave, versión, timestamps y caducidad de seis meses UTC. |
| [index.html:40–74](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/index.html#L40-L74) | Google, Microsoft y Clarity, borrado de cookies de medición. |
| [index.html:76–103](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/index.html#L76-L103) | API, evento y aplicación antes de GTM. |
| [CookieBanner.tsx:8–25](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/src/components/shared/CookieBanner.tsx#L8-L25) · [69–75](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/src/components/shared/CookieBanner.tsx#L69-L75) | Mostrar, aceptar, rechazar y cerrar como denegación. |
| [Footer.tsx:38–44](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/src/components/layout/Footer.tsx#L38-L44) · [vite-env.d.ts:3–8](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/blob/c9cfca02f366025b3c509e2965e59165cff14f7b/src/vite-env.d.ts#L3-L8) | Configurar cookies y contrato TypeScript consumido. |

La fuente de verdad es `sistenovo_consent` + `consent_update`. La
extensión `readRecord()` reutiliza el mismo lector y deja intacta la
API `read()/save()`. La decisión única alimenta `ad_storage`,
`analytics_storage`, `ad_user_data`, `ad_personalization` y
`microsoft_ad_storage`. Se mapea v1 a `sistenovo-consent-v1` y
`savedAt` a RFC3339 UTC. Google y Microsoft reciben los permisos
efectivamente representados. Meta, LinkedIn y TikTok quedan unknown.
La fixture granular se mantiene en QA. El registro central de decisiones
y la extracción del módulo reutilizable quedan como mejoras futuras.

```mermaid
flowchart LR
  B["Banner Web PR #7 · implementado"] --> S["sistenovo_consent y consent_update"]
  S --> A["Attribution Engine"]
  A --> L["Lambda y capability del recibo"]
  L --> C["Snapshot CRM por formulario"]
  C --> E["Elegibilidad, exportación y supresión"]
  S -. "Mejora opcional" .-> R["Registro central futuro"]
```

CRM registra procedencia `browser-snapshot:v1` y estado
`SNAPSHOT_VALIDATED`. Valida permisos compartidos, versión, tiempo,
scope y capability. Es validación del snapshot enviado por el navegador.
QA conserva evidencia separada. Se mantiene la comprobación de proveedor
y finalidad, el TTL y el bloqueo de export o descarga tras supresión.
La autorización del Product Owner no constituye una certificación RGPD.

Al retirar permiso, el motor detiene captura/transmisión y limpia
atribución local. Propaga la retirada para referencias identificables
mediante las capabilities existentes, conservadas en la pestaña hasta
caducidad. Envíos sin referencia, referencias de otras sesiones o
capabilities vencidas requieren el flujo de privacidad del CRM. Borrar
cookies no revoca históricamente todas las filas. El recibo y los datos
comerciales se conservan.

El flujo comercial permanece disponible al faltar permiso, incluso si
bootstrap falla antes de enviar. Las reservas existentes conservan
reconciliación fail-closed. La activación productiva exige flags
explícitos coordinados en Web, Lambda y CRM, scopes y orígenes productivos,
rutas y secreto de autoridad. El export productivo exige
`CRM_OFFLINE_MANUAL_PRODUCTION=1`, base esperada, login miembro de
`crm_offline_export_production`, JWT de operador, provenance
`browser-snapshot:v1`, objetivo y permisos aplicables. Ambas opciones QA
y producción juntas cierran el export. Los perfiles permanecen apagados
por defecto.

## Catálogo, custodia y publicación

CT618 inspeccionado en READ ONLY. PostgreSQL 16.11, base `postgres`,
archive_mode off. Recibos, cualificación, campos de oferta y
`conversiones_offline` presentes. Intentos V1, identidad, supresión y
lotes ausentes. Los roles del API y Auth son distintos y no tienen
superusuario, BYPASSRLS ni privilegios de creación de roles o bases.
La copia restaurada debe acreditar también propiedad e herencias.

Aplicar 21 → 22 → 23 → 24 con ingreso cerrado y detenerse ante cualquier
error. [Grants de producción](../../../services/infra-composable-crm/database-schemas/24_offline_release_grants.sql)
requieren nombre de base y roles observados, segregan export y dejan el
trigger productor pausado. El grant 26 corresponde a QA. El login de
export se provisiona separadamente por DBA tras autorización. Mantener
secreto de autoridad, keyring de identidad por versión y clave Fernet
de lote en custodia separada, con acceso mínimo y referencias en
configuración. Preservar versiones de descifrado hasta caducidad de
datos respaldados. Rotar autoridad y clave de lote con prueba de
rollback, sin revelar valores. El recovery requiere restauración
aislada, verificación de recibos y ledger de supresión firmado con
registro de corte, continuidad y reconciliación de artefactos emitidos.
La autorización final ya cubre backup y custodia. El ensayo aislado figura al final; la copia final con escritores drenados se toma antes de migrar.
WAL permanece en su configuración vigente.

GitHub muestra un webhook Amplify activo con evento push. El buildspec
versionado ejecuta build frontend y contempla publicación backend por
rutas. Falta acceso AWS autenticado para verificar app, región, auto-build,
previews y webhooks en Amplify. No publicar la rama Web ni Lambda hasta
verificar los disparadores efectivos bajo la autorización L4-PUBLISH. Los bundles locales
verificados preservan ambos candidatos.

R6 #113 sigue abierto. Se corrigió el bypass de verificación del
certificado y se exige STARTTLS fuera de 465 en Lambda. La ejecución
conservará el SMTP desplegado hasta verificar CA/hostname del relay y
autorizar la transición. Mantener apagados los productores de avisos
nuevos hasta decidir propietario único, política ante acuse incierto,
reconciliación y retry. SMTP puede entregar aunque se pierda el acuse.
El Message-ID estable facilita conciliación; no garantiza dedupe de
un relay. Esta ronda no contactó SMTP.

## Objetivos a confirmar por operador

Para **Google Qualified**, **Google Won**, **Microsoft Qualified** y
**Microsoft Won**, registrar nombre exacto de acción, cuenta/entorno,
ventanas de clic y carga, moneda y zona, reglas de valor y prueba de
mapeo. Qualified debe admitir valor vacío; comprobar que el objetivo
no lo sustituye por importe no aprobado. Won debe aceptar neto
contractual y moneda ISO. El candidato emite timestamps UTC con offset.

- Google. Confirmar términos ECL y conexión de fuente Data Manager; mapear
  nombre, Event Time, Order ID, Email SHA-256, GCLID opcional, valor y
  moneda. Confirmar lookback del conector real y comprobar que el tag
  de captación usa la configuración y consentimiento aprobados. CSV
  manual conserva alias `+`. No mapear GBRAID/WBRAID en este formato.
  [Google Data Manager](https://support.google.com/google-ads-data-manager/answer/14184381)
  · [Normalización manual](https://support.google.com/google-ads-data-manager/answer/13762359).
- Microsoft. Obtener la plantilla vigente del objetivo Offline Conversions
  y mapear Microsoft Click ID, Conversion Name, Conversion Time, Conversion Value
  y Conversion Currency. Confirmar MSCLKID, configuración de duplicados,
  ventanas del objetivo y tope de 90 días desde clic para importación.
  [Microsoft Offline Conversions](https://github.com/MicrosoftDocs/Advertising/blob/main/advertising/msa-help/hlp_BA_CONC_UETv2OfflineConversion.md).

Ningún valor específico de cuenta fue aprobado o supuesto. El operador
valida el mapeo antes del primer archivo real bajo autorización separada.
`exported` acredita emisión del archivo y no indica aceptación de Ads.

## Secuencia de release y puntos de parada

Ejecutar cada paso con su autorización y evidencia. Este documento no
acredita ejecución en CT637 ni producción.

1. Comparar SHA/tree con manifiestos, `sha256sum -c SHA256SUMS`, CI y
   comprobación de webhooks. Si difieren, detener publicación y volver
   a probar. Verificar los tres repositorios contra sus main actuales.
2. Obtener autorización CT637 y seguir el cierre/readiness/reapertura del
   [L3](CT637-L3-P-CANDIDATE.md#ejecución-l3-del-02122026). Usar el
   paquete consolidado, imagen por ID y `--no-build --pull never`.
   Confirmar migraciones ya instaladas y los settings QA. Probar Web
   Chromium autenticado, alta comercial y recibo/replay, denegación,
   Google/Microsoft sintéticos, Qualified/Won, CSV, cancelación,
   revocación, expiración y roles. Validar build de producción sin
   fixture ni captura. Si falla, cerrar ingreso y volver a imágenes
   verificadas con el contrato de reservas compatible.
3. Obtener autorización de merge y corte, validar la integración del consentimiento,
   publicación y R6 aplicables. Preparar artefactos productivos sin
   claves QA. CRM UI requiere el JWT anónimo autorizado del despliegue
   GoTrue productivo. Confirmar composición efectiva del release.
4. Cerrar ingreso productivo, drenar escritores y crear dump PostgreSQL
   `pg_dump -Fc` y copia protegida de runtime. Validar
   `pg_restore -l`, checksum y restauración aislada con ledger.
   Con el catálogo y los roles confirmados, ejecutar desde el canal DBA validado
   `psql -X -v ON_ERROR_STOP=1 -f <migración>` en secuencia, con
   `-v target_database=postgres -v crm_writer=<rol> -v crm_auth=<rol>`
   para 24. Detener y mantener cerrado ante cualquier delta de catálogo,
   privilegio o backup.
5. Arrancar CRM por imagen verificada con ambas opciones de export apagadas,
   trigger pausado y readiness DB. Usar el
   [flujo CRMAPI versionado](../../../services/infra-composable-crm/compose/crm-api/deploy-d051-release.py)
   solo tras cotejar su composición privada, y la composición de
   [CRM UI](../../../services/infra-composable-crm/compose/crm-ui/docker-compose.release.yml)
   con los artefactos autorizados. Desplegar Lambda con reconciliación
   V1 apagada y luego Web comercial. Verificar primero salud y rutas,
   luego lead controlado solo con permiso específico. Si falla un
   componente, cerrar ingreso, revertir su imagen/configuración y
   conservar SQL aditivo. Nunca reabrir con un binario que desconozca
   UUID reservados.
6. Activar atribución gradualmente solo tras aprobación y verificación
   de PR #7, revocación, TTL y compatibilidad. Ante un fallo,
   desactivar captura/transmisión y retirar la capacidad de nuevos
   claims. Mantener recepción compatible para reconciliar reservas.
7. Tras validar objetivos y permisos, autorizar productor y perfil de
   export, verificar un primer archivo y conservar auditoría. Cualquier
   importación real requiere aprobación separada. Si se retira permiso,
   impedir descargas y conciliar archivos que ya salieron.

No se ejecutó el corte ni se inició Fase 4b.


## Evidencia local

ESLint terminó con 0 errores y 12 avisos en CRM, y 0 errores y 8
avisos en Web. Pasaron TypeScript, los builds, Vitest CRM 1/1, Web 2/2,
Jest Lambda 2/2 y backend 47/47 sobre PostgreSQL 16 aislado.

Chromium verificó el banner real y el adaptador Web con todas las
solicitudes interceptadas. Cubrió rechazo, recarga, cierre, caducidad,
decisión inválida, envío comercial, señales Google y Microsoft, aislamiento
de la fixture QA y retirada con el recibo conocido. El backend verificó
procedencia del snapshot, retirada idempotente, rechazo de capability
incorrecta, borrado de identidad y conservación del recibo comercial.

La regresión sintética integrada con nginx, gateway, Lambda, CRM, Chromium
y PostgreSQL locales pasó E2E-09 A–H, E2E-24 y verificación de proxy. La
regresión 4a verificó descarga idéntica en CRM, concurrencia, exclusión y
bloqueo de descarga tras revocación. La prueba de retirada del perfil
productivo y la regresión de exportación se ejecutaron por separado.

El paquete inmutable para CT637 incluye el manifiesto SHA-256, imágenes
CRM API/UI, bundle Lambda, Web QA y las migraciones 21–23 como referencia
para arranque limpio. Conserva los grants 26 de QA. La migración 24 queda
reservada para el procedimiento productivo. El build Web comercial con
atribución apagada y los bundles Git Web y Lambda se distribuyen por
separado con su propio manifiesto. Pendiente la autorización L4-QA y la
regresión en CT637.

## Ejecución final · 02/12/2026

El Product Owner autorizó QA, publicación, merges, despliegue y cierre bajo
los controles de esta secuencia. Referencia de inicio de CRM
`816f992158a95a0682addffc3c200121e922d99b`. La revisión independiente
detectó que un marcador de recibo activo caducado bloqueaba otras
retiradas. Web se corrigió en `9f33415ee875adfd70f4e8ac18768060a984f214`
(árbol `3474bb7b95f32b1f62771d8e42c5c3062a31bfb8`). CRM ejecutable y
Lambda conservan las revisiones de la tabla.

Migración 27 validada en instalación limpia PostgreSQL 16 y aplicada
incrementalmente sobre 21–23 en CT637 el 02/12/2026. Preserva propietario,
permisos y barrera de seguridad de la vista. Backup QA protegido en CT637
`/var/backups/sistenovo-qa-l4.lg1kV9Nb`, con TOC y checksums verificados.
Se instaló el candidato exacto con [el instalador L4 versionado](../../../services/infra-sistenovo-qa/runtime/install-l4.sh).
Un 403 inicial de la preview se corrigió fijando el modo del directorio
Web a 0755, ahora incluido en el instalador.

El laboratorio aislado ejecutó Chromium, Lambda, CRM y PostgreSQL en
perfil de consentimiento productivo con transporte local. Verificó
Google y Microsoft, alta comercial sin consentimiento, retirada con el
recibo activo caducado, conservación de recibos y borrado de identidad.

La revisión detectó que el banner y el aviso vigentes describen analítica
y navegación, pero no la atribución publicitaria y el matching offline.
Mantener apagadas esas capacidades hasta aprobar y desplegar información
adecuada y recoger una decisión aplicable. La publicación Web y Lambda
requiere verificar AWS en la cuenta CDK `321875578069`, región esperada
`eu-west-1` y la app Amplify conectada. La sesión carece de perfil AWS
autenticado para verificar app, ramas, previews y disparadores efectivos.

### Resultado de QA y puertas de producción

La regresión CT637 por LAN pasó Basic Auth 401/401/200 con TLS, Web con
Google, Microsoft y consentimiento denegado, replay con recibo, y una
entrega de outbox confirmada por cada uno de los tres envíos sintéticos.
GoTrue real validó 401/403. En CRM se comprobaron Qualified sin importe,
Won exacto por 6000.00 y 500.25 EUR, CSV de ambos destinos y reproducción
idéntica, caducidad y recuperación, y revocación antes de claim y
descarga. Se conservaron los conteos e importes legacy. CT637 usa
supresión operativa QA; la retirada pública por recibo se probó en el
laboratorio aislado productivo.

- CRM API QA: `sha256:64c3da9019aac7c7d0cca5ce6c2de8e46b55eda1501fdc4cda5c229c7ce1c0fa`.
- CRM UI QA: `sha256:7c663121554e59389c7ec43de265a2e5e33edb8444179bf7ec69e425baf492b9`.
- Producción observada en lectura: CT618, PostgreSQL 16.11, base
  `postgres`, archivado WAL apagado. API, UI y PostgreSQL sanos.
  Las tablas de intentos y lotes offline todavía no estaban instaladas.
- La política pública y Contacto respondieron HTTP 200. La política
  pública cubre cookies técnicas y analítica. La finalidad publicitaria
  y el matching offline siguen pendientes de información aprobada.
- #159, #160 y #161 integrados con `crm-security` aprobado. La integración
  de fuente Git es independiente de la instalación en CT618.

### Integración y ensayo CT618

CRM #159, #160, #161 y #162 quedaron fusionados. Los cuatro PR obtuvieron
`crm-security` satisfactorio. El árbol de servicios de main
`e0aceb11db84be34a12c6ef6ef43d926d911c995` coincide con el verificado
en #162. Web #8 y Lambda #6 conservan las ramas remotas previas por los
disparadores de publicación pendientes.

Se creó en CT618 la copia protegida
`/var/backups/sistenovo-l4-rehearsal.waEcnuky`. Se verificaron TOC,
SHA-256, runtime e IDs de rollback. Se restauró el dump y los roles
sin contraseñas en PostgreSQL temporal sin red. En la copia pasaron
21 → 22 → 23 → 24 → 27 con los roles productivos, sin alterar los
conteos comerciales, importes históricos ni recibos. El productor
quedó pausado y el ledger y los lotes comenzaron vacíos. Este ensayo
usó una captura lógica en línea. El corte exige una copia final con
escritores drenados y restauración verificada.

CT618 conserva su runtime observado. La Web pública respondió HTTP 200
en Contacto y privacidad. Falta iniciar una sesión AWS autorizada y
verificar STS, lectura de Amplify (app, ramas, previews, webhooks y
jobs), Lambda y CloudFormation antes de publicar o cortar. La cuenta
esperada por CDK es `321875578069`, región `eu-west-1`; la app Amplify
aún requiere identificación autenticada. Permanecen pendientes el
smoke comercial del nuevo runtime, la verificación de TLS del relay
usado por Lambda R6 y los cuatro objetivos publicitarios.

### Corte productivo · 03/12/2026

AWS se verificó desde `aws-workshop` mediante SSH estricto, con la clave
pública del CT103 obtenida por el PVE ya verificado. STS confirmó la cuenta
`321875578069` en `eu-west-1`. Amplify `d1uix0v45g82sm` solo tiene
`main`, con builds automáticos, previews desactivadas y buildspec
efectivo de frontend. No hubo cambios en el backend de Amplify.

CT618 pasó la verificación de la copia final con escritores drenados,
en `/var/backups/sistenovo-l4-cutover.k6FCg0oC/backup`. Restauración
aislada sin red y checksums aprobados. Se aplicaron 21, 22, 23, 24 y 27
atómicamente a `postgres` 16.11. El productor quedó pausado. El escritor
carece de lectura del email cifrado, GoTrue carece de lectura del
historial y el rol dedicado conserva los grants. Los intentos V1 y
lotes siguen vacíos. WAL permanece apagado.

| Componente | Referencia operativa |
|---|---|
| CRM Git | `e0aceb11db84be34a12c6ef6ef43d926d911c995` |
| CRM API | `sha256:0ca15aa0bdaecb0f9baf3b4b6d1e7862d5be1d1d430f4e3253cd2df19e417326` |
| CRM UI | `sha256:db0bf8a630f7b70a3536d4509aaa619eb650205b7228c063475b2db4387c74c2` |
| Lambda Git | `59dd028a54b18f72f3c801d1b8b077b8e1ee1881` |
| Lambda revisión | `5832298f-db40-4176-a53e-9960c2b230e8` |
| Lambda CodeSha256 | `U1/7tyA/EyZLuozzZRxDhQ42j7WlboO7XKoylZJI9Ag=` |
| Web Git | `acfa699f70e6ebf3c7a87d63a6f46c53f6c9ff55` |
| Amplify | App `d1uix0v45g82sm`, `main`, job `87` |

Los change sets CDK/CloudFormation marcaron reemplazos condicionales
en Gateway y quedaron sin ejecutar. Se usó el ZIP exacto producido por
CDK para actualizar solo el código de la Lambda existente, con revisión
fijada y dry-run aprobado. El stack conserva su referencia anterior de
código y no se debe reaplicar sin revisar ese cambio. El ZIP de rollback
queda protegido en `aws-workshop` bajo
`/root/sistenovo-l4-lambda.OV5qZrbr/leads-backend-Form/`.
Gateway conserva el despliegue `12njau`, con OPTIONS 204 e idempotencia.
Lambda rechazó JSON inválido con HTTP 400. El relay configurado pasó
STARTTLS y verificación de certificado. GoTrue, el worker de avisos y
las variables efectivas de Lambda se conservaron. R6 continúa en #113.

Para rollback de CRM conservar el SQL aditivo y usar las imágenes y
configuraciones verificadas de la copia final. El rollback API está en
`/opt/healthcheck-d051/crm-api/compose.before-20261202T230136Z.json`.
Para Lambda verificar la revisión vigente y la huella del ZIP anterior.
El rollback Web corresponde a la publicación #86 de Amplify.

Atribución V1 queda apagada hasta cubrir atribución y matching offline
en la información de privacidad y obtener una decisión aplicable.
Las rutas nuevas de Gateway necesitarían aprobación específica de
infraestructura. CSV manual productivo y productor quedan apagados
hasta verificar también los cuatro objetivos. Fase 4b sigue en #163.

Amplify #87 terminó `SUCCEED` para el commit Web de la tabla. Chromium
verificó HTTPS, banner con decisión inicial y rechazo, formulario
comercial y confirmación de pantalla. Se interceptó el POST del
navegador y se bloquearon terceros. El preflight 204 y el rechazo 400
se probaron contra Gateway real. La consulta agregada desde el corte
todavía no mostró recibos naturales en ese intervalo. La persistencia
de formularios válidos conserva la evidencia CT637 y de laboratorio.
