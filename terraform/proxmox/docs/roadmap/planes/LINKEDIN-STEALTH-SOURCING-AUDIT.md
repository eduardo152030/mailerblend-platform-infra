# LinkedIn Stealth Sourcing — auditoría y backlog de producción

- **Estado:** DONE documental; PR #237 en revisión, sin implementación.
- **Versión:** V1.
- **Rama:** `docs/linkedin-stealth-sourcing-audit`.
- **Worktree:** `/home/jainer/work/mailerblend-platform-infra-linkedin-stealth-audit`.
- **Base Git actualizada antes del primer commit:** `f56f64bf01a38dcd7d12c61cdf55ef89dc8df7bc`.
- **SHA inicial de la ronda `implementation` (diff de entrega):** `f56f64bf01a38dcd7d12c61cdf55ef89dc8df7bc`.
- **Snapshot de código/producción auditado:** `c0a2f46d2a3779c3a243ccdfcbad56360af5b717`.
- **Fecha:** 2026-12-03 (Europe/Madrid).
- **Referencia previa:** issue #65.

## Alcance

Auditar el estado declarado, implementado y desplegado de LinkedIn Stealth
Sourcing en CT618, CT619 y CT620 y sus dependencias; reconstruir misión,
requisitos e identidades comerciales. Crear los catorce documentos de
`docs/projects/linkedin-stealth-sourcing/` y un backlog GitHub de Epics e issues
independientes, priorizados y con dependencias y criterios verificables.

Solo lectura local y de producción. Quedan excluidos correcciones, escrituras
de bases de datos, migraciones, reinicios, despliegues, `terraform apply`,
activación/ejecución de workflows y acciones LinkedIn. No publicar secretos ni
datos de leads. Revisar scripts históricos antes de ejecutarlos y descartar los
que creen, limpien o borren datos o produzcan efectos externos.

## Criterios de aceptación

- Reconciliar los tres CT y dependencias, o documentar bloqueos con evidencia.
- Revisar routers, frontend, esquema, scoring, clasificación e importación.
- Inventariar workflows sin ejecutarlos y comparar contratos CRM/workers.
- Documentar integridad, aprobación humana, riesgos y brechas con referencias.
- Definir E2E sintético/mockado sin afirmar ejecuciones no realizadas.
- Crear y verificar Epics/issues sin duplicados, con etiquetas y relaciones.
- Entregar los catorce documentos, matriz de aceptación e índice GitHub.

## Validación

Lecturas y sondas exclusivamente de salud/contrato; pruebas locales no
destructivas cuando aporten evidencia. Validar enlaces, rutas, Mermaid si hay
herramienta, ausencia de secretos, consistencia GitHub y `git diff --check`.
Generar el diff diferencial y cerrar mediante PR sin fusionar.

## Ronda `review-01` — decisiones PO y reconciliación

- **SHA inicial verificado:** `8cd7f5556fa96f8cf24777c9faf18ef4dc96ff98`.
- **PR reutilizado:** #237; base `main` en `f56f64bf01a38dcd7d12c61cdf55ef89dc8df7bc`.
- **Fecha de decisiones PO:** 2026-12-03.
- **Alcance añadido:** registrar PO-DECISION-01…05, cinco ADR, misión y flujo
  TO-BE, reconciliación individual de los 48 issues, dependencias/prioridades,
  revisión independiente del PR y waves de implementación. Sin implementación,
  despliegue, migraciones, activación, outreach ni merge.
- **Criterios:** arquitectura manual-only sin invitaciones/mensajes automáticos;
  Sistenovo activo con provenance Nucleotecnológico; packs retenidos sin aprobar
  precios/claims históricos; RPO 24 h, RTO 4 h, retención 30 días y backup diario;
  QA aislado y release condicionado a evidencia y aceptación PO.
- **Verificación previa:** PR #237 abierto/CLEAN/MERGEABLE, sin protección de rama
  ni checks reportados. Los 48 issues y nueve Epics existen y están abiertos.
  CT637 existe con 3 CPU/3072 MiB/15G, 8.9G libres y runtime QA, pero su uso LSS
  requiere validación específica de aislamiento, capacidad y secretos.

## Resultado y siguiente paso

Auditoría y backlog completados en solo lectura. Se entregan los catorce documentos
y registros de ROADMAP/CURRENT-STATUS. GitHub verifica root #173, ocho Epics
  #174–#181 y 48 issues (incluidos #31/#65 reutilizados), con padres y `blocked_by`
nativos, etiquetas y grafo acíclico: P0=10, P1=32, P2=6, P3=0.

**PR:** [#237](https://github.com/eduardo152030/mailerblend-platform-infra/pull/237).
Commit inicial `4d15bc5e`; el cierre verifica el HEAD final publicado. Validador:
14 documentos, 17 Markdown, 3 diagramas Mermaid estructurales y 0 errores;
`git diff --cached --check` PASS. `mmdc`/`markdownlint` no disponibles. No se
renderizó Mermaid ni se ejecutaron tests E2E: el plan E2E queda propuesto.

No hubo despliegue, escritura de producción, workflow/provider activado, outreach,
migración ni merge. Siguiente: revisión del PR, decisiones PO #190/#225/#231 y una
orden separada que seleccione issues de implementación. Los workflows permanecen
inactivos y la aceptación de producción sigue BLOCKED por los gates documentados.

## Resultado `review-01`

Decisiones PO-01…05 registradas en cinco ADR, DECISIONS/ROADMAP/CURRENT-STATUS y
root/Epics GitHub. Se agregan PRODUCT-REQUIREMENTS con flujo TO-BE de 17 etapas,
BACKLOG-RECONCILIATION, IMPLEMENTATION-WAVES y PR237-INDEPENDENT-REVIEW. El target
es manual-only: n8n no ejecuta LinkedIn outreach, CT620 conserva enrichment y
  #238 retira browser worker; aprobación ≠ envío y USER_REPORTED ≠ verificación.

GitHub re-verificado: 48 originales (10 KEEP, 37 UPDATE, #216 SUPERSEDED pendiente)
más #238/#239/#240. 51 abiertos (P0=10/P1=34/P2=7) y 50 activos requeridos
(P0=10/P1=34/P2=6); #221 baja a P2. Comentarios, padres y dependencias nativas
coinciden; no hay cierres ni ciclos. CT637 queda candidato condicionado a #240.

Quality gates: markdownlint-cli 0.50.1 PASS con excepciones documentadas MD013/
MD060; mmdc 12.2.0 renderiza 4/4 SVG tras corregir errores reales de parseo;
enlaces/rutas/issues/secretos/PII y `git diff --check` PASS. Revisión independiente
documental favorable para merge PO; rama main sin protección/checks, informado.
Ningún test funcional/producción ejecutado. Merge PO y Wave 1 son pasos separados.
