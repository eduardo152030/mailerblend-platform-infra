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
