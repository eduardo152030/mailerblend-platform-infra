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

26 escenarios PASS y 14 BLOCKED. Un ensayo HTTP o PostgreSQL se identifica por su nivel. BLOCKED significa
que la combinación exigida aún carece de evidencia completa.

| Escenario | Estado | Evidencia |
|---|---|---|
| E2E-01 | PASS | Chromium capturó GCLID en inicio, navegó a Contacto, guardó snapshot y mostró la proyección en CRM UI. |
| E2E-02 | PASS | Chromium con MSCLKID, una proyección Microsoft y un outbox. |
| E2E-03 | PASS | Chromium con GBRAID y WBRAID en intentos separados. |
| E2E-04 | PASS | Chromium y SQL distinguieron primer toque y último pagado Google del último no directo orgánico. |
| E2E-05 | PASS | Navegación pagado → orgánico → directo. El directo conservó la atribución y las fechas anteriores. |
| E2E-06 | PASS | Tras un toque Google, llegada con Google y Microsoft dejó marcador sin IDs ni último pagado en SQL. |
| E2E-07 | PASS | Chromium denegado, recibo/snapshot/outbox 1/0/1. |
| E2E-08 | PASS | HTTP real con bootstrap sin evidencia y alta comercial exitosa. |
| E2E-09 | BLOCKED | Falta escenario Chromium con permisos distintos simultáneos. |
| E2E-10 | PASS | Varios formularios del mismo contacto en UI; cada alta tiene su propio recibo y snapshot. |
| E2E-11 | PASS | Repetición HTTP real con misma clave y mismo contacto retornado. |
| E2E-12 | PASS | Cambio comercial sobre clave confirmada devuelve HTTP 409. |
| E2E-13 | PASS | Dos POST simultáneos desde Chromium por gateway real devolvieron 409 y 200; SQL confirmó un recibo y un outbox. |
| E2E-14 | PASS | Chromium descartó respuesta confirmada tras el commit y recuperó el estado. |
| E2E-15 | PASS | Misma pestaña recargó con tres campos operativos, recibió CONFIRMED y limpió la referencia. |
| E2E-16 | PASS | Lookup HTTP real antes de enviar devuelve solo NOT_CONCLUSIVE. |
| E2E-17 | PASS | Chromium recibió solo NOT_CONCLUSIVE tras caducidad inducida en PostgreSQL y el POST fue rechazado con 409. |
| E2E-18 | PASS | Capability errónea y scope distinto inducido en BD dieron solo NOT_CONCLUSIVE en Chromium. |
| E2E-19 | BLOCKED | Carrera de retirada entre claim y finalización con fallos inyectados pendiente. |
| E2E-20 | BLOCKED | Expiración y purga en pruebas aisladas; falta reintento integrado. |
| E2E-21 | BLOCKED | PostgreSQL comprueba 15 min de identidad y 30 min de Ads, falta recorrido integrado temporal. |
| E2E-22 | PASS | Dos pestañas, retirada mientras se espera el Web Lock. El toque pendiente no se guardó con escritura normal, escritura fallida o escritura y borrado fallidos. |
| E2E-23 | BLOCKED | Evento storage obsoleto no reautorizó en tres variantes de fallos. Falta variar el orden de BroadcastChannel. Con escritura y borrado fallidos un documento nuevo tras cerrar ambas pestañas todavía leyó el grant persistido; la evidencia CRM sigue siendo necesaria. |
| E2E-24 | BLOCKED | Identidad original frente a edición probada en PostgreSQL; falta recorrido integrado. |
| E2E-25 | BLOCKED | Supresión conserva recibo y elimina identidad en PostgreSQL; falta recorrido integrado. |
| E2E-26 | PASS | UI real con JWT sintético, estado verificado/redactado y negativo HTTP 403. La oportunidad mostró el formulario de origen y ocultó IDs raw. |
| E2E-27 | BLOCKED | Scoring aprobado probado en la suite CRM; falta matriz completa en el recorrido integrado. |
| E2E-28 | PASS | Restricción SQL limitada al UUID forzó 502 desde Chromium; cero contactos, recibos y snapshots, con reintento exitoso tras quitarla. |
| E2E-29 | PASS | Restricción de recibo limitada al UUID forzó 502 desde Chromium, rollback íntegro y reintento posterior exitoso. |
| E2E-30 | PASS | Outbox 1 tras pérdida y reconciliación; regresión aislada de dedupe por reintento. El worker permanece apagado. |
| E2E-31 | BLOCKED | Legacy probado en aislamiento; falta repetir el perfil legacy completo con gateway. |
| E2E-32 | BLOCKED | Suites L1 contra fallback; falta escenario integrado. |
| E2E-33 | PASS | El origen QA y /contacto sobrevivieron a Web, Lambda y CRM en SQL. |
| E2E-34 | BLOCKED | Pruebas independientes bloquean combinaciones inválidas; falta configurar el runtime completo contra ellas. |
| E2E-35 | PASS | Ráfaga de 28 bootstraps: 10 admitidos, 18 HTTP 429 y cero recibos. La compactación con límite 1 afectó una sola capability. |
| E2E-36 | PASS | Chromium perdió bootstrap, no hizo POST comercial y SQL mostró cero recibos. |
| E2E-37 | BLOCKED | Expiración y reemplazo probados en PostgreSQL; falta gateway con tiempo controlado. |
| E2E-38 | BLOCKED | Restore real en PostgreSQL aislado pasa; falta validar reapertura y conciliación post-backup. |
| E2E-39 | PASS | Restore aislado rechazó archivo ausente, firmado pero truncado, stale o con hueco. |
| E2E-40 | BLOCKED | Flags y DDL seguros probados. Legacy permitió ingreso reservado durante ensayo revertido; falta probar cierre del ingress en runtime completo. |

## Gates reevaluados

| Conjunto | Resultado | Gates |
|---|---|---|
| INT | PASS | G01–G04 (decisiones, checkpoints, digests, regresión R09), G06 (ledger incompleto), G08–G18 (bootstrap, sesiones, cliente, claims, concurrencia SQL, pérdida, lookup), G19 (capability y scope), G24–G25 (snapshots, rotación), G27–G28 (UI, outbox), G31–G34 (egress, remediación lint, preflight y límites) |
| INT | BLOCKED | G05 (rollback/ingress), G07 (matriz de scoring integral), G20–G23 (matriz de autorización, expiración y races), G26 (restore post-backup), G29–G30 (política integrada y E2E), G35 (publicación Web) |
| Web | PASS ISOLATED | G01–G07, G09, G11–G12, G15–G18 |
| Web | BLOCKED | G08, G10, G13, G19–G20, quedan carreras/fallos de almacenamiento, verificación completa de eventos, rollback y publicación |
| Web | FAIL | G14, lint del candidato |
| Lambda | PASS ISOLATED | G01–G15, G18–G19, G22–G23, suites y tráfico HTTP local |
| Lambda | PASS WITH DOUBLES | G16, fault injection de respuesta y pruebas de reconciliación |
| Lambda | PASS DOCUMENTAL | G17, G21, G24, dependencias, empaquetado y rollback |
| Lambda | PASS | G25, borrador existente y trazabilidad |
| Lambda | BLOCKED | G20, suites y typecheck pasan, falta verificación integral de build CDK esta ronda |
| CRM | PASS ISOLATED | G01–G09, G11–G25, G26, G28, suites PostgreSQL y UI con pruebas aisladas |
| CRM | BLOCKED | G10 y G27, rollback e ingress completo, roles efectivos y proxy |
| CRM | FAIL | G29, lint del candidato |
| CRM | PASS | G30, borrador existente y evidencia de revisión |

Los gates de restore que figuran aislados acreditan reconciliación de
supresión y expiración en una BD restaurada, con rollout y custodia de
producción pendientes. Los gates de scoring aislados acreditan los
vectores ADR-22 en el motor y la ingesta, con recorridos E2E restantes.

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
