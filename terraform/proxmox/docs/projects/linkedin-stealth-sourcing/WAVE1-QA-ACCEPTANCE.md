# Wave 1 — plan de aceptación en QA aislada

**Ámbito:** #244 CRM integrity y #245 worker security. La ejecución vigente usa
PR #286 y base `dd31326214fb93848cfad1cf4fb926915155f670`. Los SHAs de candidatos
históricos no sustituyen la identidad OCI del candidato actual. Nada de este
documento aprueba merge, despliegue o producción.

## Ejecución actual — 04/12/2026

| Grupo | Resultado actual | Límite |
|---|---|---|
| CRM-01…05 | **PASS** en `lss-migration-rehearsal`; migraciones 28/29, reconciliación 67, preservación y rollback | Suite directa actual: 19/19 PASS, 0 skip |
| CRM-06…12 | **PASS** contra GoTrue/API reales del OCI `9a803d57…`; roles, concurrencia, ledger y reporte manual | No incluye todavía el nuevo workspace #206 |
| CRM-13 | **FAIL en el OCI desplegado** por payload JSONB string y replay 409; **PASS en 19/19 tests del fix** `text::jsonb` | Requiere nuevo OCI y repetición integrada; no cerrar aún |
| WRK-01/02/03/04/06 | **PASS** en worker vivo y mocks; cero acciones externas | 14 tests worker también PASS |
| WRK-05/07 | **PASS** en CT637: DNAT/DOCKER-USER/INPUT/FORWARD, IPv4/IPv6, cross-project, rollback/reapply, SSH/monitoring | Hash del script idéntico a la fuente |
| SIS-01/02 | **PASS** browser real admin/operator, login/logout y permisos | Sin tokens exportados |
| SIS-03 | **PARCIAL**: CRM `/` y `/_svc/ready` HTTPS 200; preview Web exige auth y el checker legado 18095 está obsoleto | No marcar el caso completo |
| SIS-04…07 | **BLOCKED para nueva ejecución** por acceso preview y ausencia local de las 79 fixtures históricas | Evidencia 6/6 anterior no se renombra como actual |
| SIS-08/09 | **PASS**: TLS verify 0; Node Exporter/cAdvisor HTTP 200 y cAdvisor healthy | Web 401 es protección esperada, no fallo TLS |
| SIS-10 | **PARCIAL/PRESERVADO**: 10 contenedores estables, base/volumen correctos y IDs disponibles | Falta comparación byte a byte posterior al candidato revisado |

El smoke OCI actual volvió a pasar sin acciones externas. La migración integrada
00/28/29 necesitó permisos/columnas QA y quedó con dump privado previo; la última
aplicación devolvió `changed=false`. La revisión independiente, el nuevo OCI y la
regresión completa posterior siguen siendo obligatorios para Gate E.

## Matriz CRM #244

| ID | Escenario | Prueba y evidencia requerida |
|---|---|---|
| CRM-01 | Migración 28 forward | Rehearsal PG16 desde secuencia explícita y fixtures legacy sintéticos; ledger/version y constraints |
| CRM-02 | Idempotencia | Segunda ejecución sin duplicados ni cambios semánticos; diff de esquema |
| CRM-03 | Limitación rollback | Sin actividad posterior: rollback controlado; con ledger/lifecycle posterior: rechazo y forward-only |
| CRM-04 | Reconciliar falsas invitaciones | Solo forma exacta legacy importada; agregados antes/después, historia `UNVERIFIED` |
| CRM-05 | Preservar actividad legítima | Registros provider-evidence, ambiguos, legítimos, ajenos y corregidos sin tocar |
| CRM-06 | Aprobación≠entrega | Aprobación de contenido exacto termina en `AWAITING_MANUAL_ACTION`, cero outreach |
| CRM-07 | Actor autenticado | JWT actor obligatorio; spoof de body/header, anónimo, viewer y cross-project sin efecto |
| CRM-08 | Contenido stale | Edición tras aprobación invalida/rechaza; reintentos no envían |
| CRM-09 | Aprobaciones concurrentes | Dos actores/transacciones; una transición válida y ausencia de duplicados |
| CRM-10 | Acción manual | Registro sintético humano con actor/tiempo/evidencia; no promueve verificación externa |
| CRM-11 | Ledger append-only | UPDATE/DELETE no autorizados fallan; replay idempotente y correlación completa |
| CRM-12 | Autorización cruzada | Lead/aprobación/proyecto distintos denegados, sin filas ni provider calls |
| CRM-13 | Lifecycle | Todas las transiciones válidas/inválidas y replay; invariantes cross-dimension |

Ejecutar los 13 tests focused y la suite CRM completa con `PHASE3_PG_SOCKET` del
cluster rehearsal: no se aceptan 16 skips. Los dos fallos baseline #246 deben
resolverse en PR separado o tener excepción formal; no se ocultan ni se mezclan
fixes de atribución en #244. Registrar recuento ejecutado/fallido/skip y SHA.

## Matriz worker #245

| ID | Escenario | Resultado esperado |
|---|---|---|
| WRK-01 | Token ausente en request | 401 antes de parseo/provider/DB |
| WRK-02 | Token inválido o expected vacío | 401 fail-closed, timing safe, cero side effects |
| WRK-03 | Token válido + mocks | Respuesta sintética; implementación local en #245 PASS, pendiente revisión/integración/runtime |
| WRK-04 | Error provider | Mensaje sanitizado, sin secretos/URLs con key/stack sensible |
| WRK-05 | Aislamiento | NET-05…20; Docker DNAT/DOCKER-USER, LXC, IPv4/IPv6 y rollback |
| WRK-06 | Cero LinkedIn | Journal estático/dinámico: cero login/search/invite/message/browser/retry |
| WRK-07 | Reaplicación | nft byte-estable, idempotente, established/SSH/monitoring preservados |

El aislamiento de namespace ya realizado en Wave 1 no prueba Docker/Proxmox/LXC.
La validación #245 debe ejecutarse en un entorno desechable Docker-capable con
CAP_NET_ADMIN o en CT637 solo tras autorización y backup. No usar CT620 productivo.

## Regresiones Sistenovo compartidas

| ID | Flujo | Criterio |
|---|---|---|
| SIS-01 | Lead intake | Recibo único, formulario/oportunidad y outbox correctos con datos sintéticos |
| SIS-02 | Atribución | Consentimiento, GCLID/MSCLKID, snapshots, último pagado/directo y revocación |
| SIS-03 | Offline conversions | Elegibilidad, exportación manual sintética, replay e importes exactos |
| SIS-04 | Autenticación | GoTrue estable y candidato; issuer/audience/roles correctos |
| SIS-05 | Permisos CRM | `crm_qa`, auth, offline y LSS sin privilegios cruzados |
| SIS-06 | Notificaciones | Mailpit único, una entrega por evento, cero relay externo |
| SIS-07 | Migraciones existentes | Secuencia hasta 27 preservada; 28 solo candidato/rehearsal |
| SIS-08 | Disponibilidad | Diez contenedores estables, 18443, volúmenes e imágenes previos conservados |

## Orden y evidencia

1. Verificar manifiesto/digests y aislamiento negativo; HALT ante fuga.
2. CRM-01…05 en rehearsal; luego CRM-06…13 con API candidata.
3. WRK-01/02/04/06 sin providers reales; WRK-03 permanece bloqueado si no hay mocks.
4. SIS-01…08 en estable y candidato; comparar conteos solo de fixtures sintéticos.
5. Ejecutar backup, restauración, observabilidad FIRING/RESOLVED y rollback.
6. Publicar artefactos por ID con commit, imagen, entorno, fecha y logs redacted.
7. Revisión independiente de cada SHA/base y aceptación PO del riesgo residual.

**Evidencia histórica local 03/12/2026 (no es la ejecución actual):** main `d9d5cf…` 45 passed/2 failed/0 skipped; #244
`c69b5af…` 58 passed/2 failed/0 skipped; temporal #244+#246 60 passed/0 skipped;
#246 solo 47 passed/0 skipped. PostgreSQL 16.16 desechable, 16 casos ejecutados.
PR #253 queda pendiente de revisión. Esto no prueba CT637.

**Bloqueos históricos 03/12/2026:** #192 incompleto (builds/SBOM reales); endpoint candidate #245
pendiente de revisión/integración; firewall LSS no aplicado/probado; backup
diario/off-host ausente; Profile B sin plan update-only ni aprobación; #253 sin
revisión independiente; suites/E2E no ejecutados en CT637. No declarar QA aceptada.
