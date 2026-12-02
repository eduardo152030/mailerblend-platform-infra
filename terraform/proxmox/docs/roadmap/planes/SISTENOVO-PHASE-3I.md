# Sistenovo · Fase 3I · Integración local

02/12/2026, Europe/Madrid. BLOCKED para aceptación completa. Épica #153, tareas Web #154, Lambda #156, CRM #157 y Offline #155. Dependencias R2 #109, R5 #112 y R6 #113.

| Componente | Worktree | Rama | PR | HEAD inicial verificado |
|---|---|---|---|---|
| Web | /tmp/attribution-audit-web | feature/sistenovo-attribution-engine | [#8](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/pull/8) | 6fb3355629382bba8eeb6f9c09a2f374a225137d |
| Lambda | /tmp/sistenovo-lambda-phase2 | feature/sistenovo-attribution-contract | [#6](https://github.com/eduardo152030/nucleotecnologico-leads-backend/pull/6) | 88b5faae0759df677cb3e0a43a0058c2d8bfe913 |
| CRM | /tmp/sistenovo-crm-phase3 | feature/sistenovo-crm-attribution-v1 | [#159](https://github.com/eduardo152030/mailerblend-platform-infra/pull/159) | 93dfab603782ae84ab9f9710a6f4399f1019d939 |

- [x] Verificar los tres HEAD y registrar alcance y decisiones.
- [ ] CRM #157, R09–R11 y scoring con evidencia aislada; bootstrap real. Pendiente completar cobertura residual.
- [x] Lambda #156, cliente privado de autoridad, adaptadores y claim.
- [ ] Web #154, bootstrap, reconciliación y concurrencia de consentimiento.
- [ ] Integración aislada L1/L2 con Chromium, CRM UI y PostgreSQL.
- [ ] Lint independiente, preflight CT637 y entrega de borradores sujetos a auditoría de publicación.

CT637 L3 requiere nueva autorización. Fase 4 TODO.

## Resultado de la ronda local

- CRM R09 elimina candidatos pagados con fecha anterior o igual a la
  ambigüedad antes de redactar el marcador. Regresiones Python para Google
  y Microsoft y purga PostgreSQL con el recibo conservado. Corresponde a
  C01–C09, en particular empate y C09. Queda ampliar el escenario combinado
  con restauración, retirada y varios proveedores.
- CRM R10. A pasó up, repetición y down en catálogo aislado. B rechazó el down
  después de compactar, con esquema y recuento de recibos intactos. C probó
  que el candidato con flag apagado conserva y bloquea la reserva. El binario
  legacy real aceptó la clave reservada dentro de una transacción sintética
  revertida. El ingreso debe quedar cerrado mientras se ejecute ese binario.
- CRM R11. Restore aislado con ledger HMAC-SHA-256 y un checkpoint
  independiente. Ledger ausente, firma errónea, scope incorrecto, watermark
  viejo y truncamiento o hueco incluso con firma válida bloquearon. Aplicar
  dos veces preservó recibo y formulario y evitó resucitar Ads. Aún requiere
  verificación de conciliación de escrituras posteriores al backup.
- Scoring. Vectores de los siete identificadores, umbral 25 Cold → 35
  Qualified, múltiples IDs válidos con un solo bono y Qualified comercial
  de 45 sin click. Cambios 60→70 para braids y 70→60 para Meta/LinkedIn son
  ADR-22, con puntuación histórica conservada.
- Integración HTTP y Chromium. QA Web HTTPS loopback → gateway real → handler
  Lambda real → FastAPI real → PostgreSQL 16 por socket privado. DNS y TLS
  del navegador fijados al destino local. Las llamadas instrumentadas de
  bootstrap y submit pasaron por gateway HTTP en loopback. Las fixtures
  de evidencia se insertaron en el PostgreSQL aislado. Se bloqueó egress
  del navegador y se fijó el destino de Lambda a CRMAPI loopback. Sin worker
  de envío. Resultado por intento, recibo/snapshot/outbox: Google 1/1/1,
  Microsoft 1/1/1 y denegado 1/0/1. En el caso denegado se descartó la
  respuesta tras el commit y se comprobó recarga, CONFIRMED y un único POST.
- CRM UI. Compilación real con API real y JWT sintético inyectado como fixture
  de login. Verificado en contactos reales del ensayo: múltiples formularios,
  Google y Microsoft verificados, registros redactados y formulario comercial
  sin atribución. API del proyecto equivocado devolvió 403.
- Web exportó el candidato local. Auditoría GitHub mostró webhook activo de
  push. La rama y el preview efectivos de Amplify no pudieron verificarse.
  Se conserva local también la rama independiente de lint Web (0 errores,
  8 avisos). El candidato Web sigue en 15 errores/8 avisos, el CRM UI de
  atribución sigue en 80/12. Las tres correcciones iniciales de lint CRM
  están aisladas en la rama dedicada; faltan los diagnósticos de tipado.
- Preflight L3 en el [runtime versionado](../../../services/infra-sistenovo-qa/runtime/README.md).
  Solicitar autorización específica para comprobar configuración efectiva,
  instalar artefactos revisados y aplicar migraciones en CT637, ejecutar la
  matriz sintética y hacer rollback acotado si falla. Pendientes imágenes
  inmutables, grants y confirmación de egress, Mailpit y autoridad QA.

Fase 3I BLOCKED para aceptación completa. Siguiente paso: revisión
independiente de los candidatos y completar los escenarios locales pendientes.

## Resultado por escenario E2E

40 escenarios funcionales PASS. Los casos previos conservan su evidencia y revisión original. Un ensayo HTTP o PostgreSQL se identifica por su nivel. BLOCKED significa
que la combinación exigida aún carece de evidencia completa.

| Escenario | Estado | Nivel | Evidencia |
|---|---|---|---|
| E2E-01 | PASS | L2-E2E | Chromium capturó GCLID en inicio, navegó a Contacto, guardó snapshot y mostró la proyección en CRM UI. |
| E2E-02 | PASS | L2-E2E | Chromium con MSCLKID, una proyección Microsoft y un outbox. |
| E2E-03 | PASS | L2-E2E | Chromium con GBRAID y WBRAID en intentos separados. |
| E2E-04 | PASS | L2-E2E | Chromium y SQL distinguieron primer toque y último pagado Google del último no directo orgánico. |
| E2E-05 | PASS | L2-E2E | Navegación pagado → orgánico → directo. El directo conservó la atribución y las fechas anteriores. |
| E2E-06 | PASS | L2-E2E | Tras un toque Google, llegada con Google y Microsoft dejó marcador sin IDs ni último pagado en SQL. |
| E2E-07 | PASS | L2-E2E | Chromium denegado, recibo/snapshot/outbox 1/0/1. |
| E2E-08 | PASS | L2-HTTP | HTTP real con bootstrap sin evidencia y alta comercial exitosa. |
| E2E-09 | PASS | L2-E2E | 8 variantes del productor Web real. A/B/D/E persistieron la plataforma autorizada con bono único. C/G/H mantuvieron 1 recibo, 1 formulario, 1 oportunidad, 1 outbox y 0 snapshots. F persistió la ambigüedad sin ganador ni bono. |
| E2E-10 | PASS | L2-E2E | Varios formularios del mismo contacto en UI; cada alta tiene su propio recibo y snapshot. |
| E2E-11 | PASS | L2-HTTP | Repetición HTTP real con misma clave y mismo contacto retornado. |
| E2E-12 | PASS | L2-HTTP | Cambio comercial sobre clave confirmada devuelve HTTP 409. |
| E2E-13 | PASS | L2-E2E | Dos POST simultáneos desde Chromium por gateway real devolvieron 409 y 200; SQL confirmó un recibo y un outbox. |
| E2E-14 | PASS | L2-E2E | Chromium descartó respuesta confirmada tras el commit y recuperó el estado. |
| E2E-15 | PASS | L2-E2E | Misma pestaña recargó con tres campos operativos, recibió CONFIRMED y limpió la referencia. |
| E2E-16 | PASS | L2-HTTP | Lookup HTTP real antes de enviar devuelve solo NOT_CONCLUSIVE. |
| E2E-17 | PASS | L2-E2E | Chromium recibió solo NOT_CONCLUSIVE tras caducidad inducida en PostgreSQL y el POST fue rechazado con 409. |
| E2E-18 | PASS | L2-E2E | Capability errónea y scope distinto inducido en BD dieron solo NOT_CONCLUSIVE en Chromium. |
| E2E-19 | PASS | L2-E2E | El gateway pausó entre claim y finalización. Retirada previa y durante espera del advisory lock provocaron 409 y estado NOT_CONCLUSIVE, 0 recibos y 0 snapshots; la repetición retirada no admitió Ads ni camino legacy. |
| E2E-20 | PASS | L2-E2E | Chromium perdió respuesta tras commit. Purga con reloj de prueba superó el TTL del toque sin vencer la capability. Lookup con la referencia original y un único POST. Recibo, formulario, oportunidad y outbox 1/1/1/1. |
| E2E-21 | PASS | L2-E2E + L2-DB | Altas Chromium reales. Reloj de prueba 16/31/46 min comprobó identidad de 15 min, Google de 30 min y Microsoft de 45 min. Ambos recibos se conservaron. |
| E2E-22 | PASS | L2-E2E | Dos pestañas, retirada mientras se espera el Web Lock. El toque pendiente no se guardó con escritura normal, escritura fallida o escritura y borrado fallidos. |
| E2E-23 | PASS | L2-E2E | Dos pestañas y lock con eventos storage y consent_update atrasados, BroadcastChannel demorado y fallos de escritura/borrado. Grant persistido tras cerrar pestañas sin prueba CRM carece de autoridad. |
| E2E-24 | PASS | L2-E2E + L2-DB | Formulario real con evidencia ads_user_data. Fixture SQL parametrizada autorizada modificó exactamente un contacto sintético. Se conservaron UUID, ciphertext, oportunidad, huella y recibo. Resolver privado devolvió el original y la proyección HTTP ordinaria lo ocultó. |
| E2E-25 | PASS | L2-E2E | Chromium creó Ads e identidad. Una lectura concurrente esperó al lock de retirada y devolvió ausencia. Cero identidad y evidencias, un recibo confirmado, re-grant rechazado y UI real en REDACTED. |
| E2E-26 | PASS | L2-E2E | UI real con JWT sintético, estado verificado/redactado y negativo HTTP 403. La oportunidad mostró el formulario de origen y ocultó IDs raw. |
| E2E-27 | PASS | L2-E2E | Los siete IDs, campaña sin ID, orgánico, ausencia, caducidad, denegación, ambigüedad y múltiples IDs pasaron. PostgreSQL confirmó desglose, umbrales 25 Cold y 35 Qualified, 45 Qualified sin Ads y formularios independientes. La prueba de campaña valida el bono con un payload sin ID; catálogo operativo pendiente. |
| E2E-28 | PASS | L2-E2E | Restricción SQL limitada al UUID forzó 502 desde Chromium; cero contactos, recibos y snapshots, con reintento exitoso tras quitarla. |
| E2E-29 | PASS | L2-E2E | Restricción de recibo limitada al UUID forzó 502 desde Chromium, rollback íntegro y reintento posterior exitoso. |
| E2E-30 | PASS | L2-E2E | Outbox 1 tras pérdida y reconciliación; regresión aislada de dedupe por reintento. El worker permanece apagado. |
| E2E-31 | PASS | L2-HTTP | Gateway legacy real dio alta y replay 200. Contacto/formulario/oportunidad/outbox/recibo 1/1/1/1/1. Una clave reservada V1 devolvió 409 y quedó sin recibo. |
| E2E-32 | PASS | L2-E2E | Versión, consentimiento, Unicode, cronología, tamaño y conflicto inválidos desde Chromium. Cada alta conservó un recibo/outbox, cero snapshot y cero bono pese a campos legacy. |
| E2E-33 | PASS | L2-E2E | El origen QA y /contacto sobrevivieron a Web, Lambda y CRM en SQL. |
| E2E-34 | PASS | L2-HTTP | Gateway y CRMAPI reales rechazaron origen, destinos erróneo y productivo, secreto u origen ausente, allowlist contradictoria, scope e incompatibilidad de retención. Cero recibos para el intento inválido. |
| E2E-35 | PASS | L2-E2E | Ráfaga de 28 bootstraps: 10 admitidos, 18 HTTP 429 y cero recibos. La compactación con límite 1 afectó una sola capability. |
| E2E-36 | PASS | L2-E2E | Chromium perdió bootstrap, no hizo POST comercial y SQL mostró cero recibos. |
| E2E-37 | PASS | L2-E2E | Claim sustituido, vencido, ajeno y con payload diferente rechazados con 409. Cero primera escritura y recuperación legítima del mismo intento con un solo recibo. |
| E2E-38 | PASS | L2-DB + L2-HTTP | Backup físico verificado y PITR al target explícito. Recuperados 3 commits, 2 posbackup, con recibos y outbox originales. HMAC, supresión poscorte, purga, lookup y replay sin duplicado. Pasaron N01–N10. |
| E2E-39 | PASS | L2-DB | Restore aislado rechazó archivo ausente, firmado pero truncado, stale o con hueco. |
| E2E-40 | PASS | L2-HTTP | Gateway aislado cerrado antes de ejecutar legacy. Puerto rechazó escritura con reserva activa. Esquema, reserva y recibo preservados. Reapertura solo tras iniciar binario compatible y comprobar estados. |

## Gates reevaluados

| Conjunto | Resultado | Gates |
|---|---|---|
| INT | PASS | G01–G06 (decisiones, checkpoints, digests, R09, rollback e integridad del ledger), G07 (scoring en HTTP y SQL), G08–G18 (bootstrap, sesiones, cliente, claims, concurrencia SQL, pérdida, lookup), G19–G26 (capability, consentimiento, snapshots, rotación y PITR), G27–G30 (UI, outbox y fallo seguro de QA), G31–G34 (egress, remediación lint, preflight y límites) |
| INT | BLOCKED | G35 (publicación Web) |
| Web | PASS ISOLATED | G01–G09, G11–G12, G15–G18 |
| Web | BLOCKED | G10, G13, G19–G20, quedan fallos de almacenamiento antes de bootstrap, verificación completa de eventos de medición, rollback y publicación |
| Web | FAIL | G14, lint del candidato |
| Lambda | PASS ISOLATED | G01–G15, G18–G19, G22–G23, suites y tráfico HTTP local |
| Lambda | PASS WITH DOUBLES | G16, fault injection de respuesta y pruebas de reconciliación |
| Lambda | PASS DOCUMENTAL | G17, G21, G24, dependencias, empaquetado y rollback |
| Lambda | PASS | G25, borrador existente y trazabilidad |
| Lambda | PASS ISOLATED | G20, Jest, suites del handler, cliente de autoridad, typecheck, build, Node 20 y Cloud Assembly CDK offline. |
| CRM | PASS ISOLATED | G01–G09, G11–G25, G26, G28, suites PostgreSQL y UI con pruebas aisladas |
| CRM | PASS ISOLATED | G10, esquema conservado y rollback de aplicación con ingress cerrado. |
| CRM | BLOCKED | G27, roles efectivos y proxy de CT637. |
| CRM | FAIL | G29, lint del candidato |
| CRM | PASS | G30, borrador existente y evidencia de revisión |

Los gates de restore que figuran aislados acreditan reconciliación de
supresión y expiración en una BD restaurada, con rollout y custodia de
producción pendientes. ADR-22 está verificada en HTTP y SQL. La activación del catálogo de campañas sigue su preflight independiente.

## Artefactos L2 de referencia

- Web local `897d874839d8cd71f002c6b927d4ea9879d5558f`. Bundle Vite
  `b81e1467ea1a9328391a5c042f265cb80166300d449c9200b39edb5510841732`.
- Lambda `ac3676c4d3739f00c5d6d2292711c01f0e279e22`. Bundle Node
  `5660ed5ab492039a88ce5edf4009bb7ddbb77b7259abd6807da1e3e6b7b9a4d9`.
- CRM corresponde a la revisión que contiene este plan. Bundle CRM UI
  `a73ab087993e3199e89b8ef727fadb91cb35cf687eb1045962784d211be6eca7`.
- Lint independiente Web `c7cf27cc5dc20e7c9f61741cf8c03af2ee20ea09` (0/8),
  CRM `7edf02d7ecc0864bc9e3271e4d2b253e0b123ff1` (77/12). Faltan 77
  correcciones de tipos, con contratos reales y estrechamiento de tipos
  en los límites de API, antes de proponer PR CRM de lint.

## Cierre local de seguimiento

Revisiones finales del runtime local. Web `c8d816f28465eb0796cb643ecdd68fe6ff878fdd`,
bundle `00ce5b3695a29539a0b68810eba78df35de1823ec45b9c73ec6fd62ca5622bbe`.
Lambda `f17705a6f07a380ef0c0bfcc2210ee96cd634ce7`, bundle Node 20
`3e79b96663819ed2322e75efce8aeb65c3ae0c542e4f32c64c8a10a2526f8b70`.
CRM corresponde a la revisión que contiene este plan y conserva el bundle CRM UI
de la ronda anterior. Los digests de imágenes inmutables de CT637 quedan por
preparar y verificar bajo autorización L3. Migraciones 21 y 22.

Comandos reproducibles en `/tmp/sistenovo-3i-runtime` con el runtime aislado
arrancado. `node claims-closeout-browser.mjs` cubre 19 y 37.
`node expiry-closeout-browser.mjs` cubre 20, `node evidence-closeout-browser.mjs`
y `node suppress-ui-browser.mjs` cubren 21 y 25. `node consent-closeout-browser.mjs`
cubre 23. `node closeout-browser.mjs` cubre 27 y 32, y la evidencia parcial de 09.
`python3 policy-closeout.py` y `python3 rollback-closeout.py` cubren 34 y 40.
Las dos últimas usan exclusivamente puertos loopback adicionales. El
ensayo R09/R11 se reejecuta con `pytest -q tests/test_attribution_v1.py` y los
binarios y socket privados especificados por las variables PHASE3_PG_*.
Fixture de red bloquea destinos distintos de CRM loopback. Chromium bloquea
tráfico externo. Los procesos de aplicación y PostgreSQL se detienen tras el ensayo.

Amplify sigue BLOCKED para publicar Web. GitHub confirma webhook activo de push.
La sesión carece de perfil AWS autorizado, credenciales y CLI, por lo que faltan
lecturas autenticadas de aplicación, región, auto-build, ramas, previews y jobs.
El candidato local se conserva en bundle Git verificable. Lint Web independiente
sigue 0/8. CRM lint pasa de 77 a 69 errores con 12 avisos en el
[Draft #160](https://github.com/eduardo152030/mailerblend-platform-infra/pull/160).
WEB-G14 y CRM-G29 siguen FAIL en candidatos de atribución.

Solicitud L3 separada, aún pendiente de autorización. Aprobar solo el
preflight y el ensayo de los SHA anteriores en CT637 con DNS/TLS privado,
artefactos inmutables, grants PostgreSQL observados, secreto QA dedicado,
evidencia sintética, Mailpit y egress cerrado. Exigir restore con garantía
post-backup e ingress cerrado al ejecutar legacy. Sin cambio ni ejecución en
CT637 durante esta ronda. Fase 4 TODO.

## Aceptación final local

**LOCAL FUNCTIONAL ACCEPTANCE: 40/40 PASS.** Esta revisión cierra solo
E2E-09, E2E-24 y E2E-38. El [registro](../DECISIONS.md) delimita la
fixture de consentimiento QA, la mutación SQL autorizada y el PITR local.
Los 37 casos anteriores mantienen su nivel, revisión y evidencia previos.
La regresión CRM de identidad, supresión, recibos y restore dio 41 PASS.
Web pasó typecheck, build QA y nueve tests. Lambda conserva su SHA aprobado.

- E2E-09 y E2E-24. [Runner desde un clúster limpio](../../../services/infra-composable-crm/recovery/tests/qa_browser_runtime.py)
  y [ensayo Chromium](../../../services/infra-composable-crm/recovery/tests/qa_producer.mjs).
  Usar `--local-synthetic-only --pg-bin "$QA_PG_BIN" --lambda-bundle "$QA_LAMBDA_BUNDLE"
  --web-dist "$QA_WEB_DIST" --playwright-module "$QA_PLAYWRIGHT_MODULE" --chromium "$QA_CHROMIUM"`.
  Web se compila con perfil `attribution-integrated-qa`, origen exacto
  `https://qa-local.example.test:8443`, URL /api/leads/submit y flags
  integrados de captura, transmisión y fixture local.
- E2E-38. [Arquitectura, comando, métricas y negativos](../../../services/infra-composable-crm/recovery/RECOVERY.md#ensayo-walpitr-local-de-fase-3i).
  El restore prueba dos commits posbackup, preservación de identidades
  y gate de privacidad previo a reapertura. Cumple aceptación local.
- Candidatos. Web local `40e272bc3401c79944687bdf0157b7055addaa4e`.
  Remoto Web `6fb3355629382bba8eeb6f9c09a2f374a225137d`.
  Lambda `f17705a6f07a380ef0c0bfcc2210ee96cd634ce7`. CRM corresponde
  a la revisión que contiene esta aceptación. Web sigue local.
  No hay perfil AWS autorizado para auditar Amplify en esta sesión.
- Lint en atribución. WEB-G14 y CRM-G29 FAIL con 15/8 y 80/12.
  El [Draft CRM lint #160](https://github.com/eduardo152030/mailerblend-platform-infra/pull/160)
  pasa de 69/12 a 60/12. Candidato de lint Web local 0/8.
- Revisión independiente puede evaluar los candidatos exactos y el bundle
  de Web. Merge pendiente por lint y publicación. INT-G35 BLOCKED y
  CRM-G27 pendiente de grants y proxy efectivos de CT637.
- Solo propuesta L3. Reutilizar topología CT637, migraciones 21/22,
  DNS/TLS privado, ruta pública QA, rutas privadas CRM, grants efectivos,
  secretos QA, evidencia sintética, Mailpit y egress cerrado. Verificar
  digests de imágenes antes de instalar. PITR cubre aceptación local.
  Cualquier ensayo de restauración en CT637 requiere autorización separada
  y un destino aislado. Preservar el gate de rollback e ingress cerrado.


## L3-A CT637 y QUALITY-02

Consultar [PRE-01–20 y L3-G01–25](CT637-L3-PREFLIGHT.md). Auditoría en
lectura realizada el 02/12/2026. L3-A BLOCKED, L3-B NOT EXECUTED y
40/40 local preservado. Draft #160 vuelve a revisión con 0 errores/12
avisos. Los HEAD de atribución conservan sus gates lint hasta integrar
sus correcciones; los snapshots combinados se prueban aparte.


## Preparación L3-P

[Candidato local y controles escalonados](CT637-L3-P-CANDIDATE.md). La prueba operativa y la revisión Web independiente permanecen pendientes.


## Ejecución CT637

B1 y B2 ejecutados. B3 reabierto en la LAN privada con pruebas parciales.
La matriz 40/40 de laboratorio conserva su nivel previo. Para la evidencia
nueva y el criterio de cierre, consultar el [registro L3](CT637-L3-P-CANDIDATE.md#ejecución-l3-del-02122026).
