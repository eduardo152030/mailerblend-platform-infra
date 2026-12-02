# Sistenovo · Contrato de integración V1 · Revisión 01

02/12/2026, Europe/Madrid. Alcance CRM, [PR #159](https://github.com/eduardo152030/mailerblend-platform-infra/pull/159), revisión de `ba03b4302e48604a6440b64cc9d1a953b739befd`. Web #8 `6fb3355629382bba8eeb6f9c09a2f374a225137d` y Lambda #6 `88b5faae0759df677cb3e0a43a0058c2d8bfe913` son referencias fijas. El esquema y fixtures canónicos de Fase 0 siguen vigentes. El Product Owner aceptó ADR-16 a ADR-22 el 02/12/2026. Los valores QA y las decisiones de publicación y producción tienen alcances separados.

## Contrato de transporte

Las dos operaciones CRM usan POST JSON en red privada, `X-Attribution-Authority-Secret` y scope configurado por el servidor. Un adaptador público de recibo futuro validará el origen, limitará tasa, ocultará secretos y remitirá exclusivamente el estado. El adaptador se ejercitó localmente mediante el gateway QA. Su exposición en producción sigue pendiente. No transportar capabilities por query string, URL, logs o analítica.

| Operación V1 | Cuerpo | Respuesta |
|---|---|---|
| `/v1/intake/internal/attribution/bootstrap` | `{}` | `submission_id`, capability y `expires_at`. UUID y scope se asignan en CRM. |
| `/v1/intake/internal/attribution/receipt` | `submission_id` UUID y `capability` base64url de 43 caracteres | `{"kind":"CONFIRMED"}`, `DEFINITIVELY_REJECTED` o `NOT_CONCLUSIVE`. Igual forma con capability inexistente, caducada o fuera de scope. |
| `/v1/intake/internal/attribution/claim` | Campos de recibo, `input_digest`, `commercial_digest`, `commercial_payload_digest`, `attributed_payload_digest` opcional (64 hex minúsculas), `commercial` y `attributed` opcional como LeadIntakeRequest | `NEW` o `REPLAY` con `ads`, `claim`, `payloadDigest`, `selection`; `CONFIRMED` con `response.contact_id`, `response.triage`, `response.replayed`; `CONFLICT`, `NOT_CONCLUSIVE` o `DEFINITIVELY_REJECTED` sin cuerpo comercial. |
| `/v1/intake/webform` | Cuerpo exacto seleccionado, `X-Ingest-Secret`, mismo `Idempotency-Key`, y `X-Attribution-Claim` | Recibo transaccional habitual. HTTP 409 si la reclamación está caducada, reemplazada, alterada o se ha retirado evidencia. |

En QA integrado el navegador usa POST del mismo origen
`/api/leads/reconciliation/bootstrap` y `/api/leads/reconciliation/receipt`.
El gateway valida origen y aplica un límite compartido de ráfaga 10 y
recarga de 5 peticiones/s. El navegador adjunta `X-Attribution-Capability`
y `Idempotency-Key` al POST `/api/leads/submit`. Lambda conserva la clave y
envía a CRM el claim de la selección validada. Bootstrap perdido deja una
reserva huérfana sin formulario, compactable por lotes tras la hora QA.
La cuota y controles de abuso de producción dependen del preflight.

Ejemplo de referencia sintética de recibo.

```json
{"submission_id":"b517580e-d115-4dca-b5f1-d4c82411fb80","capability":"AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"}
```

Ejemplo de confirmación interna disponible como [vector sintético](../../../services/infra-composable-crm/api/tests/fixtures/authority-v1-confirmed.json). La solicitud de claim añade al ejemplo anterior los digests de los bytes seleccionados acordados por Lambda y CRM, junto con el objeto comercial y su variante atribuida. Ejemplo comercial mínimo de la fixture.

```json
{"nombre":"Synthetic Company","email":"synthetic@example.test","telefono":"+34612000000","company_size":"2-5","gdpr_consent":true,"form":{"servicio_relacionado":"Cloud y DevOps","mensaje":"Solicitud comercial exclusivamente de prueba.","urgencia":"Durante este mes"}}
```

Sin flag o autenticación válida, CRM devuelve 404. La validación devuelve 422 depurado. Los resultados de negocio de la autoridad viajan con HTTP 200. Lambda traduce conflicto e incertidumbre a reconciliación y rechazo definitivo a 422. Timeout candidato de autoridad igual al menor entre timeout CRM configurado y presupuesto restante del handler, con abort y sin ampliar los reintentos. Confirmar presupuesto y headers en L3. El claim QA dura hasta 30 s y el capability hasta 1 h. Son valores candidatos.

| Transición | Resultado |
|---|---|
| Bootstrap aprobado → intento | Capability opaca antes del primer POST. Intento pendiente. |
| Intento + evidencia → reserva | Ads autorizado permite ATTRIBUTED; ausencia inicial de evidencia permite COMMERCIAL. Reserva y selección ligadas a una sola clave. |
| Reserva → commit | Claim válido y evidencia actual bajo el lock de recibo. Una transacción para formulario, oportunidad, recibo y dedupe. |
| Reserva reemplazada o autorización perdida → reconciliación | El claim anterior deja de servir. Si se desconoce el resultado, consultar recibo, sin sustituir el cuerpo de una clave ya usada. |
| Commit → respuesta perdida | Confirmación interna exige capability y ligaduras originales. Lookup devuelve solo estado. |
| Capability caducada → compactación | Borra capability y digests sensibles, conserva UUID mínimo para impedir entrada legacy y preservar referencias. |
| Retirada, denegación o supresión → terminal Ads | Borra evidencia vigente, identidad y datos publicitarios del snapshot. Conserva recibo comercial. |

Con CRM indisponible o timeout tras POST, conservar la referencia y reconciliar. Con autoridad de consentimiento temporalmente indisponible, ocultar Ads e identidad y preservar plazos originales. Una intención comercial nueva usa clave nueva solo tras decisión explícita, con riesgo de duplicado visible si la anterior sigue inconclusa. No hacer rollback binario a una versión que ignora reservas con tráfico activo. Mantener el gate en el ingress y conservar esquema, recibos y ledger.

## Handoff

- Web #154. Acordar bootstrap privado y adaptador público de estado. Persistir en sessionStorage solo UUID, capability y mínima expiración. Leer `sistenovo_consent` y usar evento `consent_update`. Releer la decisión dentro del Web Lock después de esperar y descartar eventos anteriores al estado vigente. Probar recarga y cierre de pestaña, conservar guardas producción y Amplify, y resolver lint Web por separado.
- Lambda #156. Implementar cliente real CRM, secreto inyectado y lookup de recibo. Validar `selection`, `payloadDigest` y claim en NEW/REPLAY. Propagar `X-Attribution-Claim` y UUID original al POST. El handler integrado consume CONFIRMED y transmite el claim al CRMAPI local real. La verificación en CT637 requiere L3. Ensayar timeouts, errores y protección de secretos con rutas privadas.
- CRM #157. La receta CT637 usa `QA_WEB_ORIGIN`; `runtime/lifecycle.sh` registra `https://qa-web.mailerblend.com` como valor versionado, sin evidencia de valor efectivo para este candidato. Cablear perfil qa, scope `sistenovo-qa`, origen exacto, rutas del esquema, catálogo/versionado de campañas, ventanas por proveedor y autoridad sintética aislada. Verificar de forma autorizada configuración efectiva, grants y filtros en reverse proxy. Probar rollout y rollback juntos en L3 después de autorización.

## ADR-16 a ADR-22 · aceptadas

| ADR | Propuesta y alternativa | Seguridad, privacidad, retención y aprobación |
|---|---|---|
| 16 | Capability 256 bits previa al POST en lugar de derivarla de UUID o email. | Hash en BD, comparación constante, un scope y 1 h QA; aprobar límite, rate limit, origen y bootstrap. |
| 17 | Recibo de PostgreSQL existente y claim ligado en lugar de persistencia paralela. | Una transacción y lock, claims QA de 30 s. Aprobar horizonte de recibos y UUID mínimos con corte legacy verificable. |
| 18 | sessionStorage mínimo en lugar de localStorage o cookies persistentes. | Sin PII ni Ads. La referencia se pierde al cerrar pestaña; aprobar UX y límite de recuperación. |
| 19 | Evidencia verificable por propósito separada del consentimiento declarado y capability, en lugar de inferir desde GDPR o ad_storage. | Denegación y retirada suprimen; incertidumbre oculta; vencimiento operativo acota la ventana sin superar 90 días desde captura. Aprobar autoridad, evidencia, purga, precedencia y retenciones por propósito. |
| 20 | Identidad original cifrada opcional con versión y secretos inyectados; alternativa limitarse a click IDs. | Probar roles efectivos y backup por versión, escribir con clave activa, leer anillo de claves explícito, retirar versiones tras expiración y backups. Aprobar custodia, acceso y uso; resolver clave faltante o incorrecta sin exponer texto claro. Hash puntual en CRM solo en fase futura con ad_user_data concedido y evidencia vigente. |
| 21 | Ledger externo protegido y restauración previa al tráfico; alternativa prolongar WAL con garantías verificables. | Solo UUID, fecha y control de completitud independiente; exportación, acceso y retención requieren aprobación. No incorporar un servicio nuevo sin decisión. |

ADR-22 aprueba el bono único para GCLID, GBRAID, WBRAID o MSCLKID con
evidencia vigente. QA-01 acota ambas ventanas a QA. QUALITY-01 permite
continuar la integración local con lint en FAIL. ROLLBACK-01 exige
conservar el esquema aditivo tras compactación y cerrar el ingress antes
de recuperar un binario incompatible.

Para producción quedan pendientes las ventanas de capability, claim,
recibo y UUID mínimo, custodia y retención del ledger, autoridad de
consentimiento, custodia de claves, grants efectivos, reverse proxy,
catálogo de campañas y requisitos efectivos de importación.

## Scoring y lint

Vector sintético con GDPR 5, intención 20, detalle 20 y urgencia 15. Ese desglose suma 60 (Hot); un `click_id_present` único añade 10 (70, Qualified).

| Caso | Base → candidato | Δ / motivo |
|---|---|---|
| GCLID, MSCLKID autorizados | 70 → 70 | 0 |
| GBRAID, WBRAID autorizados | 60 → 70 | +10, cambio de política ADR-22 |
| FBCLID, LI_FAT_ID | 70 → 60 | −10, cambio de política ADR-22 |
| TTCLID, campaña mapeada sin ID, proveedor desconocido sin ID, sin atribución | 60 → 60 | 0 |
| GCLID legacy vencido, denegado o ambiguo | 70 → 60 | −10, corrección de privacidad para V1 |
| Múltiples IDs válidos e inequívocos | 70 → 70 | 0, un solo bono |
| Dos formularios del mismo contacto, uno GCLID y otro sin ID | 70/60 → 70/60 | 0/0, scoring por formulario |

El lint JSON da 80 errores y 12 avisos en base, revisado y candidato. Una ubicación cambia entre base y revisado. Diagnósticos revisados y candidatos idénticos por archivo, regla, severidad, mensaje y coordenadas. G29 FAIL. Preparar PR separado con inventario por regla, correcciones por área, revisión de hooks y pruebas, y CI completa. Toda excepción requiere aprobación explícita.

Fase 4 pendiente. ADR-08, ADR-09 y ADR-10 se mantienen. Google Enhanced Conversions for Leads por Data Manager, identificadores como complemento. Fase 4a CSV manual Google y Microsoft. Fase 4b futura mediante APIs Data Manager y Microsoft.
