# Sistenovo · Fase 3 CRM

02/12/2026, Europe/Madrid. [Issue #157](https://github.com/eduardo152030/mailerblend-platform-infra/issues/157).
Rama `feature/sistenovo-crm-attribution-v1`, worktree `/tmp/sistenovo-crm-phase3`,
ronda implementation, base `6e2a57d650937cba9919144bb0f86fbb27de53be`.
[PR borrador #159](https://github.com/eduardo152030/mailerblend-platform-infra/pull/159).
Alcance autorizado: CRM, migraciones versionadas, L1/L2 aislado y Draft PR.
Sin merge, despliegue, Fase 4 ni cambios Web/Lambda.
[Plan canónico de Fase 0](SISTENOVO-ATTRIBUTION-PLAN.md).

## Auditoría y alcance

- Main verificado en la base indicada. Web #8 `6fb3355629382bba8eeb6f9c09a2f374a225137d`
  y Lambda #6 `88b5faae0759df677cb3e0a43a0058c2d8bfe913` son checkpoints de integración,
  ambos en borrador. El contrato Draft 7 se copia byte a byte a la imagen CRM desde
  Fase 0. Esquema `6c5223f23e8739177ba5701df9d849370cf5e5deadb7a324d0f483d2dfe0a714`,
  fixtures `64c453e133a47d6ef9c5f49c98fc4c4365b796569503627add5ccb7321b93c75`.
- El catálogo versionado usa UUID para contacto/formulario/oportunidad,
  enlace existente `oportunidades.formulario_id`, UTMs legacy relacionadas
  por contacto, recibo con PK `submission_id`, fingerprint SHA-256 y JSONB,
  historial y cualificación por formulario. R6 dispone de outbox
  `crm_notifications.form_delivery` con dedupe por formulario, evento y
  destinatario. El consumidor de conversiones conserva campos legacy de
  hasta 255 caracteres y valores históricos 300/900.
- La política de autorización CRM existente es por proyecto `form_entries`.
  La nueva autoridad de ingesta usa el scope fijo del despliegue. No hay
  evidencia aquí de aislamiento multitenant por fila en todas las tablas
  comerciales. No debe inferirse esa propiedad de la separación por scope
  en las reservas. La inspección del catálogo se hizo en PostgreSQL
  desechable. Catálogo, roles efectivos, restricciones, backups y revisión
  efectiva de CT618 son gates de release.
- Los triggers inspeccionados son CI de seguridad CRM en PR/push a main y
  CI de correo por paths. No hay workflow de despliegue activado por
  este cambio ni webhook de repositorio visible. El rollout requiere
  operación independiente. No se conectó a CRM productivo ni Ads.

## Implementación y migración 21

1. `validation.py` separa Draft 7 de semántica y proyecta claves por
   allowlist. Conserva los siete IDs y seis UTMs autorizados. Valida
   Unicode, bytes UTF-8 compactos, fechas con zona y calendario real,
   cronología, cero tolerancia futura, origen/ruta, C0/DEL/surrogates,
   ambigüedad y TTL. Trunca precisión temporal a ms al comparar, igual
   que Date.parse; conserva los timestamps de captura. Omite V1 inválido
   y nunca restablece Ads legacy de ese envío.
2. `authority.py` y `21_webform_attribution_v1.sql` crean tablas aditivas en
   PostgreSQL existente. La PK del snapshot es el FK al formulario;
   el vínculo de oportunidad se deriva del formulario originador, sin
   duplicar el snapshot en contactos u oportunidades. Únicamente intake
   inserta y purga/supresión modifican V1. Los recibos existentes y su
   autoridad final permanecen. La nueva reserva no es otro recibo.
3. `intake.py` usa el mismo advisory lock y la transacción existente para
   verificar claim, upsert de contacto, formulario, oportunidad, historial,
   cualificación, snapshot, outbox y recibo. Un fallo revierte todos.
   Scoring usa la misma suma cuando hay evidencia autorizada de click
   Google/Microsoft en el último pago elegible; sin duplicar puntos.
4. `presentation.py`, snapshots existentes de contactos y oportunidades, y
   `SubmissionAttribution.tsx` proyectan estado y cada toque por formulario.
   Consentimiento, ambigüedad, redacción, no verificable y ausencia V1 están
   diferenciados. La UTM legacy sigue en su sección. No se seleccionan IDs
   opacos, identidad original ni capacidades. La proyección requiere
   autenticación CRM habilitada y acceso al proyecto existente.
5. `webform_original_identity` conserva solo email original normalizado
   cifrado con Fernet, por FK a formulario, si hay Google y verificación
   separada de `ads_user_data`, declaración y una clave privada explícita.
   No hay clave por defecto, API de lectura ni hashes Ads. El resolver
   interno revalida propósito y vence como máximo con la evidencia/retención.
   Cifrado, rotación y autorización de retención real requieren aprobación.

### Claims, recibo y evidencia

Las rutas internas `POST /v1/intake/internal/attribution/claim` y
`POST /v1/intake/internal/attribution/receipt` devuelven 404 sin flag,
scope y secreto de autoridad verificado. Mantenerlas privadas y fuera del
proxy público. No se expuso bootstrap público. El secreto de autoridad
es separado del secreto de ingesta. Los validadores de error no devuelven
payloads ni capacidad. El estado de Ads se decide por evidencia bajo el
mismo lock. Un grant del navegador, GDPR comercial, email o ID no concede
autorización. Caducidad se deriva del tiempo. REVOKED/SUPPRESSED se
proyectan como tombstone monotónico y borrado de la evidencia sensible.
No puede detectarse una retirada nunca comunicada.

Propuesta: servicio aprobado emite capacidad aleatoria de 256 bits antes
del primer POST con límites por sesión, scope y propósito. Mantener solo
digest en CRM. El cliente conserva capacidad y vencimiento mínimos sin PII,
sujeto a aprobación de persistencia anónima. Enviar por HTTPS y cabeceras/
cuerpo privado, sin URL ni logs. La capacidad se liga a una clave y un
scope del servidor, independientemente de Ads. El recibo devuelve solo
CONFIRMED, DEFINITIVELY_REJECTED o NOT_CONCLUSIVE. Ausencia, caducidad,
error y scope incorrecto no prueban rechazo. La marca terminal
`rejected_at` queda reservada al futuro flujo de cierre transaccional
autorizado. No se otorga acceso a contacto, PII ni snapshot.

Interfaz Lambda: enviar `submission_id`, `capability`, `input_digest`,
`commercial_digest`, `commercial_payload_digest`,
`attributed_payload_digest` opcional y candidatos `commercial` y
`attributed` normalizables por CRM con los mismos datos comerciales.
Los digests Lambda son opacos. CRM calcula su propio fingerprint con
`json.dumps(..., sort_keys=True)` y exclusión IP/UA, sin comparación con
JSON.stringify. Respuesta autorizada NEW/REPLAY devuelve `selection`,
`payloadDigest` y `claim`. En el POST existente conservar Idempotency-Key
y enviar `X-Attribution-Claim`. No confiar en campos de scope enviados
por cliente. CONFIRMED resuelve estado sin otro POST ni respuesta de PII.
Lambda debe adaptar esta interfaz; su candidato anterior no la conecta.
Una dependencia caída se trata como UNAVAILABLE en Lambda, nunca NEW.

Antes de reserva, ausencia de fila es NOT_CONCLUSIVE. El bootstrap privado
emite una reserva explícita bajo el lock y exige ausencia de recibo.
El claim dura hasta 30 s y la capacidad hasta 1 h en QA local. Reemitir
solo con digests y fingerprint equivalentes invalida el claim anterior.
Antes de commit se revalida expiry, scope, claim, fingerprint y evidencia
bajo el mismo lock. Caída antes de commit revierte, no deja formulario ni
recibo parcial. Caída tras commit se resuelve con el recibo existente.
No se mantiene transacción entre solicitudes Lambda.

## Retención, restore y L3

Captura de cada toque + menor plazo aprobado, máximo 90 días. Guardar
límites reducidos en el snapshot junto a la próxima purga. La edición,
ingesta y reintento no reinician el reloj. Purga y tombstone no eliminan
ventas ni recibos. Los nuevos IDs no se proyectan a legacy, conversiones,
historial, logs, caché ni export. Las copias históricas legacy quedan
pendientes de inventario y política autorizada. Sin scheduler activo.
Exportar tombstones (UUID de intento y fecha, sin IDs Ads ni PII) por
canal protegido e independiente del backup, conservarlos según política
privada y reaplicarlos junto con purga antes de habilitar tráfico tras
restore. La vida de copias históricas depende de la política de backup y
su ciclo seguro de eliminación.

En PostgreSQL 16 aislado se aplicó esquema base con 01, 05 urgencia,
14–19 aplicables y 25 QA cloud label. Backup previo, restore separado,
up/reaplicación y down se comprobaron en bases desechables. Se reejecutó
purga y ledger posterior al backup sobre otro restore, conservando
formularios y recibos, con IDs e identidad cifrada retirados. Rollback
habitual revierte binarios y flags; conserva tablas, reservas y ledger.
Antes de revertir, detener escritores V1 y reconciliar claims activos.
Down es destructivo y se reserva al ensayo o recuperación autorizada.
[Procedimiento de recuperación](../../../services/infra-composable-crm/recovery/RECOVERY.md).

En CT637 usar la receta [runtime QA](../../../services/infra-sistenovo-qa/runtime/README.md)
y generar artefactos fijados por SHA/digest de runtime, CRMAPI, CRM UI,
Web y Lambda.
Incluir 21 y grants mínimos para el rol CRM en un ensayo autorizado;
verificar DNS/TLS, egress, Mailpit y autoridad QA real. El packaging
actual debe incluir 21 en la coordinación autorizada. Mantener CT618,
CT9618 y CT103 intactos. L3 requiere el adaptador Lambda coordinado,
Web alcance aprobado, CRM con origin/scope y roles efectivos, y prueba
Chromium → Web → Lambda Node → CRM → PG/UI. Productor y CSV son Fase 4.

Fase 3 es neutral al proveedor. Conserva GCLID/GBRAID/WBRAID, hora,
enlace de oportunidad, evidencia y opción de identidad original
autorizada para Google Data Manager. Formatos CSV/API y Enhanced
Conversions, una plataforma, neto incluso recurrente y Qualified NULL
quedan en Fase 4. No se generó ningún CSV ni hash de matching.

## Matriz y ejecución

A–H: 35 fixtures, siete IDs, seis UTMs, tres toques, ambigüedad sin paid
anterior, permiso y bordes por caracteres/bytes/tiempo. I, V–X: sin
fallback, comercial sin Ads, ausencia de verificación y reserva inválida.
J–M y R–U: identidad original tras edición, dos formularios de un
contacto, recibo, cambio de fingerprint, pérdida, retirada, expiración
y V1 omitido. N–Q: dos conexiones compiten por reserva y POST, nueva
reserva invalida claim anterior y expiry impide escritura. Y–AC:
scope, no concluyente y fallos inducidos en snapshot/recibo con rollback.
AD–AJ: scoring, JWT de proyecto, supresión, purga, restore, down y outbox.
No se ejecutó el flujo de capability anónima ni L3/L4.

Fixture scoring: gdpr 5, servicio 20, detalle 20, urgencia 15.
Click autorizado Google/Microsoft: **70 Qualified**, más
`click_id_present=10`. Ausente, denegado, vencido, ambiguo, orgánico,
Meta observado y campaña sin click: **60 Hot**, breakdown base.
Dos envíos de un contacto con clicks autorizados distintos: **70 Qualified**
por envío y cada uno conserva su propio snapshot.

Reproducción desde `services/infra-composable-crm/api` para DB
`phase3` en socket temporal privado, con 21 aplicada:
`PYTHONPATH=. PHASE3_PG_SOCKET=/tmp/socket PHASE3_PG_PORT=54816 PHASE3_PG_BIN=/ruta/pg16 python -m pytest -q -o asyncio_default_fixture_loop_scope=function tests/test_attribution_v1.py`.
Instalar requirements, pytest, pytest-asyncio y httpx en venv descartable.
CRM UI: `npm run build`, `npm test`, `tsc --noEmit -p tsconfig.app.json` y lint.
Lint global **FAIL** heredado: 80 errores y 12 avisos en base y candidato.
Componente modificado pasa lint; capturas Chromium del componente real
con fixtures sintéticos y red bloqueada, no constituyen L3.

Evidencia de build UI local: JS
`a73ab087993e3199e89b8ef727fadb91cb35cf687eb1045962784d211be6eca7`.
El artefacto CRMAPI para CT637 se identificará por el HEAD del candidato
y un digest de imagen construido en la ronda autorizada. En un restore
separado con 21 eliminada, el código **base** conservó recibos anteriores
y completó un nuevo intake legacy y su replay.

Referencias de implantación: Web [#154](https://github.com/eduardo152030/mailerblend-platform-infra/issues/154),
Lambda [#156](https://github.com/eduardo152030/mailerblend-platform-infra/issues/156),
Offline [#155](https://github.com/eduardo152030/mailerblend-platform-infra/issues/155) y
avisos [R6 #113](https://github.com/eduardo152030/mailerblend-platform-infra/issues/113).

## Revisión independiente 01

Ver [contrato, propuestas y resultados de revisión](SISTENOVO-CRM-INTEGRATION-V1.md).

## Integración local coordinada

La [Fase 3I](SISTENOVO-PHASE-3I.md) registra el cierre de R09–R11 y los
ensayos L1/L2 coordinados. El [registro](../DECISIONS.md) contiene las
decisiones aprobadas para esta ronda.
