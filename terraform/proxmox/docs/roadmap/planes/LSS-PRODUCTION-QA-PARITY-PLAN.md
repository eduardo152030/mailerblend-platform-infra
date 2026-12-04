# LSS · Recuperación de n8n y paridad funcional en CT637

4 de diciembre de 2026 (Europe/Madrid). Fase 7 del roadmap central,
Wave 4 de LSS. Candidato local IN PROGRESS, aceptación integrada BLOCKED.
Seguimiento [#217][217], [#218][218] y [#219][219]. [PR #295](https://github.com/eduardo152030/mailerblend-platform-infra/pull/295). Rama
`feat/lss-production-qa-parity`, worktree
`/tmp/mailerblend-platform-infra-lss-production-qa-parity`. Base de la
ronda implementation `a657ad06e198aeb6ea2dbc73aa44337cfc54aca9`.

## Línea base y alcance

| Componente | Referencia de producción | QA actual | Diferencia | Acción | Responsable |
| --- | --- | --- | --- | --- | --- |
| n8n | CT619, 11 workflows, 7 archivados, ninguno activo, 0 ejecuciones | CT637, 0 workflows y 0 ejecuciones | MISSING IN QA | Recuperar grafo, adaptar pasos y validar manualmente | Codex |
| CRM UI | CT618, módulo LinkedIn Sourcing con dashboard, pipeline, configuración y detalle | Ruta directa HTTP 200, acceso autenticado pendiente | OWNED BY KIMI | Validar visibilidad y aprobación con el workspace del PR #293 | Kimi y Codex |
| API y PostgreSQL | Servicios activos, importación y lead PATCH históricos | Existen servicio de importación y QA aislado. #199 y Gate E siguen abiertos | BLOCKING FIRST WORKFLOW | Aceptar el PR #289 y verificar la imagen QA que lo incluye antes de conectar persistencia y probar replay | Kimi y Codex |
| Worker y Redis | CT620, Signals Worker, navegador legado y Redis | Signals Worker aislado con proveedor Places sintético | QA IMPROVEMENT | Vincular credencial QA y ejecutar el contrato de enriquecimiento | Codex |
| Packs y base de conocimiento | Contexto de KB por pack y render de plantilla. Scoring histórico por heurísticas | GUARDIAN, MOTOR y FORTALEZA en el fixture. Configuración de negocio y scores aprobados pendientes | BLOCKING FIRST WORKFLOW | Reconciliar #197, #198, #225, #239 y verificar lectura autorizada de KB | Kimi, PO y Codex |
| IA | Los tipos de nodo de los 11 workflows no muestran proveedores de LLM. El histórico usa render de plantilla | Proveedor, modelo y prompt sin evidencia de ejecución | MISSING IN QA | Mantener calificación sin decidir y validar un futuro contrato de IA aprobado | Codex |
| Outreach | Nodos históricos de navegador e invitación automática | Flujo manual de investigación | UNSAFE TO REPLICATE | Conservar únicamente metadatos de procedencia | Codex |
| Acceso | CRM productivo según las referencias del PO | Tres listeners loopback HTTP 200. n8n sin cuenta configurada ni credenciales | BLOCKING FIRST WORKFLOW | Verificar clave SSH del CT, habilitar la cuenta QA aprobada y vincular token sintético del worker | PO y Codex |

La línea base reutiliza el checkpoint del 04/12 de EXECUTIVE-STATUS del
worktree de Wave 1, el [inventario histórico](../../projects/linkedin-stealth-sourcing/WORKFLOW-AUDIT.md)
y una consulta de PostgreSQL con `default_transaction_read_only=on`.
GitHub confirmó abiertos los PR #286, #287, #288, #289, #293 y #294. Se
inspeccionaron contenedores, grafos n8n y listeners con SSH estricto al
PVE. El HTTP 200 de la ruta CRM acredita el servidor y la ruta de entrada.
La identidad productiva sigue el [runbook de CT639](../../runbooks/INFRA-AUTH.md)
y el proyecto QA conserva su identidad sintética bajo la
[regla de CT637](../../runbooks/CT637-SHARED-QA.md).

## Recuperación y candidato local

Los [grafos históricos](../../../services/infra-sistenovo-qa/lss/workflows/ct619-historical-graphs.json)
conservan nombre, ID, estado, versión de cada nodo y conexiones de
`1lbacmAUQ2Hne7Fc` y `4C4d7KFmUd5md3J5`. El resto del inventario
coincide con la auditoría histórica. Las variantes Search & Import
pertenecen al contrato legado. Los otros dos 3 PACKS son duplicados sin
ejecuciones. Health Check y Health Check SIMPLE son auxiliares. EVA
pertenece a otro flujo de Telegram.

El [candidato](../../../services/infra-sistenovo-qa/lss/workflows/commercial-discovery-qa.json)
reutiliza el contexto de búsqueda y el paso Places del histórico con disparo
manual, fixture sintética y worker QA. El pack GUARDIAN de la fixture
identifica el contexto de búsqueda. El candidato conserva el hash y la
procedencia del resultado, deja la calificación pendiente y falla ante
errores HTTP o una respuesta incompatible. El candidato todavía no tiene
ID en QA. El contrato de importación, la persistencia, la recomendación y
el borrador comercial siguen pendientes.

## Operación y aceptación pendiente

- Los listeners en CT637 responden en `127.0.0.1:15679/n8n/` (n8n),
  `127.0.0.1:18097/linkedin-sourcing` (CRM) y `127.0.0.1:18098/` (Mailpit).
  El acceso directo desde este cliente fue rechazado por falta de una clave
  conocida de CT637. Tras verificar y registrar la clave con el propietario,
  usar el acceso administrativo aprobado y reenviar esos tres puertos
  locales a sus homólogos loopback del CT mediante SSH estricto.
- Abrir n8n con la cuenta QA aprobada una vez configurada. Importar el
  candidato en una ventana coordinada. En **Enrich with Places**, vincular
  una credencial Header Auth dedicada con cabecera `X-Enrichment-Token`
  y el token sintético aprobado del worker. Mantener el flujo inactivo
  y pulsar **Execute workflow**. Inspeccionar **Prepare Review Evidence**
  para la fixture `synthetic-guardian`.
- Tras integrar los contratos pendientes, usar los escenarios de la
  [matriz de aceptación LSS](../../projects/linkedin-stealth-sourcing/PRODUCTION-ACCEPTANCE-MATRIX.md)
  para registrar ID de ejecución, lead persistido y visible, replay
  idempotente, fallos de worker e IA, revisión humana y cero outreach.
  Coordinar la ventana con Wave 1, usar el lock aplicable y comparar el
  estado de Sistenovo QA y monitorización antes y después.
- Mailpit permanece como destino de pruebas SMTP de CT637 según el
  [contrato CT632](../../runbooks/INFRA-MAIL.md). El candidato no usa SMTP.

[217]: https://github.com/eduardo152030/mailerblend-platform-infra/issues/217
[218]: https://github.com/eduardo152030/mailerblend-platform-infra/issues/218
[219]: https://github.com/eduardo152030/mailerblend-platform-infra/issues/219
