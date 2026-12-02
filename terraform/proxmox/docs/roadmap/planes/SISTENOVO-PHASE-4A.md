# Sistenovo · Fase 4a y CSV manual

02/12/2026, Europe/Madrid. [Issue #155](https://github.com/eduardo152030/mailerblend-platform-infra/issues/155) de la épica #153. [Draft #161](https://github.com/eduardo152030/mailerblend-platform-infra/pull/161).
Rama `feature/sistenovo-offline-conversions-phase4a`, worktree
`/tmp/sistenovo-offline-4a`, base CRM #159
`640c43c449fd7bdf01c4267c1f865126ca087121`. [Arquitectura aprobada](SISTENOVO-ATTRIBUTION-PLAN.md).
La validación se realiza en PostgreSQL aislado. CT637 completó la validación QA tras revisión independiente y autorización de instalación.

## Eventos y valor

La [migración 23](../../../services/infra-composable-crm/database-schemas/23_offline_conversions_phase4a.sql)
reusa `conversiones_offline`. El productor SQL vive en la transacción de la
oportunidad, incluido el alta desde intake. Conserva una identidad por
proyecto, oportunidad y acción, y el formulario original. El tenant
Sistenovo se identifica por el proyecto fijo en su base dedicada.
`Perdido` invalida la exportación mientras dure. La reapertura no duplica
eventos, y Won requiere `Ganado`. Qualified registra NULL.

El campo de presupuesto existente `quote_value` no acredita por sí solo
el neto contractual. Mientras falte evidencia, Won queda excluido con
`MISSING_COMMITTED_NET_VALUE`. La resolución autenticada vincula un
presupuesto aceptado de la oportunidad y exige confirmar expresamente que
su total representa el neto sin IVA y exclusivamente comprometido. El
registro fija el presupuesto, actor, fecha, `NUMERIC` y moneda. Para un
recurrente de 500 EUR durante 12 meses garantizados, el presupuesto
aceptado debe documentar 6000 EUR netos tras aplicar los ajustes
acordados. Cualquier modificación posterior del presupuesto que invalide
la confirmación bloquea la exportación. Los históricos quedan como
`LEGACY` y conservan sus importes.

La vista `offline_conversion_eligibility` proyecta estado y primer motivo
del plan sin datos de matching. Una conversión exportada conserva ese
estado aun si aparece un motivo posterior que impide descargar. El lote
cifrado caduca en 15 minutos. La descarga revalida el lote y su checksum
bajo los mismos bloqueos que el claim. Si se bloquea después de entregar,
`delivered_at` y `blocked_at` permiten conciliar la copia ya emitida. El mantenimiento periódico de CRM API retira ciphertext vencido. El estado
`exported` acredita emisión del archivo y no es una respuesta de Ads.
Los importes en la API de preview se serializan como cadenas decimales.

## Formatos manuales verificados el 02/12/2026

- Google Ads Data Manager permite mapear columnas de origen. Se exportan
  acción, timestamp UTC con offset, valor y moneda opcionales, Order ID,
  GCLID opcional y Email normalizado en CRM y SHA-256 hexadecimal. Se
  eliminan puntos solo en la parte local de Gmail y Googlemail. El
  resolver privado requiere el email original y revalida la evidencia.
  La vista exige explícitamente `ad_user_data=granted`. GBRAID y WBRAID
  siguen en V1 y no se asignan a columnas de este CSV. Se usa el esquema
  de fuente de Data Manager. [Preparar datos](https://support.google.com/google-ads-data-manager/answer/14184381)
  · [Transformaciones y hash](https://support.google.com/google-ads-data-manager/answer/13762359).
- Microsoft Offline Conversions usa Microsoft Click ID, Conversion Name,
  Conversion Time, Conversion Value y Conversion Currency. El offset por
  fila es `+0000`. MSCLKID consta de 32 caracteres hexadecimales. El valor
  y la moneda quedan vacíos para Qualified cuando el objetivo se ha
  validado para ese mapeo. Microsoft aplica el límite de 90 días desde
  el clic. El candidato limita además las ventanas configuradas por
  acción. `captured_at` representa la llegada observada.
  [Documentación oficial de importación manual](https://github.com/MicrosoftDocs/Advertising/blob/main/advertising/msa-help/hlp_BA_CONC_UETv2OfflineConversion.md).

`offline_manual_actions` empieza vacío. En QA se cargan exclusivamente
acciones sintéticas aprobadas con sus ventanas. Solo un objetivo cuyo
mapeo permita omitir valor puede habilitar `accepts_empty_value`.
Validar esos ajustes y los nombres en una eventual revisión de release.
El CSV protege contra fórmulas mediante campos tipados y una lista de
caracteres permitidos, además del escapado CSV estándar.

## Instalación futura y rollback

Con autorización CT637 y backup verificado, aplicar 23 con
`ON_ERROR_STOP=1` después de 21/22 y grants 26. Mantener el perfil
sintético y comprobar permisos, productor, preview, export y redacción
antes de habilitar a operadores. Provisionar un login dedicado sin
superusuario y concederle `crm_offline_export`, separado del login
ordinario. Configurar `CRM_OFFLINE_MANUAL_DSN`,
`CRM_OFFLINE_MANUAL_SYNTHETIC=1`, la clave de identidad del resolver y
una clave Fernet separada `CRM_OFFLINE_ARTIFACT_KEY`. Custodiar valores
fuera de Git. La API exige un JWT de editor o administrador y una base
QA, evidencia sintética y matching sintético. Mantener los CSV fuera
de Git. Agotar o retirar ciphertext caducado al cerrar la prueba.

Para revertir, apagar primero la opción de exportación, conciliar los
archivos emitidos y [desactivar el trigger](../../../services/infra-composable-crm/database-schemas/rollback/23_offline_conversions_phase4a.sql).
El rollback conserva los eventos, lotes y tablas aditivas. La revisión de release debe aprobar la custodia, la retención operativa y el mapeo de cada objetivo real.

4b podrá reutilizar la identidad comercial y el registro de lotes para
resultados de proveedores, reconciliación, reintentos y ajustes.
Los adaptadores futuros se conectarán a Data Manager API y Microsoft
Advertising API bajo su propia fase.

## Resultado local

PostgreSQL 16 nuevo, gateway y API reales en loopback. Alta Qualified en
intake, transición Qualified concurrente, Ganado, cancelación y reapertura,
confirmación exacta de 6000.00 EUR, dos formularios de un contacto, motivos
de ambigüedad y consentimiento, histórico y rollback verificados. Dos
claims concurrentes produjeron un ganador. El ensayo guardó dos lotes
cifrados y tres filas, con recuperación de los mismos bytes y bloqueo
por revocación y caducidad. La retirada entre preview y claim también
bloqueó la generación. Los dos CSV sintéticos pasaron SHA-256.

TypeScript, ESLint focalizado, build y Vitest pasaron. Suite backend
general 27 PASS y 14 omitidas por dependencias de laboratorio. El ensayo
PostgreSQL anterior es el específico de la fase. Chromium verificó el
filtro y descargó el mismo CSV del historial contra la API y PostgreSQL
reales en loopback, autenticando con un JWT de fixture. Una prueba UI
con respuestas simuladas cubrió selección, claim y recuperación en la
interfaz. El login GoTrue y la validación en CT637 quedan para la
instalación independiente autorizada.

## Cierre R01–R04

Ronda desde `6f38bdef07b0dfd578b468223a6e492aed436a4c`.
El propietario aprobó 4A-FIX y 4A-QA condicionada a pruebas y revisión.

- R01. El historial conserva la lista original de conversiones incluso
  después de liberar un lote. Una acción explícita del operador libera
  un lote caducado aún elegible cuando nunca se autorizó su entrega.
  La nueva emisión requiere otro claim sobre las mismas conversiones.
  Una entrega posible queda registrada antes de devolver bytes y exige
  conciliación si caduca o se retira el permiso.
- R02. Verificado el 02/12/2026. Para CSV manual se conservan los alias
  `+`, se recorta espacio exterior, se pasa a minúsculas, se rechaza
  espacio interior y se eliminan puntos solo en Gmail/Googlemail.
  El [CSV de Data Manager](https://support.google.com/google-ads-data-manager/answer/14184381)
  documenta puntos y espacios. La [regla de Data Manager API](https://developers.google.com/data-manager/api/devguides/concepts/formatting)
  elimina además el alias Gmail/Googlemail. El serializador manual
  conserva su contrato y se cubren vectores de ambos dominios y otros.
- R03. Confirmación, claim, recuperación y descarga bloquean evidencia,
  oportunidad y conversión en orden. Descarga y recuperación bloquean
  primero el lote. La escritura comercial de oportunidad y presupuesto
  usa el mismo advisory lock por oportunidad. Una revisión de valor
  vincula la confirmación a la versión vigente del presupuesto.
- R04. El ciclo de vida de CRM API ejecuta un pase cada 30 segundos
  exclusivamente en QA habilitado. Borra ciphertext caducado con
  `FOR UPDATE SKIP LOCKED`, conserva auditoría y evita esperar por una
  descarga activa. No depende del historial ni requiere un servicio.

La instalación acotada usa `compose.offline-phase4a.yml` sobre el
candidato vigente y `provision-offline-qa.py` para custodiar el login
dedicado, la clave de artefactos y los cuatro objetivos sintéticos. Se
reutilizan cierre y reapertura de ingreso de L3. Web y Lambda conservan
los artefactos existentes.


## Aceptación QA CT637 · 02/12/2026

**Fase 4a DONE en QA.** La revisión independiente fue favorable para
`07e380c0ad2b2c81c81b5beb568217fe43b9b5ac`. Verificó la guarda
`TEST_` de GCLID sintético y la revisión de presupuesto tras cambios
comerciales, incluidas partidas con el mismo importe. El backend completo
pasó 41/41, incluidas las 14 pruebas previamente omitidas. También
pasaron TypeScript, lint focalizado, build, Vitest y el ensayo de Chromium
con API y PostgreSQL locales.

Se cerró el ingreso antes del backup y se verificaron el dump de
416.277 bytes con `pg_restore -l`, el runtime anterior y los IDs de
rollback. La migración 23 se aplicó exclusivamente en `sistenovo_qa`.
Se verificaron los grants efectivos del login dedicado, la separación de
credenciales y la conservación de Web y Lambda. Transferencia exacta
SHA-256 `643d4aa26e58da63f2a88de9f5db3d71d6f066fd92d2b30c6599a592114a7706`.
IDs de manifiesto cargados:

| Componente | ID efectivo |
|---|---|
| CRM API | `sha256:ade6e616fe9c001faceafe342ab745a7d04579dceceaacb21efde40bb247a2dc` |
| CRM UI | `sha256:e2933aa99d836d33a352704c8013083cfc1897f3c66deec8840c27b38317e0e5` |

Chromium por LAN autenticó la Web mediante Basic Auth y el CRM mediante
GoTrue real. Google, Microsoft y el caso denegado produjeron un recibo,
formulario y oportunidad cada uno. El replay Google recuperó el recibo
sin duplicarlo. El caso denegado, cualificado posteriormente en CRM, se
excluyó por ausencia de toque pagado. Google y Microsoft emitieron dos
filas cada uno, Qualified NULL y Won confirmado por 6000.00 EUR y
500.25 EUR respectivamente. Cada descarga desde el historial reprodujo
los mismos bytes. Los controles 401/403 se verificaron con ausencia de
sesión y con el operador viewer.

El lote caducado nunca entregado perdió ciphertext por mantenimiento
sin acceso al historial. Se liberó explícitamente y se reemitió con
la misma conversión y checksum. La supresión posterior bloqueó un
claim y la descarga de ese lote, y marcó el Google ya entregado para
conciliación. Resultado PostgreSQL al cierre: siete conversiones V1,
cuatro lotes, dos registros de entrega posible, una liberación y dos
purgas. Los conteos e importes legacy permanecieron iguales. CT637 quedó
sano, con ingreso privado y el bind directo bloqueado.

La aceptación anterior cubre únicamente QA sintética. Quedan la
revisión de integración, autorización de release productivo, custodia
y mapeos de objetivos reales y R6 #113. No hubo cargas a Ads ni se
inició Fase 4b.
