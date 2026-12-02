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
| CRM API/UI | `64bd346959600417226b97d985241f43e67688ad` | `a5ff9100b8dc3802f3dd6fae278606395446ce58` |
| Web | `c570df4e76a77bef371ac03e7b3bf84784f78649` | `2cf8b53d3af4363aa49cc2b2ed7fa93807b100e9` |
| Lambda | `b36414c1a8456f8a5ee2ec808760e873079e8bef` | `7120293efb89776db5e265e51f919a32175c9573` |

Web conserva el candidato local `bb701492` y la corrección independiente
`c7cf27cc`; la integración local aplica esa corrección una vez. Lambda
parte de `f17705a6` y añade TLS verificado. Se verificaron los main remotos Web `c9cfca02f366025b3c509e2965e59165cff14f7b` y Lambda `f42c1a999cc3d1e31ef701b6791d296931563a49`. Se mantienen los cinco Drafts
originales. Para el merge eventual, el propietario integra primero #159,
reorienta #161 a main y verifica que el diff conserva solo 4a. Integra
#160 y #161 en el orden reconciliado y finalmente los cambios exclusivos
L4, comparando el árbol con el candidato ensayado. Si el historial cambia,
verificar nuevamente el árbol y main. Coordinar Lambda y Web por separado
porque sus publicaciones tienen disparadores externos.

## Captación y autoridad

El modo Web `attribution-production` mantiene el endpoint comercial
actual y desactiva captura, transmisión y reconciliación V1 aunque se
inyecten variables QA. Lambda conserva su perfil `API_ENV=prod` y el
flujo comercial idempotente. El perfil QA exige sus guardas exactas.
En CRM, `CRM_ATTRIBUTION_PROFILE=production` no habilita claims de Ads.
Los UUID reservados siguen protegidos del camino comercial incompatible.

La inspección del banner confirma que `sistenovo_consent` y
`consent_update` representan decisiones de navegador. GTM/Consent Mode
y UET sirven para señalización. sGTM transporta eventos. Ninguno acredita
por sí mismo la concesión y retirada verificable por envío y finalidad
para el CRM. GDPR comercial sigue exclusivamente comercial.

**Bloqueo de activación.** El propietario y privacidad deben elegir el
emisor de consentimiento independiente, aprobar finalidades, política,
prueba y retención, y autorizar la integración. El emisor ha de originar
una decisión verificable fuera del payload comercial, vincularla a la
capability del recibo y a proveedor/finalidad, autenticar al firmante,
impedir replay y registrar revocaciones idempotentes bajo el bloqueo
del envío. Debe existir evidencia verificable para ad_storage,
ads_attribution y ads_user_data donde corresponda. Hay que validar
autoridad, revocación y restauración en CT637 antes de habilitar tráfico.
Mientras quede pendiente, la ruta comercial permanece disponible.

El export `CRM_OFFLINE_MANUAL_PRODUCTION=1` requiere base esperada
explícita, login miembro de `crm_offline_export_production`, JWT de
operador y emisor aprobado `verified:<id>`. Requiere scope
`sistenovo-production` y que coincida el emisor tanto en atribución como
en ads_user_data Google. No admite bases QA, evidence synthetic,
dominios reservados ni identificadores de prueba. Ambas opciones QA y
producción juntas cierran el export. Mantener ambas apagadas en release
hasta validación y autorización. Se conserva Qualified NULL, vínculo
por formulario, Won Decimal, exclusión legacy, revocación, expiración,
purga, liberación explícita y conciliación de entrega incierta.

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
El backup de producción y las claves de release quedan por autorizar.
WAL permanece en su configuración vigente.

GitHub muestra un webhook Amplify activo con evento push. El buildspec
versionado ejecuta build frontend y contempla publicación backend por
rutas. Falta acceso AWS autenticado para verificar app, región, auto-build,
previews y webhooks en Amplify. No publicar la rama Web ni Lambda hasta
demostrar seguridad y recibir autorización expresa. Los bundles locales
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
3. Obtener autorización de merge y corte, cerrar hallazgos de autoridad,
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
   del emisor real, revocación, TTL y compatibilidad. Ante un fallo,
   desactivar captura/transmisión y retirar la capacidad de nuevos
   claims. Mantener recepción compatible para reconciliar reservas.
7. Tras validar objetivos y permisos, autorizar productor y perfil de
   export, verificar un primer archivo y conservar auditoría. Cualquier
   importación real requiere aprobación separada. Si se retira permiso,
   impedir descargas y conciliar archivos que ya salieron.

No se ejecutó el corte ni se inició Fase 4b.


## Evidencia local

Los árboles combinados obtuvieron ESLint CRM 0/12 y Web 0/8, TypeScript y
build. Vitest CRM 1/1, Web 9/9, Lambda Jest 2/2. PostgreSQL 16 aislado
validó grants de release y trigger apagado. Backend 43/43 incluye dos
negativas de perfiles. Chromium con nginx, gateway, Lambda, CRM y
PostgreSQL locales pasó E2E-09 A–H, E2E-24 y verificación de proxy. Un
ensayo de perfil Web confirmó que flags QA inyectados no modifican el
endpoint comercial ni habilitan captura en el build de producción.
El paquete disponible para regresión es QA y se verifica por checksum.
