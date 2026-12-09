## Fase 7 · Agent Memory y Continuity · Phase 1A BLOCKED / infra candidata aprobada

5 de diciembre de 2026 (Europe/Madrid). [Épica #309](https://github.com/eduardo152030/mailerblend-platform-infra/issues/309).
PoC aislada de ai-memory 3.7.2 con Codex real. Memoria entre sesiones,
aislamiento, replay y persistencia de proceso demostrados en laboratorio.
Kimi 2.9.0 autenticado en perfil aislado. T04/T05/T15 PASS en el reintento.
T06-P sigue bloqueado. T12-B/C aceptados como viabilidad, con FAIL histórico. La variante con inferencia
en la Mac responde a generación breve y queda bloqueada por timeout en
la primera búsqueda con las CLI. El modelo se selecciona con
`LOCAL_LLM_MODEL`.
[Plan](planes/AGENT-MEMORY-PHASE1A-PLAN-v.md) ·
[informe y evidencia](planes/AGENT-MEMORY-PHASE1A-EXECUTION-2.md).

**Reconciliación 9 de diciembre de 2026.** Rama `test/agent-memory-phase1a`
actualizada a `origin/main`. Verificación de ai-memory **v3.7.4**
(release `6f5757cac1ca50b46481ae781d9f846d12a6607e`, 2026-12-07): no
existe una operación `workstream.checkpoint` o equivalente publicado en
las rutas gestionadas; las únicas operaciones de cierre de run son
`/workstream/runs/{run_id}/finish` y `/workstream/runs/{run_id}/recover/finish`.
`complete=false` admite eventos incrementales, pero el evento de
`checkpoint` del ledger sigue vinculado a la finalización del run.
Por tanto T06-P (checkpoint portable mientras el run y el lease siguen
activos) permanece **bloqueado por una capacidad upstream**.

El Product Owner aprobó el 9 de diciembre de 2026 la línea base de
infraestructura: CT640, IP `192.168.1.76/24`, 2 vCPU, 2048 MiB RAM,
10 GiB disco, Debian 12 sin privilegios, ai-memory v3.7.4 verificado
por SHA-256, persistencia Markdown/Git/SQLite, autenticación nativa por
agente, sin LLM/ embeddings ni PostgreSQL. La implementación IaC avanza
en la rama `feat/infra-agent-memory` y worktree
`/home/jainer/work/mailerblend-platform-infra-infra-agent-memory`.
Phase 1B sigue **NO-GO** hasta satisfacer sus puertas originales,
incluido T06-P. El diseño del checkpoint activo se rastrea en #311.

## Fase 7.4 · SSH Operator Access Gate · IN PROGRESS

4 de diciembre de 2026 (Europe/Madrid). [Issue #301](https://github.com/eduardo152030/mailerblend-platform-infra/issues/301)
· [PR #302](https://github.com/eduardo152030/mailerblend-platform-infra/pull/302)
· [runbook canónico](../runbooks/NEW-LXC-PROVISIONING.md). Rama `feat/lxc-operator-ssh`, worktree
`/tmp/mailerblend-lxc-operator-ssh`, base de la ronda
`8d926ea11d8ee32b97e308f23e7ee19f587e604a`.

Implementación local revisable con auditoría SSH de solo lectura y activación
condicionada al recibo de la estación designada. 86 pruebas PASS, una omitida
por falta de binarios PostgreSQL 16 desechables. Ambos planes mock dieron
1 alta, 0 cambios y 0 destrucciones. Sin conexiones a PVE, cambios de
producción ni cambios en el SSH real del propietario. D063 conserva su cierre
histórico. Outline pendiente de credencial de alcance acotado y revisión del
procedimiento. Próximo paso: revisión independiente y autorización separada
para un alta de ensayo y su aceptación desde la estación designada.

5 de diciembre de 2026 (Europe/Madrid), ronda `review-01` sobre
`4e0595a5d3a2193336ff29bb5c40a5f6953a014e`.
[Revisión independiente](https://github.com/eduardo152030/mailerblend-platform-infra/pull/302#pullrequestreview-6198031313).
Correcciones locales para revocar intentos obsoletos, verificar los pins
persistentes del alias y reutilizar la interfaz de gestión de `net0`.
89 pruebas PASS y una omitida por falta de binarios desechables PostgreSQL 16.
Dos planes mock PASS, ambos 1 alta, 0 cambios y 0 destrucciones. Sin acceso a PVE,
apply, cambios de CT ni escrituras en el SSH real. El issue permanece abierto
hasta el ensayo autorizado desde la estación, la auditoría viva y la aceptación
documental en Outline. Retirar la copia de entrada no versionada tras la
aceptación. Próximo paso: revisión independiente del nuevo SHA.

5 de diciembre de 2026 (Europe/Madrid), ronda `review-02` sobre
`b6bde169a03d6fee88194ff9bcc31440b210d6a8`.
[Segunda revisión independiente](https://github.com/eduardo152030/mailerblend-platform-infra/pull/302#pullrequestreview-6198146091).
El activador de CT610 exige una respuesta de la sesión SSH en curso y coteja
los targets del CT y la regla con los candidatos del intento vigente.
92 pruebas locales PASS y una omitida por falta de binarios PostgreSQL 16
desechables. Regresiones de recibo revocado, replay, Blackbox, regla y rollback
PASS. La prueba de sesión usó un proceso local. Sin acceso a CT610/PVE,
apply ni cambios de SSH. Siguiente paso: revisión independiente del nuevo SHA.
El issue #301 sigue abierto para la aceptación operativa.


## Fase 7 · LSS · recuperación n8n IN PROGRESS

5 de diciembre de 2026 (Europe/Madrid). #287, #303, #288, #289, #307, #294 y #304 integrados.
Migración 30 y CRM `4ccfe1d7` desplegados en CT637. Primer E2E real
n8n→CRM PASS: execution 8, replay con el mismo lead/batch, Gemma real y
lead visible en Chromium. #308 corregido y ensayado en PostgreSQL desechable;
pendiente revisión independiente. #306 conserva activación autónoma HOLD.
[Estado y evidencias](planes/LSS-N8N-CRM-173.md).

5 de diciembre de 2026 (Europe/Madrid). Persistencia n8n preparada contra
mock desechable. Contrato, replay, duplicado y errores verificados localmente.
E2E pendiente de #289 revisado y desplegado. La carga autónoma CT630 queda
pendiente de autorización. [Ronda #173](planes/LSS-N8N-CRM-173.md).

4 de diciembre de 2026 (Europe/Madrid). HTTPS privado activo para LSS
en CT637 y CT109, Route 53 INSYNC. n8n abre autenticado en Chromium.
Ejecución manual 4 PASS con Gemma real, 40,641 s de inferencia y cero
acciones externas nuevas. Ventana cerrada tras drenar el socket.
CRM HTTPS con login GoTrue y Leads 200, Dashboard y Knowledge Base 500.
#295–#298 integrados. Siguiente paso: persistencia y replay tras corregir
los hallazgos de #286 y #289 entregados a Kimi.
Acceso final: cuenta propietaria compartida de QA en n8n y cuenta
personal editora en CRM; credenciales entregadas fuera de Git.
[Evidencia del transporte y handoff](planes/LSS-CT630-TRANSPORT-PLAN.md).

5 de diciembre de 2026 (Europe/Madrid). El propietario autorizó la
preparación y prueba aislada del piloto de inferencia bajo demanda.
El candidato conserva el transporte cifrado, añade el supervisor CT630
y el broker PVE de perfil fijo, con reserva persistente y reversión.
La activación requiere SHA revisado, autorización final y evidencia de
exclusión de cargas competidoras. El candidato CRM real fue instalado y validado
en execution 8; el workflow permanece inactivo y la ventana se cerró tras drenar.
[Plan de piloto](../../services/infra-sistenovo-qa/lss/inference/transport/on-demand/README.md).

La primera demostración n8n–CRM terminó PASS con replay y lead/batch reales.
#289 y #307 se integraron tras revisión y autorización exactas. #306 conserva
wake con preservación de propiedad; su activación sigue HOLD hasta cobertura
demostrable del consumidor directo CT631 y del resto del ingreso de modelos.

El listener candidato integra cola persistente y despacho asíncrono WAIT, pero
la frontera de ingreso compartido, la admisión conjunta y el cierre de bypass
siguen pendientes de pruebas y autorización antes de cualquier activación.


## Fase 7 · #278 CPU CT637 · corrección local; apply BLOCKED

4 de diciembre de 2026 (Europe/Madrid). Profile B dejó 4 vCPU/6 GiB, pero el
bundle CPU conservó 3 vCPU/3 GiB; tras el reinicio del 03/12 21:23 UTC, el guard
del helper rechaza la identidad de capacidad y congela el textfile. Node Exporter,
cgroup v2, timer y permisos están operativos; Prometheus y Alertmanager confirman
`LxcCpuCollectorInvalid` FIRING. Se versionan los artefactos renderizados desde
inventario, sincronización condicional, backup/rollback y pruebas. Sin cambios de
targets, reglas, aplicaciones ni datos. [Issue #278](https://github.com/eduardo152030/mailerblend-platform-infra/issues/278)
y [plan](planes/CT637-MONITORING-PLAN.md). [PR #279](https://github.com/eduardo152030/mailerblend-platform-infra/pull/279)
abierto; siguiente: revisión independiente y aceptación exacta del SHA antes de
aplicar; RESOLVED/Grafana/estabilidad aún no verificados en producción.


## Fase 7 · Output local reasoning-content · PROPUESTA

4 de diciembre de 2026 (Europe/Madrid). [PR #272](https://github.com/eduardo152030/mailerblend-platform-infra/pull/272)
amplía `terraform/proxmox/.gitignore` para ignorar todo `reasoning-content/`,
conservando evidencias y worktrees. Patrones anidados, ausencia de archivos
rastreados y documentación normal no ignorada: PASS. [Plan](planes/REASONING-CONTENT-GITIGNORE.md).
Siguiente: revisión independiente antes de integrar. Sin cambios de runtime.


## Fase 7 · CT637 Official Shared QA Environment · PROPUESTA

4 de diciembre de 2026 (Europe/Madrid). El propietario autorizó preparar la
oficialización de CT637 como entorno QA compartido y el
[runbook único](../runbooks/CT637-SHARED-QA.md). La lectura estricta verificó
Sistenovo, LSS integrado, rehearsal y monitorización activos; no acredita por sí
sola aceptación funcional. [Plan](planes/CT637-SHARED-QA-OFFICIALIZATION.md).
[PR #269](https://github.com/eduardo152030/mailerblend-platform-infra/pull/269).
Siguiente paso: revisión independiente y aceptación exacta del SHA
final antes de integrar. Sin cambios de runtime, AWS, CT637 ni Wave 3.


## Reglas AWS y QA CT637 — cambio documental

02/12/2026 (Europe/Madrid), Fase 7. Reglas 12 y 13 incorporadas junto a sus
referencias en `AGENTS.md`. Validación limitada a enlaces, contenido y diff;
sin operaciones en AWS, cambios en CT637 ni pruebas de aceptación, por tratarse
de documentación. [Plan](planes/CLINE-AWS-CT637-RULES-PLAN.md).


## sGTM Sistenovo — loader propio y sonda DONE

01/12/2026. El PR web #6 se publicó mediante Amplify #85. Blackbox exige
HTTP 200 en la ruta exacta del loader. CT638 tiene cinco targets UP,
tres sondas y datasource Grafana verificado.
[Plan](planes/CT638-MONITORING-PLAN.md).


## CT637 — Topología Sistenovo QA publicada en Outline

03/12/2026 (Europe/Madrid), Fase 7. Documento en Sistenovo con Draw.io
reabierto tras recarga, PNG y fuente PlantUML verificados. Incluye la
referencia protegida de Basic Auth del runner Chromium. Revisión 9: propósito,
equivalencia funcional y casos de uso antes de la topología. Siguiente paso:
revisión del propietario. [Plan y evidencia](planes/CT637-KNOWLEDGE-TOPOLOGY-PLAN.md).


## LinkedIn Stealth Sourcing Wave 2 — CT637 QA preparación local; despliegue BLOCKED

03/12/2026 (Europe/Madrid). Lectura estricta sobre PVE/CT637 y Prometheus confirma
el estado desplegado Sistenovo: 10 contenedores QA + cAdvisor, PostgreSQL 16.16,
atribución/offline y volumen `sistenovo-crm-qa_qa_postgres` conservados. CPU/RAM/
swap/disco coinciden con inventario; hay 8,9 GiB libres. La ventana Prometheus
disponible es de 48 puntos horarios: máximo 0,0823 cores, ~567 MiB RAM y ~12 MiB
swap. Backups manuales locales existen, pero no schedule/off-host/restore actual.

**CT637 QUALIFIED SUBJECT TO RESOURCE EXPANSION.** Profile B 4 vCPU/6 GiB/2 GiB
swap/30 GiB es la recomendación mínima, no un cambio aprobado. Faltan aislamiento
IPv4/IPv6/DOCKER-USER, builds/SBOM #192, backup/restore y aceptación Wave 1/Sistenovo.
#245 ya tiene endpoint candidate con mocks locales, pendiente de revisión/integración.

La rama `feat/lss-wave2-ct637-qa` añade preservación, lifecycle guardado, mocks,
observabilidad y runbooks; 16 tests locales PASS, sin Docker Engine local. El plan
Profile B tiene plan reconciliado 0 add/1 in-place change/0 destroy con el state
autoritativo y tags preservados; apply/resize siguen no autorizados. Disco usa receta
guardada separada, nunca shrink.
#253 resuelve la fixture #246 localmente; integración temporal #244+#246: 60 passed,
0 skipped. No se ejecutó apply, resize, despliegue, migración, reinicio, cambio de
CT109/CT610 ni actividad externa. #192/#240 abiertos;
[PR #252](https://github.com/eduardo152030/mailerblend-platform-infra/pull/252)
publicado para revisión, sin merge ni despliegue.
[Plan](planes/LSS-WAVE2-CT637-QA.md) ·
[arquitectura](../projects/linkedin-stealth-sourcing/LSS-QA-ARCHITECTURE.md).


## Fase 7 · Infra-auth #184 — IN PROGRESS

3 de diciembre de 2026 (Europe/Madrid). [ADR aprobada y hallazgos](planes/INFRA-AUTH-ADR-PROPOSAL.md).
Catálogo vivo sin dependencias SQL cruzadas detectadas en los controles
ejecutados. La arquitectura está aprobada. La continuidad requiere el
ensayo sintético autorizado tras el cierre de #184. Siguiente paso: #186,
restauración aislada; aprovisionamiento permanente pendiente.

## Fase 7 · Auditoría crm-auth e infra-auth — diagnóstico DONE, implementación TODO

3 de diciembre de 2026 (Europe/Madrid). Producción confirma GoTrue en CT618
con PostgreSQL local y Dex independiente para Outline en CT633. El
[diagnóstico](planes/INFRA-AUTH-EXTRACTION-AUDIT.md) recoge evidencia de solo lectura,
dependencias y riesgos de continuidad. La dirección arquitectónica está
aprobada. La ejecución productiva queda pendiente de autorización. Siguiente paso: ADR de alcance, comprobación
del esquema auth y restauración en aislamiento.
[PR #182](https://github.com/eduardo152030/mailerblend-platform-infra/pull/182) · [Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183) · [ADR #184](https://github.com/eduardo152030/mailerblend-platform-infra/issues/184).

## LinkedIn Stealth Sourcing — Wave 1 listo para revisión local

03/12/2026. Wave 0 DONE: main `06e45713a02c3f1d6829035c815de213809bf7dc`.
CRM integrity local: import sin falsos INVITE, reconciliación evidence-preserving,
estados separados, aprobaciones autenticadas/atomicas y ledger USER_REPORTED/
UNVERIFIED append-only. 13/13 tests sintéticos socket-only PASS, incluida fixture 67,
controles legítimos/ambiguos, concurrencia, rollback guard e interrupción. Sin despliegue.

CT620 security local en rama independiente: enrichment token fail-closed, health
mínimo, browser Compose default-off y policy checker; 7/7 tests PASS. Namespace nft
INPUT/FORWARD/idempotencia/rollback PASS; Docker NAT/IPv6 runtime BLOCKED. #230/#231
y CRM issues quedan abiertos; regla 06 exige revisión independiente separada y high-risk PO.
QA y aceptación. #216 OPEN; governance #243 OPEN. PRs #244/#245 en revisión local.
Producción sin cambios/BLOCKED.


## LinkedIn Stealth Sourcing — target manual-only aprobado; release BLOCKED

03/12/2026. Decisiones PO-01…05 registradas en cinco ADR. AS-IS sin cambios:
CT620 conserva enrichment autorizado y linkedin-worker se retira en #238; n8n se
limita a research/enrichment/qualification/drafts/reminders, sin LinkedIn browser,
invitaciones, mensajes ni retries externos. Aprobación = AWAITING_MANUAL_ACTION;
reporte humano = USER_REPORTED/UNVERIFIED. CT637 es candidato QA condicionado a
#240, no autorización de provisión/reuso. Backup objetivo: diario, RPO24/RTO4,
retención 30 días y restauración cronometrada.

GitHub verificado: 51 issues abiertos, 50 activos más #216 SUPERSEDED pendiente;
P0=10/P1=34/P2=7 (activos P2=6), padres/dependencias/comentarios sin errores y
sin cierres/ciclos. [PR #237](https://github.com/eduardo152030/mailerblend-platform-infra/pull/237)
continúa como entrega documental. Siguiente: quality gates, revisión independiente
y merge PO; no implementación, despliegue, activación ni outreach ejecutados.


## LinkedIn Stealth Sourcing — auditoría y backlog DONE local; release BLOCKED

03/12/2026 (Europe/Madrid). Snapshot auditado `c0a2f46d`; rama documental basada
en `f56f64bf`. Tres CT y dependencias inventariados sin escrituras. Estado real:
67 leads NEW/67 falsos intentos de invitación completada, cero timestamps de
invitación y cero aprobaciones/conversaciones/outcomes; 11 workflows n8n inactivos
y cero ejecuciones; workers saludables solo a nivel proceso. Scoring, clasificación,
aprobación, autenticación de workers, presupuestos, recuperación, Cal.com y
conversión a oportunidades conservan brechas verificadas.

GitHub verificado: root #173; Epics #174–#181; 48 issues independientes con
etiquetas, padres y `blocked_by` nativos (P0 10, P1 32, P2 6, P3 0). Se reutilizan
#31/#65 sin cerrar historia. [Índice y grafo](../projects/linkedin-stealth-sourcing/GITHUB-BACKLOG.md).
[Plan](planes/LINKEDIN-STEALTH-SOURCING-AUDIT.md) ·
[PR #237](https://github.com/eduardo152030/mailerblend-platform-infra/pull/237).
Siguiente: revisión del PR documental,
decisiones PO #190/#225/#231 y revisión de implementación. No se autoriza ni
declara despliegue, activación, outreach, merge o aceptación de producción.


## CT101 — Migración de Docmost a Outline — DONE

03/12/2026 (Europe/Madrid). Cierre editorial y visual de la Fase 7 con 92
páginas conservadas y verificadas en Chromium, nueve índices en diez
colecciones privadas, 27 relaciones de jerarquía y seis PNG verificados por
SHA-256. Los 26 bloques del inventario gráfico corresponden a 21 Draw.io,
cuatro PlantUML y un bloque vacío conservado. Se eliminaron exclusivamente
los dos borradores vacíos autorizados. CT101 sigue en servicio.
[Plan y evidencia](planes/CT101-DOCMOST-OUTLINE-MIGRATION.md) ·
[PR #172](https://github.com/eduardo152030/mailerblend-platform-infra/pull/172).

## CT633–635 · Rendimiento — piloto gzip CT634 DONE técnico

03/12/2026 (Europe/Madrid), Fase 7. Baseline autenticada sin escrituras:
documento Outline mediano 873 ms/LCP 964 ms, sin motivo para escalar CT633;
CT635 render 26 ms. Recreación autorizada solo de `infra-diagrams-gateway-1`:
`nginx -t`, salud y gzip PASS. Bundle externo 2,88 MB (−74,1%), segunda
aplicación `Sin cambios Nginx`; Draw.io wall −38,7% y LCP −17,3% en tres
muestras, no test de carga. `files.create` 200 y ambas figuras editables tras
recarga. PlantUML `unchanged`, revisión 18, PNG/fuente válidos; línea SHA256
restaurada tras edición nativa conservando el exterior. Draw.io y cAdvisor
permanecen `Up 12 days`; no hay otros cambios, probes, recursos ni Terraform.
[Plan](planes/CT633-635-KNOWLEDGE-PERFORMANCE-PLAN.md) ·
[runbook](../runbooks/KNOWLEDGE-PLATFORM-PERFORMANCE.md) ·
[evidencia](evidence/2026-12-03-knowledge-gzip-result.json).
Siguiente: autorización separada para instrumentación CT633/probes.


## Fase 7 · Plataforma de conocimiento — Regla 16 DONE

4 de diciembre de 2026, 16:23:25 (Europe/Madrid). La [regla 16](../../.clinerules/16-centralized-knowledge-documentation.md)
quedó integrada en `main` y verificada desde `AGENTS.md`. El propietario
aceptó los riesgos residuales y las condiciones de adopción tras la
[revisión independiente reforzada](https://github.com/eduardo152030/mailerblend-platform-infra/pull/291#issuecomment-7415717623)
del SHA `bcda59c17954167c57d236fb72534a93f8b4cf67`.
[PR #291](https://github.com/eduardo152030/mailerblend-platform-infra/pull/291) ·
[squash `a657ad06`](https://github.com/eduardo152030/mailerblend-platform-infra/commit/a657ad06e198aeb6ea2dbc73aa44337cfc54aca9) ·
[issue #290 cerrado](https://github.com/eduardo152030/mailerblend-platform-infra/issues/290).
El alcance fue documental en Git y GitHub. Próximo paso: aplicar la regla
en los encargos documentales que correspondan, según su autorización.

## Sistenovo · L4 despliegue comercial DONE · activación pendiente

## Plataforma de conocimiento — E2E de Outline, Draw.io y PlantUML DONE técnico

02/12/2026 (Europe/Madrid), Fase 7. Documento sintético único en Welcome,
UUID `14b33e83-3218-402a-bad1-4d298264e459`, conservado para revisión.
Login Dex `/home`, popup Draw.io autoalojado, rectángulo y elipse tras recarga
y reapertura, SVG/PNG por CT635 y lectura de PNG/fuente: PASS. Publicaciones
repetidas sin cambio de revisión ni adjuntos; revisión final 15. Los ocho nodos
vacíos dejados por sondas se retiraron conservando el exterior y el Draw.io real.
Sin cambios de permisos, infraestructura, otras páginas ni issues #94–97.
[Plan](planes/CT633-635-KNOWLEDGE-PLATFORM-PLAN.md) ·
[evidencia](evidence/2026-12-02-knowledge-e2e-result.json) ·
[Content Agent](../runbooks/knowledge-platform/CONTENT-AGENT.md).
La guía define 31 preguntas previas, taxonomía por proyectos, decisiones por
dominio y el flujo híbrido API para contenido/PlantUML y navegador para Draw.io.
03/12/2026, review-02. El subcomando `prepare` usa la API con la clave del agente.
Creación, reutilización del UUID, patch y diagnóstico HTTP verificados con REST
simulado. Siguiente: revisión del propietario; #94–97 permanecen diferidos.


## Sistenovo · L4 release IN PROGRESS

03/12/2026. Reconciliación #167 ejecutada y validada. CloudFormation y el candidato CDK sintetizado coinciden con el ZIP productivo y el Gateway existente. Se conservaron las 32 identidades, los permisos, y prod dds51n. [Evidencia](planes/SISTENOVO-L4-RELEASE.md#reconciliación-cloudformation-167).

03/12/2026. Captación comercial productiva verificada con POST real y replay idempotente. Gateway prod incorpora bootstrap, receipt y withdraw; Lambda mantiene esas operaciones apagadas. Candidato de consentimiento v2 en revisión, con decisiones separadas para analítica y medición publicitaria. La activación espera la aprobación y publicación del aviso, la verificación de destinatarios y transferencias, y una nueva decisión aplicable. CSV manual espera además los cuatro objetivos publicitarios. [Runbook y evidencias](planes/SISTENOVO-L4-RELEASE.md). Fase 4b sigue en el [backlog #163](https://github.com/eduardo152030/mailerblend-platform-infra/issues/163).

## Sistenovo · Atribución y conversiones offline V1

02/12/2026 (Europe/Madrid). Fase 0 aceptada en #158. Web y Lambda conservan
borradores y gates. Fase 3 CRM IN PROGRESS, con candidato y evidencia
aislada para revisión independiente. El lint global conserva fallos base.
Autoridad anónima, roles efectivos e integración verificados en CT637 QA.
Fase 4a DONE en CT637 QA. R01–R04 corregidos, revisión independiente favorable y CSV sintéticos validados por LAN con GoTrue. Release productivo, Amplify y R6 siguen su propio seguimiento. [Aceptación QA de Fase 4a](planes/SISTENOVO-PHASE-4A.md#aceptación-qa-ct637--02122026).
[Plan](planes/SISTENOVO-CRM-ATTRIBUTION-PLAN.md). [Revisión 01 y handoff](planes/SISTENOVO-CRM-INTEGRATION-V1.md).

Fase 3I con aceptación funcional local 40/40 PASS. E2E-09 productor
QA, E2E-24 mutación SQL sintética y E2E-38 PITR/ledger quedaron verificados.
La coordinación sigue BLOCKED para publicación Web (INT-G35) y el merge
sigue pendiente de coordinación de las ramas de lint. Producción y Fase 4b
siguen sin ejecutar.
En el preflight histórico, L3-A quedó BLOCKED antes de B1. Entonces faltaban
revisión Web exacta, aislamiento completo, rutas/grants, artefactos, backup
y rollback verificables. QUALITY-02 deja #160 en 0 errores/12 avisos.
[Preflight CT637](planes/CT637-L3-PREFLIGHT.md).
[Plan de Fase 3I](planes/SISTENOVO-PHASE-3I.md).

02/12/2026. L3-EXEC y ROLLBACK-02 aprobados por Product Owner. CT637 ejecutó B1 y B2, y reabrió el ingreso privado en B3. B3 PASS por Chromium autenticado desde LAN. Aceptación integrada L3 y Fase 3I funcional DONE. [Ejecución L3](planes/CT637-L3-P-CANDIDATE.md#cierre-l3-b3-desde-lan).


## CT637 — Monitorización Sistenovo QA DONE

01/12/2026 (Europe/Madrid). Node y cAdvisor UP en Prometheus. Fleet y Details
verificados desde el datasource Grafana, 3 cores, 3 GiB y 11 series de
contenedor. Se recuperaron los diez contenedores QA tras un reinicio de
Docker durante la instalación. Instalador corregido y repetición sin
reinicios, HTTP QA 200. Plantilla de alta exige verificación Prometheus y
Grafana. [Plan, evidencia y rollback](planes/CT637-MONITORING-PLAN.md).

## sGTM Sistenovo — infraestructura validada, snippet web DONE

01/12/2026 (Europe/Madrid). CT638 y CT109 verificados con GET 200, HTTP 301,
TLS e IP original. El [PR web #5](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/pull/5)
se integró por autorización del propietario y Amplify #84 publicó el commit
1019d3f4. Producción sirve GTM-PCTN89RW en portada y contacto. Chromium confirmó
los tres eventos del formulario mediante un POST interceptado. La prueba
no observó peticiones a sGTM; transporte y recepción GA4 siguen pendientes.
[Plan y PR IaC](SISTENOVO-SGTM-DEPLOY.md).

Logging sGTM v2 DONE. Instalado en CT109 tras OK, con backup, nginx -t y
reload. Los tres healthchecks devolvieron 200; la sonda pública G-TEST quedó
registrada en formato anonimizado. Rotación diaria, 14 copias.
Siguiente: observar tráfico de medición real. [Evidencia](SISTENOVO-SGTM-DEPLOY.md).

Monitorización CT638: dos sondas Blackbox UP (HTTP 200), Node y cAdvisor UP.
Inventario y datasource verificados desde Grafana. Prometheus conservó sus
targets previos y la segunda aplicación no recargó.
[Plan y rollback](planes/CT638-MONITORING-PLAN.md).

## CT636 — EVA UI junto a CT622 — IN PROGRESS

26/11/2026 (Europe/Madrid). UI desplegada detrás de CT109 con TLS válido.
CT636 sirve el bundle verificado y CT622 una API web aislada con GoTrue.
Raíz, /contenido y salud HTTP 200, API anónima HTTP 401 y login sintético
rechazado por GoTrue. Focalboard de servidor leyó ambos tableros. Segunda
aplicación idempotente. Siguen activos los procesos previos de CT622.
Lista para la primera prueba de login del propietario. Quedan aceptación
de navegador, adjuntos, rotación de acceso legado y alta SMTP.
[Plan](planes/CT636-EVA-UI-PLAN.md).

## Fase 7 — Flujo de issues y seguimiento de Outline

21/11/2026 Europe/Madrid. Nueva regla para publicar y verificar issues.
Pendientes diferidos por el propietario: [Inicio y plantilla #94](https://github.com/eduardo152030/mailerblend-platform-infra/issues/94),
[piloto CT618 #95](https://github.com/eduardo152030/mailerblend-platform-infra/issues/95),
[recuperación integral #96](https://github.com/eduardo152030/mailerblend-platform-infra/issues/96)
y [SMTP #97](https://github.com/eduardo152030/mailerblend-platform-infra/issues/97).
Siguiente paso: revisar la regla y ejecutar los issues cuando se retomen.
[Plan](planes/CLINE-ISSUE-WORKFLOW-PLAN.md).

## CT618 — Monitorización del CRM activo — DONE técnico

21/11/2026 (Europe/Madrid). Retirada de Budibase de la disponibilidad
esperada. Prometheus y Alertmanager sin alerta CT618 tras publicar. CRM UI,
API y GoTrue tienen sondas HTTP; UI, API y PostgreSQL tienen healthcheck
Docker; el worker de notificaciones tiene presencia de cgroup fresca.
Siete señales UP y cinco componentes activos visibles en Grafana. Segunda
aplicación sin cambios. Los contenedores de CT618 conservan sus IDs.
Siguiente paso de Fase 7: continuar con las integraciones pendientes.
[Plan](planes/CT618-CRM-MONITORING-PLAN.md).

## CT634 — HTTPS e integración Draw.io — DONE técnico

21/11/2026 (Europe/Madrid). Route 53 y resolver LAN confirmados. CT109
certifica el hostname; upstream CT634 TLS, restrictivo a CT109. Outline
guarda y vuelve a editar mediante su integración nativa. Se añadió una
segunda figura y ambas se recuperaron al reiniciar Draw.io. Sonda UP.
Siguiente paso de Fase 7: SMTP con verificación de certificado.
[Plan](planes/CT634-DRAWIO-HTTPS-PLAN.md).

## CT633–635 — Operación para agentes — IN PROGRESS

21/11/2026 (Europe/Madrid). Outline Community sigue operativo en HTTPS privado.
Publicación PlantUML por bloque con revisión, protección de contenido humano,
idempotencia y conflicto 409 verificados. MCP `tools/list` enumerado con una
clave de lectura. Seis colecciones de proyecto en el workspace. Sondas de
aplicación de los tres CT presentes en Prometheus, alerta cargada.
Copias lógicas cifradas externas programadas con cron y retención de 30 días.
Outline ya usa el origen existente en CT109. Siguiente paso: resolver el
nombre y probar Draw.io desde un navegador con HTTPS. SMTP requiere
transporte con verificación de certificado. Aceptación final pendiente.
[Plan](planes/CT633-635-KNOWLEDGE-PLATFORM-PLAN.md).

## CT632–635 — Visibilidad de observabilidad — DONE técnico

21/11/2026 (Europe/Madrid). Prometheus 4/4 Node Exporter y 3/3 cAdvisor
UP con CPU cgroup válida para los cuatro CT. CT632 nativo con cAdvisor
N/A. Verificación en Grafana Fleet y navegación a Details para los
cuatro. Promtool, respaldo de catálogos y reaplicación sin recarga PASS.
Siguiente paso de la plataforma: completar las integraciones de
aplicación pendientes.
[Plan](planes/CT632-635-MONITORING-PLAN.md).

## CT633 — Entrada de Outline por /login y /home — DONE técnico

21/11/2026 (Europe/Madrid). CT109 deja pasar el Home nativo y normaliza
solo el salto a colección del callback OIDC. Chromium confirmó sesiones
limpias de administrador y miembro, callback a /home y acceso directo a
Operations & Runbooks. Home visible en 1,84 s y 1,74 s desde enviar las
credenciales. Sin reinicio de Outline. Siguiente paso: SMTP verificable.
[Plan](planes/CT633-OUTLINE-LOGIN-HOME-PLAN.md).

## CT633 — Corte HTTPS de Outline en CT109 — DONE técnico

21/11/2026 (Europe/Madrid). El vhost `infra-doc.mailerblend.com` sirve
Outline y Dex. /home lleva a la raíz. TLS, health, login de administrador
y agente y el workspace existente comprobados. El tráfico se limita a la
LAN. Docmost sigue RUNNING. Siguiente paso: origen HTTPS para Draw.io,
prueba de edición desde Outline y SMTP verificable.
[Plan](planes/CT633-OUTLINE-EDGE-CUTOVER.md).

## CT633–635 — Plataforma interna de conocimiento y diagramas — alta DONE, integración IN PROGRESS

21/11/2026 (Europe/Madrid). Alta Terraform y SSH DONE. CT633 ejecuta Outline
Community con PostgreSQL, Redis, Dex y gateway HTTPS en loopback. PASS de
login administrador y agente, REST de lectura/escritura/búsqueda, inicio MCP
con clave de lectura y publicación PlantUML PNG + fuente sobre el mismo UUID.
Adjuntos recuperados después de reiniciar. Segunda aplicación sin reinicios
ni recreaciones. Dump PostgreSQL verificado y restaurado en contenedor aislado.

Draw.io responde en CT634 y falta probar guardado/edición desde Outline.
Siguiente paso: nombres DNS y TLS definitivos, acceso al editor desde
el navegador y pruebas de ida y vuelta. Quedan SMTP, monitorización y
cobertura de backup integral de adjuntos y secretos.
[Plan](planes/CT633-635-KNOWLEDGE-PLATFORM-PLAN.md).

## LXC-NOTES-TAGS — IN PROGRESS

19/11/2026 Europe/Madrid, Fase 7. El workflow completo sincroniza
automáticamente cualquier VMID declarado, con un plan guardado y
validado para la clave de su YAML. Un VMID ausente bloquea el flujo. El encargo
«solo documentación» conserva el cierre local. La etiqueta IP de CT611
está declarada. Conflicto con la actualización de las reglas de Cline
resuelto. Pendientes revisión y prueba en una sesión nueva de Cline.
[Plan](planes/LXC-NOTES-TAGS.md).

## CLINE-VERIFICACIÓN — límite de verificaciones IN PROGRESS

19/11/2026 Europe/Madrid, Fase 7. Tras el bucle de cierre de CT611, se
acota a dos la comprobación del mismo criterio sobre el mismo estado y
se cierra el criterio al obtener evidencia concluyente. Cambio documental
autorizado y preparado localmente. Pendientes revisión y prueba en una
sesión nueva de Cline.
[Plan y evidencia](planes/CLINE-LIMITE-VERIFICACIONES.md).

## CLINE-GIT — trazabilidad por tarea IN PROGRESS

19/11/2026 Europe/Madrid, Fase 7. Reglas actualizadas en el worktree dedicado.
La regla 03 exige plan o issue, comprobación previa de ruta y rama y enlace
recíproco con el PR. Las diez reglas se numeran del 01 al 10. Numeración,
referencias y diff verificados. El cierre exige URL y SHA verificados del
PR del worktree y el diff diferencial local de la ronda según la regla 10.
AGENTS.md aplica las diez reglas a Codex y Cline. Pendiente revisión del
propietario y comprobación en una sesión nueva.
[Plan y evidencia](planes/CLINE-TRAZABILIDAD-GIT-PLAN.md).

## CRM Core Main — cierre local DONE

19/11/2026 Europe/Madrid, Fase 7. Importación completa en la rama dedicada:
129 archivos, sin directorio duplicado ni artefactos Zone.Identifier. Se aclaró
el inicio obligatorio del flujo Git y el cierre según el alcance autorizado.
Validación estructural y diff limpio. El propietario autorizó publicar
la rama de revisión y abrir el PR. Aprobación y validación funcional pendientes.
[Plan y evidencia](planes/CRM-CORE-MAIN-FLATTEN.md).

## PR15 / D-091 — DONE local; despliegue TODO

19/11/2026, Europe/Madrid. Fase 7.4: corregido el worker optimizado real de
Chatterbox, fragmentación sin pérdida, 400 tokens/EOS por fragmento, referencia
preparada una vez, fragmentos persistentes y WAV final atómico. 92 pruebas Python
3.12 y 9 pruebas UI PASS, sin modelos ni grabación personal. Locks/readiness
coherentes; producción D089, Qwen y recursos sin cambios en esta intervención.
Corrección, revisión y fusión de PR15 autorizadas por el propietario. El estado
de integración es el del [PR15](https://github.com/eduardo152030/mailerblend-platform-infra/pull/15).
Narración larga, continuidad acústica y cumplimiento del presupuesto global de
300s siguen TODO; no se deducen de las pruebas simuladas. Fase7 global IN PROGRESS.
Siguiente: preparar despliegue con baseline real/backup/rollback y obtener
autorización para desplegar y realizar un ensayo real acotado.
[Informe](planes/PHASE7-D091-CHATTERBOX-CHUNKING-IMPL.md) ·
[Evidencias](evidence/2026-11-19-d091-pr15-local.json).

## CLINE-LXC-PLAN — DONE local

19/11/2026, Europe/Madrid. Fase 7. El propietario detuvo la sesión CT611
tras fallos de preparación. Los borradores de ficha y Notes quedan en el
workspace original. El workflow ahora invoca un script versionado para CA
PVE, plan privado, validación y parada ante el primer error.
28 pruebas, frescura, Bash y simulaciones de éxito, SSH fallido, Terraform
fallido y drift bloqueado: PASS. No se ejecutó un plan real ni se aplicó
en CT611. Publicación por PR autorizada; pendiente revisión independiente.
Siguiente: tras integrar y rotar la credencial expuesta, retomar CT611
desde §6.1. Fase 7 global IN PROGRESS.

## CLINE-LXC-SSH — DONE documental

19/11/2026, Europe/Madrid. Fase 7. La prueba de CT611 mostró que el alias
directo entra al invitado y que SSH estricto rechaza su clave ED25519 ausente.
Lectura reproducida: alias directo 255, PVE con SSH estricto PASS,
`pct status/config` y lecturas internas con `pct exec 611` PASS. CT611
en ejecución, Docker presente. Workflow y runbook distinguen las dos vías
y fijan el fallback verificado. Alcance documental y lectura, sin cambios
SSH/PVE, plan ni aplicación. Fase 7 global IN PROGRESS. Siguiente: repetir
«documentar CT611» en Cline y usar la vía PVE verificada.
Publicación autorizada en rama propia con PR hacia `main` y revisión pendiente.

## CLINE-LXC-LOOKUP — DONE documental

19/11/2026, Europe/Madrid. Fase 7. El propietario detuvo la prueba de CT611.
La traza confirma lectura del workflow y runbook; la búsqueda recursiva no
resolvió el VMID y alcanzó salidas de `.runtime`. Se corrigió el workflow:
búsqueda exacta en YAML, una coincidencia validada para 611 (infra-grafana),
modo CREAR por ausencia de ficha. Prueba local del comando y diff PASS.
Alcance documental. CT611 sin plan ni aplicación; siguiente: el propietario
repite «documentar CT611» en Cline. Fase 7 global IN PROGRESS.
El propietario autorizó publicar en `origin/main` el workflow, la
documentación de CT610 y sus cambios asociados de inventario y pruebas.

## CT610-NOTES-20261119 — DONE técnico

19/11/2026, Europe/Madrid. Fase 7. IaC Reliability, Security & Disaster Recovery.
Revisión del PR #16 (`832e1b73`). Lectura por API PVE vía SSH estricto: CT610
conserva una descripción de 43 caracteres distinta de la nota fuente.
En una copia del commit, el manifiesto quedó desactualizado y el generador
ignoró `notes` e `inventory`. Al corregir las claves, la etiqueta de Telegram
activó el filtro de secretos por la referencia a una ruta. Con ambas correcciones
en la copia, generación, `--check`, igualdad con la fuente y 16 pruebas PASS.
La validación global añadida en la copia de trabajo bloquea 12 servicios legacy.
El runbook también pasa el plan binario a un validador que espera JSON.
Seguimiento 19/11: ficha y Notes actualizadas con lectura real (25 GiB, 16 GiB
disponibles, componentes y puertos vigentes). Generador compatible con metadatos
legacy, workflow y runbook corregidos. Frescura, 28 pruebas, Terraform validate y
diff PASS. Solo cambia la nota generada de CT610. Terraform acotado con TLS:
primer plan bloqueado por retirada de la etiqueta IP. Se declaró la etiqueta
existente y el segundo plan guardado dio PASS con un cambio, `description`.
El propietario autorizó aplicar ese plan. Resultado Terraform: 0 altas,
1 cambio, 0 bajas. La API PVE verificó igualdad byte por byte de la nota
(SHA256 `295b31e460b7ca3eb3fef619e1c370499ad1dadfe1311e62d0a79a3c7e29defa`)
y configuración restante idéntica, excluido el digest. Segundo plan
acotado con TLS: cero cambios. Copia previa guardada en privado.
Fase 7 global IN PROGRESS. Sin commit ni push. Siguiente: usar el workflow
de Cline con el próximo CT solicitado; esta autorización cubrió solo CT610.
[Ejemplo ejecutado](../runbooks/LXC-DOCUMENTATION-PROCESS.md#7-ejemplo-ejecutado--ct610-19112026).

## CT610-DISK-20261114 — DONE técnico

14/11/2026, Europe/Madrid. Fase 7. IaC Reliability, Security & Disaster Recovery
continúa IN PROGRESS global. Ampliación explícitamente autorizada de CT610 en15GiB:
real10→25GiB reconciliado con YAML existente mediante receta acotada, sin apply general.
Backup completoHDD verificado porSHA256/lectura zstd/tar/extracción deconfiguración;
LV/FS25GiB,≈15,53GiB disponibles (63,38%). Prometheus/AM ready, Node/cAdvisorUP,
HostDiskFilling ausente dePrometheus yAlertmanager a16:26CET. Sin reinicios,
IDs/inicios/restarts Docker yconfiguraciones ajenas intactos. Segunda aplicación
ceroescrituras;16tests/generador/validate/diff PASS. Sin borrados, commit/push.
No restauración funcional ni recepción humanaTelegram verificadas. Mantener respaldo;
no encoger para rollback. Pendientes heredados intactos. Siguiente: vigilancia habitual.
[Informe y evidencias](CT610-DISK-20261114.md).

## CLINE-QWEN-LOCAL — DONE documental (14/11/2026, Europe/Madrid)

Fase 7. IaC Reliability, Security & Disaster Recovery global IN PROGRESS.
[Runbook Windows/Cline](../runbooks/CLINE-QWEN-LOCAL.md): API/clave por ruta, PowerShell,
contexto real 32768, autonomía, perfil servidor, rendimiento medido y checklist.
Evidencia: fuentes oficiales/gist y perfil/mediciones del 13/11; sin nueva lectura
productiva ni inferencia. Enlaces locales y diff del alcance comprobados.
Autorización exclusiva de lectura/documentación, sin CT/configuración, descargas,
commit ni push. Integración/aceptación Windows TODO; timeout dependiente de versión,
tool calling y caché de Cline pendientes de prueba. Ajustes de servidor son propuestas
sin aplicar. Siguiente: propietario configura Cline y ejecuta checklist de cinco pasos;
no se cierran pendientes heredados ni se alteran cambios ajenos.

## IA-LLM-OPTIMIZE — PENDIENTE / BACKLOG (TODO)

Fase 7. Registrada la evaluación futura de optimizaciones CPU en630: KVq8/flash
attention, alias Qwen-code sinmmproj, ub1024, ik_llama.cpp, mmprojQ8 yMTP.
Solo registro: no ejecutar, descargar ni tocar CT/configuración. Sin commit/push.
Adopción condicionada a medición antes/después, guardas ycriterios por subtarea;
MTP exige confirmación previa de descarga. Siguiente: programar evaluación;
Fase7 global IN PROGRESS. [Tarea y criterios](IA-LLM-OPTIMIZE.md).

## IA-CHAT-SWAP-631 — DONE técnico

Fase 7. Swap631 ampliada mediante YAML/script versionado de1024 a1741MiB (~1,7GiB),
autorización expresa del propietario, incluido commit/push. PVE/cgroup/Node/Prometheus
verificados; uso observado~58,8% tras ampliar cuota, RAM4096MiB conservada.
WebUI health200; contenedores intactos, sin reinicios, OOM0. Segunda aplicación
sin escrituras; plan Terraform acotado no-op conTLS,16tests inventario yvalidatePASS.
Notes631 sincronizadas, ficha/generados/README actualizados. Solo631 modificado;
sin627,otrosCT,swapoff ni apply general. Amplía cuota, no swap física delhost.
Siguiente: observar uso habitual; Fase7 global IN PROGRESS, pendientes heredados
conservados. [Informe](IA-CHAT-SWAP-631.md).

## IA-CHAT — documentación y publicación autorizadas (13/11/2026)

Fase 7; documentación DONE y publicación principal DONE, verificada en origin/main. El propietario autoriza
commit y push del alcance IA-CHAT, sustituyendo la prohibición anterior solo para
esta publicación. Cambios ajenos permanecen fuera. Se documentan los 8192 tokens
de Gemma, el presupuesto compartido y el uso de chats cortos/temáticos, carpetas y
búsqueda; estas no amplían la memoria del modelo. Ampliación de contexto TODO, sin
despliegue: resumen, recuperación, slots u otro perfil requieren pruebas y alcance
autorizado. [Plan](IA-CHAT-CONTEXT-PLAN.md). No cambios productivos ni CT627.
Publicación verificada: commit principal `2d945b0`, 37 pruebas PASS, Terraform validate,
inventario y revisión de secretos PASS. README operativo sincronizado.
Siguiente: caso largo del propietario y comparación del plan de contexto;
Fase 7 global IN PROGRESS. No despliegues ni cambios de configuración en este cierre.


## IA-CHAT-LATENCY — DONE técnico (13/11/2026 22:33 CET)

Fase 7. IaC Reliability, Security & Disaster Recovery continúa IN PROGRESS global.
Este resultado sustituye los pendientes de ejecución de latencia anteriores;
no acepta ni dispensa UAT, restauración o alertas heredadas.

Desplegado y comprobado exclusivamente630/631. Gemma, ruta UI real con stream:
344,401s antes →3,571/1,410/1,477s en tres turnos;2peticiones/mensaje →1.
Prompt5324tokens más título314 →60/96/134; cache0/77/112, mismo slot.
Qwen:4,193/4,039/2,634s, cache0/75/120, mismo slot. Objetivo<=10s PASS.
Idle3600:300,779s sin inferencias, mismoPID/RSS17,97GiB; saludo posterior1,609s.
Fecha correcta viernes13/11; búsqueda por botón PASS con3URLs yuna llamada LLM,
49,434s por recuperación/lectura785tokens. Consulta literal larga inicial sin
resultados preservada como fallo; con query-generationOFF usar términos breves.

Matriz r3 completa; Gemma b2048/ub512 yQwen b512/ub512. Prueba real3000tokens:
TTFT177,204/139,371s, picos18,095/19,219GiB (<19,8GiB). Qwen3000 empeora respecto
alos133,432s iniciales; no se oculta esa variación. Repack no repetido sin margen.
Gemma contexto16384total/8192por conversación conSWAcompleta; Qwen65536/32768.
6314096MiB aplicados, RAG/STT concurrentesPASS, sinOOM. max jerárquico delímite
cAdvisor256MiB; max local delCT=0. No certifica contexto lleno/multiusuario.

Fuentes canónicas INI/Jinja/selección, Compose/perfilAPI, YAML, Notes630/631,
fichas/índice yREADME operativo PVE actualizados. Segunda aplicación sin escrituras,
recargas, reinicios nirecreaciones; Terraform acotado no-op conTLS verificado.
37testsPASS, terraform validate, generador ydiff-checkPASS. CPUcgroup/RAM4GiB yhealth
verificados; integraciónGrafana previa conservada, sin cambios a610/611/616.
Usuario/Knowledge/token técnicos retirados, JWT401; propietario ydatos originales
preservados, SQLiteok. 27configuraciones protegidas intactas. CT627 no intervenido;
swap deotrosCT sololectura desdehost. Sin commit/push.

Siguiente: revisión del propietario del perfil/contexto yUAT móvil/voz; reservasDHCP,
restauración funcional yrecepción humana Telegram siguen sin verificar. No hay
autorización nueva para otrosCT ni rolloutF4. [Informe vigente](IA-CHAT-LATENCY-2026-11-13.md).

## IA-CHAT-LATENCY — reanudación y selección validada (13/11/2026, Europe/Madrid)

IN PROGRESS. Matriz completa r3 de ambos modelos: 12 combinaciones y 24 comandos,
pp512/pp2048 a4h, tg128 a3h. Gemma b2048/ub512, Qwen b512/ub512; validación real
3000tokens PASS bajo guarda90%: picos18,095/19,219GiB. TTFT177,204/139,371s;
Qwen no mejora su prueba larga anterior133,432s pese a mejorar llama-bench.
Tres turnos UI Qwen4,193/4,039/2,634s, cache0/75/120tokens. Gemma final, fecha,
búsqueda y300s idle en ejecución. WebUI Compose reconciliado solo631, health200;
SearXNG/cAdvisor sin recreación. Perfil API ysegunda aplicación sin escrituras,
reaplicación llama/Compose/jobs sin reinicios,27configuraciones protegidas intactas.
Terraform630/631 no-op conTLS verificado; Notes actualizadas yverificadas.
Sigue pendiente retirar cuenta/token técnicos ycerrar informe con pruebas finales.
No627 ni otrosCT modificados; swapotrosCT sololecturahost. Sin commit/push.

## IA-CHAT-LATENCY — medición inicial y corrección de caché (13/11/2026)

Fase7 IN PROGRESS. Baseline UI real:5324tokens,344,401s hasta primer delta;
segunda petición de título314tokens (1reutilizado/313procesados). Herramientas
nativas por defecto desactivadas:43tokens y1,362s. Títulos/tareas y consultasOFF:
1petición/mensaje,0,444s con prefijo caliente. Idle3600 aplicado.

Gemma:template canónico preserva prefijo vacío de pensamiento desactivado ySWA
completa; contexto16384total/8192por slot para respetar RAM, frente a65536anterior.
Qwen mantiene65536total. Tres turnos UI:2,835/1,546/1,200s; caché0/60/243tokens,
mismo slot. Cambio de capacidad comunicado durante ejecución; no RAMextra630.
6314096MiB aplicados en vivo y declarados enYAML; no restartWebUI. RAG/STT PASS,
picoresidente2,510GiB. OOM0; delta jerárquicomax90 atribuido a cAdvisor256MiB,
contador local del límiteCT=0. Prueba3000tokens sin caché:Gemma185,868s/Qwen133,432s.

Matriz de benchmarks r3 en curso;630router detenido de forma acotada durante pruebas,
631 activo. Selección final, fecha/weekday,5minidle,idempotencia yretiradafixture
pendientes. Solo630/631 modificados; swapotrosCT sololecturahost. No627,commit/push.
[Informe](IA-CHAT-LATENCY-2026-11-13.md).

## IA-CHAT-LATENCY — IN PROGRESS (13/11/2026, Europe/Madrid)

Fase 7. Optimización autorizada exclusivamente en630/631, sin627 ni otros CT.
Medir primero Open WebUI /api/chat/completions en stream con Gemma cargado y logs
filtrados por petición. Después: desactivar herramientas nativas por defecto y tareas
competidoras (títulos/consultas), idle3600, caché/prefijo/slots, benchmark3repeticiones
por modelo pp512/pp2048/tg128 con b512/2048 y ub128/256/512, generación3h/prompt4h.
Repacking soloGemma si margen medido y sin duplicar pesos. Objetivo<=10s en caliente,
además<=15s tras5minidle. Sistema con fecha/weekday exactos deWebUIv0.13.3.
RAM6314096MiB expresamente aprobada; verificar RAG/STT y memory.events.
Swaphost porCT solo lectura, sin consulta de aplicaciones ni ejecución en627.
Preservar secretos, datos, backups/rollback e idempotencia. Sin commit/push.

## IA-CHAT — Notes e inventarios de 630/631 completados (2026-11-13)

Fase 7. IaC Reliability, Security & Disaster Recovery; tarea IA-CHAT-NOTES DONE.
Identificados en PVE activo y YAML:630 infra-llm y631 infra-webui. Los seis CT activos
fuera del inventario son servicios distintos, no candidatos de este despliegue.
Notes canónicas ampliadas siguiendo la estructura de627 y fichas individuales
completadas con observación real fechada, recursos/red/montajes/apps/persistencia/
healthchecks/monitorización/backups. Notes previas útiles conservadas.
Generador existente actualizado en sus salidas (JSON/manifiesto/índice); fuentes
individuales canónicas, sin cambiar el mecanismo de generación.

Aplicación exclusiva del campo description/Notes en630/631 mediante API PVE con
digest y backup privado; igualdad byte a byte verificada. Resto de configuración,
otros CT e identidades de servicios intactos; sin reinicios, redespliegue, apply
Terraform ni commit/push. CT627 solo referencia documental local, no intervenido.
SearXNG running sin healthcheck Docker: se distingue de healthy.

No verificados: reservasDHCP, dominio/TLS/ACL-WAN efectivas, UAT móvil/voz,
administrador actual del propietario, restauración funcional, ejecución del backup
semanal630 y recepción humana Telegram. Backup631 manual con integridad verificada
previamente y existencia/tamaño reconsultados; no nuevo ensayo de restauración.
Siguiente: propietario completa esos pendientes; Fase7 global sigue IN PROGRESS.
Evidencias: `evidence/ia-chat-2026-11-13/notes-live-audit.json` y
`notes-sync-applied.json`/`notes-sync-verified.json` en la misma carpeta.

## IA-CHAT — integración desplegada y estabilidad PASS (2026-11-13, Europe/Madrid)

Fase 7. IaC Reliability, Security & Disaster Recovery; complementos de Fases 4 y 6.
Implementación y pruebas técnicas DONE: CT 630/631 adoptados en Terraform sin
recreación, plan acotado no-op y 18 entradas anteriores del estado intactas.
YAML y configuración canónica por servicio, inventario individual/global y Notes
actualizados. CPU cgroup y RAM LXCFS verificadas; Node Exporter nativo en ambos,
cAdvisor solo en 631 y cinco targets nuevos. Prometheus/Blackbox integrados de
forma aditiva; Grafana Fleet/Details contempla cAdvisor N/A en 630.

PASS: 600 segundos / 21 muestras sin anomalías, 136 consultas reales de Grafana,
reinicio de ambos CT, autenticación, chat, visión, thinking, búsqueda, RAG e historial.
Segunda aplicación sin escrituras de configuración, recargas ni reinicios.
Backup final de 631 verificado por SHA256/zstd/tar; README operativo en PVE.
27 hashes de configuración PVE protegidos iguales; CT 627 no intervenido.
Sin commits ni push.

Voz funcional con calidad limitada: small/int8, 4 de 5 palabras correctas en el WAV
sintético (WER 20 %). Con RAG/STT y exporters, 631 alcanza 2,69 GiB residentes /
2,85 GiB de working set; propuesta de 4096 MiB sin aplicar, límite de 3072 MiB
conservado. Cuenta y Knowledge técnicos retirados; primer administrador disponible.

Aceptación completa IN PROGRESS: reservas DHCP, administrador y UAT móvil/voz del
propietario. Restauración funcional y recepción Telegram FIRING/RESOLVED de las
nuevas cadenas no realizadas. No declararlas aceptadas bajo el contrato F4 ni cerrar
la Fase 7 global. Siguiente paso: propietario reserva DHCP, crea su administrador,
prueba voz/móvil y valora el margen de RAM; coordinar después la aceptación de
alertas de 630/631. [Informe vigente](IA-CHAT-EXECUTION-2026-11-13.md).

# Estado actual del proyecto

## Red eno1 — 2026-11-13 — diagnóstico DONE, resolución TODO

Fase 7, tarea NET-ENO1. Solo lectura autorizada, SSH estricto; NIC I219-LM/e1000e
soporta/anuncia 1 Gb/s, vecino solo 10/100, negociado 100 Full/autoneg on.
CRC/errores/colisiones cero; RX dropped 2605 acumulados sin causa demostrada.
Sin configuración local forzada en rutas revisadas. Probable puerto vecino
limitado/configurado a100; cable no descartado. Sin cambios productivos,
instalaciones, cable-test, reinicios, commit/push. Siguiente: propietario verifica
puerto gigabit y cable; test disruptivo/cambio de red requiere OK explícito.
Fase7 global IN PROGRESS; pendientes ajenos conservados.
[Informe](NETWORK-ENO1-DIAGNOSTIC-2026-11-13.md).

Actualizado: **2026-11-13 (Europe/Madrid)**. Voicebox entrada1200 desplegada; narración larga Chatterbox pendiente del propietario.
[Roadmap](ROADMAP.md) · [Decisiones](DECISIONS.md) · [Informe F6](PHASE6-D060-CLOSURE.md).

## Capacidad y limpieza autorizadas — 2026-11-13 — DONE técnico

Fases 4/7. Propuesta aprobada por el propietario y ejecutada: cAdvisor619/61211
384MiB,620256MiB, secuenciales;600s/21 porCT PASS, PSI final0, cero OOM/reinicios,
ID/imagen/inicio/mounts/CPU/apps intactos y segunda aplicación sin cambios.
18cAdvisorUP; n8n/NocoDB/CRM/EVA/Focalboard/Prom/AM HTTP200, ceroalertas finales.
Backupsconfig externos extraídos/hashverificados antes de aplicar.
Clones9618/9622 retirados tras SHA256/lectura completa de fuentes618/622 y guardar
configs privadas también fueraPVE;25configs restantes idénticas. Fuentes conservadas.
VM10037149277192bytes copiado alHDD, SHA256idéntico/zstd/VMAverifyPASS, registrado
enProxmox antes de eliminar solo origen. Raíz90→35%,41,60GiB libres; pool178,64GiB
libres,≈54,9GiB recuperados porclones. HDD1276,49GiB libres. Segunda revisión
sinmutacionesPASS. No restauraciónfuncional nueva ni pruebaTelegram/recepciónhumana.
[Informe y evidencia](CAPACITY-APPROVED-EXECUTION-2026-11-13.md).
Sin otrosCT/recursosPVE/reglas/discovery/inferencias/commit/push. Pendientesglobales
conservados. Siguiente: vigilancia existente; no ampliar límites ni borrar otrascopias
automáticamente. Esta entrada sustituye el pendiente de autorización de la auditoría.


## Auditoría de capacidad y respaldos — 2026-11-13 — DONE

Fases4/7: auditoría y preparación completadas, sin cambios productivos. 18cAdvisor
UP y ceroalertas; comparación104,82s confirma presión619(256MiB,PSI5,063%) y
61211(128MiB,1,977%);620presiónmenor. Propuesta:384MiB en619/61211,256en620,
no rolloutglobal.618/623correcciónD088 estable;627sinlímiteDocker explícito,
no cambiar automáticamente. Otros6CTactivos fuera de cobertura de esta receta.
9618/9622 son clones apagados/aislados,90GiBvirtuales≈54,88GiBmapeados. Retirada
propuesta conserva backups fuente618/622; checksums actuales y permiso concreto
pendientes. Raíz90%,7,01GiB libres; backupVM10034,60GiB candidato a traslado
verificado aHDD, no borrado. PoolSSD123,79GiB/HDD1311,08GiB libres.
Hardware:i5-6500,4núcleos/4hilos,32GiB DDR4a2133MT/s,unaHD530integrada sin
VRAMdedicada;PVE8.3/Debian12/x86_64. No benchmark/inferencia ni compra propuesta.
[Informe](CAPACITY-BACKUPS-AI-AUDIT-2026-11-13.md) y evidencias enlazadas.
Sin despliegues, recursos, arranques, borrados, commit/push. Siguiente: revisión y
autorización de objetivos concretos; revalidar backups antes de retirar clones.


## Chatterbox: entrada1200 desplegada; narración larga pendiente

13nov2026 Europe/Madrid, Fase7.4. Despliegue autorizado después de3987cab:
UI/API/controlador/worker coherentes1200; imagen218dc413… basada en21270364
conservada para rollback. CompilaciónUI y salud/configuración operativa verificadas;
sin suite ni inferencias. Backup180archivos verificado en HDD,12generaciones y
perfil/referencia/historial intactos,11audios verificados. Primer intento revertido
por criterio UI no válido; observador corregido y segundo intentoPASS. Idempotencia
sin escrituras/reiniciosPASS. Voicebox/Qwen/CBes/en saludables; Qwen/efectos,
400tokens/EOS/20sWAV/300s/guardas y recursos sin cambios. Sin CTrestart/otrosLXC/pipeline.
Despliegue DONE; generación completa1200sin validar, la probará el propietario.
[Informe y rollback](VOICEBOX-CHATTERBOX-INPUT-1200.md).
Siguiente: prueba manual del propietario; no ejecutar narraciones automáticamente.

## D089 — DONE / ACCEPTED; cierre del alcance validado Voicebox F7.4

13nov2026 Europe/Madrid. Aceptación acústica explícita del propietario: Chatterbox
español5,48s/inglés5,00s y Qwen inglés45,04s. Qwen español D081 preservado.
Auditoría efectiva solo lectura: Chatterbox240caracteres (UI/API/controlador/worker),
400tokens/EOS obligatorio,300s y WAV≤20s; Qwen1200caracteres. No se amplían límites;
Chatterbox1200caracteres o narraciones largas no demostrados ni incluidos en cierre.
Robotic/Radio/Echo Chamber/Deep Voice disponibles para ambos motores; Eduardo
sin efectos por defecto, perfil sin cadena. Disponibilidad comprobada sin DSP/audio.
Voicebox/Qwen/Chatterbox es/en saludables; configuración productiva intacta.
Publicación normal main verificada: commitfuncional `402501e`,197archivos Voicebox/CT627;
recibo y validación post-push en D089. Cambios ajenos y datos privados excluidos. F7 global/7.2/7.3 no se cierran.
[Informe D089](PHASE7-D089-CHATTERBOX-PRODUCTION-VALIDATION.md),
[auditoría](evidence/2026-11-13-d089-acceptance-audit.json).
Siguiente: operación/vigilancia; ampliaciones o ensayos nuevos fuera de este alcance.

## D088 Voicebox completado / D089 BLOCKED antes de producción

Fase 7.4, 13 de noviembre de 2026 (Europe/Madrid). Dos cargas aisladas realizadas:
original detenido por inicialización del tokenizer chino; candidata FP32 completa
38,88 s, sin OOM ni swap worker. Duplicación de pesos demostrada; pico RSS baja
6,556 → 4,557 GiB. Cgroups distintos y caché compartida limitan comparación cgroup.
No se ejecutó referencia, generación ni decoder: su margen aún no está demostrado.
D089 exige esa evidencia antes de desplegar: STOP, Chatterbox deshabilitado.
Suite completa local: 61/69 PASS; 7 errores por soundfile ausente y 1 fallo de
fixture readiness heredado. No se declara PASS global ni aceptación técnica TTS.
Qwen es/en y Voicebox healthy, misma app sin reinicio; recursos/datos intactos.
Siguiente: autorización específica de ensayo aislado instrumentado, sin producción.
[Informe D088 y puerta D089](PHASE7-D088-CHATTERBOX-MEMORY-OPTIMIZATION.md).
No confundir con D088 cAdvisor/CRM, completada e independiente.

## D088 — cAdvisor623/618 y CRM recuperados — DONE técnico

13 de noviembre de 2026 (Europe/Madrid), incidencia operativa Fases4/5/6.
Autorización del propietario: solucionar alertas623/618 con ajuste moderado si
hay presión. cAdvisor limitado a128MiB sufría reclaim/swap;256 insuficiente,
384MiB aplicado en caliente solo a esos exporters, CPU0,5 intacta. RecursosPVE
sin cambios (CT6234GiB, CT6186GiB). CRMAPI618 arrancado sobre mismoID/imagen,
healthy yready200; restartalways enruntime/Compose/IaC. Gestoría200/PGready.
600s/21muestras PASS: ambos targetsUP, máximoscrape0,198s/directo0,047s,
CPU/RAM presentes, ceroalertas; consultasdelFleetdesplegado HEALTHY enambos.
PSI10/60s0 alfinal, OOM0/sinreinicios exporters; idempotenciaPASS. Backupsconfig
externos extraídos/hashverificados; sin cambiosdatos/volúmenes/otrosCT/commit/push.
RecepciónhumanaTelegram noverificada; reboot noensayado. Slabrecuperable618
cerca dellímite siguebajovigilancia, no justifica ampliarRAMLXC automáticamente.
[Informe](PHASES-D088-CADVISOR-CRM-RECOVERY.md),
[resultado](evidence/2026-11-13-d088-result.json).
Siguiente: vigilancia existentePrometheus/AM; si reaparece latencia, medir crecimiento
de slab y revisar alcance antes de ampliarrecursos. Pendientesajenos conservados.


## D087b — Qwen bilingüe DONE / ACCEPTED; Chatterbox BLOCKED

13nov2026 Europe/Madrid. Despliegue corregido21270364… healthy, USER999:999,
entrypoint real y capacidadescero. Copia soloarchivos delrelease; readinesscompleto
incluye guardas/supervisores. Backupnuevo117archivos restaurado externamente;
39tests sininferenciaPASS. Cancelaciónsintética/sharedlockPASS sin modelos ni audio.
A QwenEnglish: EOS33tokens,checkpoint344×16íntegro,WAV2,56s/124,38s; propietario
escuchó y aceptóvoz/texto. Español conserva contrato y audioD081, sin otra inferencia.
B ChatterboxSpanish: parada worker7GiB; pico cgroup7,70GiB (RSS6,52), CT12,04GiB;
61,73s,sinWAV/OOM. C NOejecutado; sin reintentos. Chatterboxdeshabilitado sin
reiniciarapp; Qwenes/en sigue listo. No elevarmásRAMCT ni guardas automáticamente.
Cuatroefectos disponibles, sinvozreal. Perfil/ref/6históricos intactos; historial8,
105archivos ycheckpoints verificados, nuevosjobs archivados privadamente fueraPVE.
20GiB/3CPU/2GiBswap/100GiB/guarda19 yworkers originales conservados. Notes/TF
refresh-only627, planfinal0cambios; otras26configsPVE idénticas. Prom/Blackbox627up1,
Grafanahealth200, ceroalertasFIRING Voicebox, sinresiduales/otrosLXC/pipeline/commit/push.
[InformeD087](PHASE7-D087-QWEN-CHATTERBOX-PRODUCTION-VALIDATION.md).
Siguiente: optimizar/instrumentar memoria delworkerChatterbox antes deotroensayo
explícitamente autorizado. Ingléslargo/Chatterbox/efectos reales no aceptados.
Esta entrada sustituye estados inferiores deD087; D081 conservado comobaseline/rollback.

## D087 — recursos20GiB DONE; despliegue ROLLED BACK / BLOCKED

12nov2026 Europe/Madrid, Fase7.4. Propietario autorizó20GiB y guardaCT19GiB;
aplicados en caliente y reconciliados con Terraform refresh-only exclusivo627,
planfinal0cambios. CPU3/swap2GiB/disco100GiB y workers Qwen9/8,2 y CB8/7 intactos.
Backupnuevo117archivos extraído/verificado fueraPVE; D081/82/84/85 revalidados.
Intento coordinado falló copiando controller/__pycache__, creado por la importación
del preflight. RollbackPASS: D081healthy, mismoID/inicio, agenteactivo, CBdeshabilitado;
ninguna app candidata recreada ni inferenciaA/B/C. Perfil/ref/6WAV/SQLite/checkpoints
intactos; otros26configsPVE idénticos, OOM0. Guarda19GiB permanece aprobada.
Corrección de copia solo local: archivos del release verificados por hash;37tests
sininferenciaPASS. No reintento, efectos, narraciones largas, otrosLXC/pipeline,
commit/push. [InformeD087](PHASE7-D087-QWEN-CHATTERBOX-PRODUCTION-VALIDATION.md).
Siguiente: revisión y autorización de nuevo intento coordinado, conservando este
fallido y sus backups; preflight/backup actualizado antes de ejecutarA→B→C.
Aceptación acústica nueva pendiente. Esta entrada sustituye el bloqueo15GiB inferior.

## D087 — BLOCKED antes del despliegue: margen Chatterbox insuficiente

Fase7.4, 12nov2026 Europe/Madrid. Imagen corregida21270364… verificada con
USER999:999/entrypoint corregido/CMD Uvicorn; receta y lockD087 preparados localmente.
PreflightQwen PASS, pero Chatterbox proyecta15,245GiB frente a guarda14GiB:
CTinicial7,745GiB (anon0,366/file6,893/kernel0,485), falta1,245GiB de margen.
HostMemAvailable≈20,6GiB y pool31,03%libre; swapglobal activo, PSIlocal0,
swapCTestable/OOM0. No se presupone caché liberada ni se modifican guardas.
D081healthy, mismoID/inicio, perfil/referencia/6WAV/SQLite intactos,27configsPVE
idénticas.30tests sininferencias PASS. No despliegue, backupnuevo, rollback necesario,
A/B/C, efectos, recursos/otrosLXC/pipeline, commit ni push. Aceptación acústica pendiente.
[InformeD087](PHASE7-D087-QWEN-CHATTERBOX-PRODUCTION-VALIDATION.md).
Siguiente: aclarar consumo file/swap con diagnóstico y resolver margen; revalidar
preflight y backups antes de reanudar. No ejecutar ensayos automáticamente.

## D086 — arranque UID999 corregido y validado en aislamiento

Corrección candidata DONE técnica, sin despliegue: imagen21270364… mantiene
USER999:999, entrypoint sin gosu/cambio deusuario yCMDUvicorn original. Caché
interna preparada conpropietario999 enbuild; permisos debinds reales intactos.
Prueba completa conentrypoint/CMD reales healthy, PID1UID/GID999 yCapEff/Prm0;
mismaENV/límites/mounts internos con copias privadas, sinred nipuertos.
30testsPython/UI y14API+8efectos+4DSP sintéticosPASS. D081healthy con mismoID/inicio,
agente/fuentes intactos,111archivos/BD/WAV y27configsPVE sin cambios.
NoinferenciasA/B/C, nodeploy productivo, nirecursos/guardas/otrosLXC/commit/push.
[Informe de corrección](PHASE7-D086-UID999-STARTUP-FIX.md). Siguiente: revisión del resultado antes de
continuar despliegue coordinado yensayos; propuesta anterior deUSERroot descartada.

## D086 — fallo de arranque; ROLLED BACK / BLOCKED

Despliegue candidato19af4754… falló antes deAPI porUSER999 incompatible con
entrypoint heredado que usa gosu. Rollback coordinado completado: D08109774c5b…
healthy, agente/src originales restaurados yChatterbox deshabilitado. Cero
inferencias: A/B/C yefectos NOejecutados por parada crítica. Backupnuevo118archivos
restaurado externamente; D081/82/84/85 revalidados. Perfil/ref/6WAV/111archivos y
27configsPVE intactos; otros17LXC sin cambios,OOM0,swap0,PSIlocal0. Disco100GiB,
59,852GiB libres; pool124,152GiB/31,03%. Reconciliaciónrollback no-op.
[Informe D086](PHASE7-D086-QWEN-CHATTERBOX-VALIDATION.md). Siguiente: autorización nueva para corregir contrato de
startup yvalidarlo aislado conentrypoint real antes de repetir despliegue/ensayos.
No se corrigió ni redesplegó traselfallo. Sincommit/push; D081 ACCEPTED intacto.

## D085 — preparación bilingüe, Chatterbox y efectos DONE; despliegue TODO

Candidato D083 preservado por16hashes. Qwen es/en preparado,1200caracteres,
FP32/0.6B/42 yA/B intactos. Chatterbox MultilingualV3 aislado,240caracteres,
5archivos/2,989GiB verificados y113paquetes fijados; sinVCSflotante. Efectos
Robotic,Radio,EchoChamber yDeepVoice preparados por generación conDSP nativo.
UI completa compila;11Python+5UI D085,14API,8envíos deefectos y4DSP sintéticos PASS;
regresiónD08310Python+4UI PASS. Backupnuevo117archivos restaurado externamente;
D084 completo SHA revalidado. Entorno4,796GiB; quedan60,025GiB enCT y124,155GiB
físicos enpool/31,03%, reserva20%respetada. D081healthy/mismoID/inicio/fuentes,
perfil/ref/6WAV/checkpoints intactos,27configsPVE idénticas yotros17sin cambios.
Sin inferencia real, despliegue, recursos/guardas modificados, commit/push.
[Informe D085](PHASE7-D085-QWEN-BILINGUAL-CHATTERBOX.md). Siguiente: revisión yautorización separada de despliegue
coordinado yensayos cortos A→B→C; calidad/RAM/latenciaCB aún pendientes.

## D084 — ampliación SSD CT627 DONE técnico

Rootfs local-lvm50→100GiB yext4 verificados en caliente, mismoUUID/PID/appsinreinicio.
Disponibles65,494GiB; poollibre124,605GiB/31,14%, reserva20%respetada. Backupcompleto
HDD17,651GiB verificado conextracciónaislada,SQLite/modelos/111archivos/permisos.
Terraformrefresh-only exclusivo627 aplicado; planfinaldirigido0cambios. Otros17LXC
sin cambios,OOM0,perfil/referencia/historial/WAV/checkpoints intactos. D081 sigue
ACCEPTED / PRODUCTION; candidatoD08316archivos conservado. Sin inferencias,descargas,
Chatterbox,reinicios,commit/push. [Informe D084](PHASE7-D084-CT627-SSD-RESIZE.md).
Siguiente: Qweninglés yChatterbox enintervención separada; D084cerrada.

## Antecedente D083 Voicebox — auditoría SSD previa a D084

Prioridad: rootfs62750→100GiB enlocal-lvm/SSD, no mp0HDD. Pool400,086GiB,
usados275,051/libres125,035; metadatos2,794%; VGsinextents, sobreasignación
808→858GiB lógicos. Viable para Docker/Chatterbox previsto, condicionado areserva
global ysnapshots; no es reserva física exclusiva de50GiB. Hotgrowth ext4 soportado,
no ejecutado. [Cifras, procedimientoIaC yrollback](PHASE7-D083-CT627-SSD-CAPACITY-AUDIT.md).
En D083, D081 seguía ACCEPTED / PRODUCTION conrootfs50GiB; imágenes,recursos,guardas,
perfiles ydatos intactos. CandidatoQwenbilingüe ytests conservados; Chatterbox
pausado. No resize,descargas,movimientos,reinicios,inferencias,commit/push.
Propuesta autorizada y ejecutada posteriormente en D084; no aplicar losplanes deauditoría.
Estaentrada es F7.4; elD083 de monitorización inferior esunaintervención separada.


## D083 — visibilidad y alertas recuperadas; latencia cAdvisor pendiente

12 de noviembre de 2026, Europe/Madrid. Incidencia operativa de las fases 1/2/5/6.
Prometheus y Alertmanager (610) y Blackbox (616) estaban parados tras el reinicio.
Recuperados sin recrear contenedores ni cambiar imágenes o volúmenes. Política
`restart: always` en Compose y runtime; backup verificado y segunda aplicación
sin reinicios. Grafana: datasource OK, 18 hosts y CPU LXC, 19 sondas.
FIRING y RESOLVED de la prueba desde CPU real recibidos y confirmados por el
propietario; prueba retirada, tres envíos Telegram y cero fallos.
Recuperación central DONE técnico y cadena aceptada. Observación de 180 s / siete
muestras con timeouts intermitentes de cAdvisor en 618/623: estabilidad global
no acreditada, seguimiento TODO. Última lectura: 17/18 cAdvisor, CT 618 con timeout.
CRM API en 618 realmente parada, alerta FIRING; aplicación sin modificar.
Vigilancia externa a PVE propuesta, sin desplegar. Sin commit/push; cambios ajenos
preservados. [Informe y límites](PHASES-D083-MONITORING-RECOVERY.md).
Siguiente: diagnosticar latencia cAdvisor 618/623, tramitar recuperación CRM por
separado y diseñar vigilancia externa para caída total de PVE. F7.4 intacta.


## D082 — D081 ACCEPTED / PRODUCTION; Fase7.4 DONE / ACCEPTED

El propietario escuchó yaceptó voz ycontenido el12nov2026. Referencia final:
1059caracteres,57,36s continuos,total676,18s,EOS ycheckpoint íntegros,picoCT9,625GiB,
sin nuevosOOM. No narraciones5–10min validadas. Mismos recursos/modelo/arquitectura.
Cierre de implementación7.4 DONE / ACCEPTED; publicaciónGitD082 confirmada en
main/origin medianteSHA remoto yverificación productiva sin reinicios. No se cierran otrasfases. [Informefinal](PHASE7-D082-VOICEBOX-FINAL-ACCEPTANCE.md).
Siguiente: uso normal dentro delalcance aceptado. Intervención cerrada; sin nuevas
funcionalidades, inferencias de prueba ni optimizaciones.

### Antecedentes D081

## D081 — versión funcional consolidada; WAV continuo57,36s generado

12nov2026 Europe/Madrid, Fase7.4 IN PROGRESS. D080 aceptado como referencia técnica.
Mismo runtime/recursos/guardas, sinrestarts; backups externos verificados deambas
imágenes y103archivos/SQLite/checkpoints. ReconciliaciónD079 corregida,idempotente.
ÚnicoenvíoUI1059caracteres: EOS718,checkpoint1029×16, WAV57,36s,total676,18s.
PicoCT9,625GiB,swapmáx4KiB,PSIlocal0/OOM0; workersfinalizados,Voiceboxhealthy.
Duraciónligeramente superior a50–55; cuatrovariantesASR pendientesdeescucha, no
aceptación automática devoz olectura. Originales/perfil/checkpoints protegidos.
[Sistema,backups,resultado ylimitaciones](PHASE7-D081-QWEN-CONSOLIDATION.md). Siguiente: escuchar; no másensayos.

### Antecedentes D080

## D080 — recursos DONE técnicos; WAV continuo28,56s generado

12nov2026 Europe/Madrid, Fase7.4 IN PROGRESS. CT62715360MiB RAM ampliada en caliente
mediante recetaIaC yreconciliaciónTerraform; plan exclusivo627, final0cambios.
CPU3/swap2048/disco50 intactos. GuardaCT14GiB, workerhard9GiB/stop8,2GiB.
Preflight predictivoPASS; único job7f348e97… completado, sin segmentación/retries.
EOS358tokens ycheckpoint669×16; WAV28,56s en362,18s. PicoCT8,612GiB,
swap4KiB, sinOOM. Objetivo55–60s aún pendiente; calidad pendiente deescucha.
Perfil y77archivos protegidos preservados; Voicebox/exporters saludables.
[Informe D080](PHASE7-D080-QWEN-15G.md). Siguiente: escuchar elWAV ypreparar una validación60s separada.

### Antecedentes D079

## D079 — corrección desplegada; ensayo BLOCKED por preflight

Seguimiento12nov2026, Europe/Madrid. Fase7.4 **IN PROGRESS**.
Reclamación selectiva de cinco blobs: file reducido1,051445GiB, sin borrados.
Voicebox D079 healthy; admisión predictiva y mensaje de checkpoint corregidos.
36pruebas PASS, segunda aplicación sin recreación. Inicial4,533GiB +4,5 +0,5
proyecta9,533GiB >guarda9,5: **no se cargó Qwen ni se lanzó generación**.
Perfiles, referencia, grabaciones, historial y jobs anteriores conservados.
Recursos/guardas intactos. Siguiente: revisar margen adicional en una intervención
separada; no continuar ensayos automáticamente. [Informe D079](PHASE7-D079-QWEN-CONTINUOUS.md).

### Antecedentes D078

## D078 — diagnóstico DONE; narración desde Voicebox BLOCKED

Seguimiento12nov2026, Europe/Madrid. Fase7.4 **IN PROGRESS**. Alcance exclusivo:
lectura y preparación local; no nuevas inferencias ni cambios de producción.
Dos jobs del mismo texto573caracteres fallaron durante preparación de referencia,
antes de prefill/generación:86dde73b… y73a3755f… (actual historial). **0tokens nuevos,
sin EOS ni checkpoint**, B no iniciado. No se pueden recuperar desde Decoder.

Cambio principal respecto a D077: baselineCT3,896→5,30–5,44GiB, casi todo cachéfile;
anon inicial≈0,35GiB. Al cargar modelo ypreparar la misma referencia, CT9,70–9,78GiB
activó guarda9,5. Swap0/OOM0; high/reclaim sí ocurrió. Worker ML idéntico aD077,
no segundo modelo residente. El texto no llega al modelo hasta después de esa etapa.
La caché aumentó durante el archivadoD077;1,41GiB residentes actuales encontainerd,
con cinco blobs candidatos concretos que suman1,05GiB. No todos son liberables ya.

Propuesta mínima **no ejecutada**: consejo de reclamación acotado a esos cinco
blobs, sin borrar ni purga global, medir margen y conservar todas las guardas.
Después, ensayo continuo60s solo con autorización. No hay evidencia que obligue
asegmentar: D076 ya produjo812pasos≈64,96s nominales conEOS, aunque sinWAVfinal.
Robustez posterior: prompt reutilizable y carga selectiva de componentes FP32.

La UIretry reutiliza el ID; el backend bloquea cualquier carpeta y afirma checkpoint
sin comprobarlo. Política local preparada,6testsPASS: B solo con checkpoint íntegro;
sincheckpoint, nueva inferencia por acción explícita conotro attemptID y errororiginal
conservado. No borrar trabajos ni reiniciar modelos para sortear el bloqueo.

[Informe D078 yplan seguro](PHASE7-D078-QWEN-DIAGNOSIS.md). Voicebox/agente siguen vivos, pero liveness no
acredita generación larga. Perfil/grabaciones/checkpoints y recursos intactos;
no otrosLXC/CT618/pipeline, commit ni push. Detenido para revisión.

## D077 — Qwen personal aceptado y Voicebox productivo DONE técnico

11 de noviembre de2026, Europe/Madrid. **Fase7.4 IN PROGRESS**: duración55–60s
pendiente. El propietario autorizó ensayo único con texto nuevo e integración
productiva; confirmó «Sí, voz y texto correctos» después de escuchar la muestra.

A→B300/context25 PASS: Base0.6B FP32/SDPA, referencia real, semilla42 y3hilos.
EOS136tokens en95,547s; checkpoint447×16 persistido/verificado, A finalizado antes
de B. WAV10,8s/24kHz/mono/PCM16; total183,041s. PicoCT A8,141GiB/B5,660GiB,
RSSHWM A5,592/B2,276GiB;swap0/PSIlocal0/OOM0. No120 ni segundo ensayo.

Voicebox healthy con imagen qwen-isolated-d077 y cola privada, sin Qwen residente
ni Docker socket. AgentePVE voicebox-qwen-627 exclusivamente627, sin puertos nuevos;
A/checkpoint/PID0/B, guardas conservadas. CT3CPU/10GiB/2GiBswap; workerhard9GiB,
guardaCT9,5GiB. UI/API/historial/descargas conservados. Nuevo WAV aceptado publicado
en historial deEduardo, sin inferencia adicional. Perfil/samples idénticos al backup;
Kokoro/Piper conservados. No otrosLXC/CT618/pipeline, commit ni push.

23tests runtimePASS; backup68archivos y restore SQLite verificados fueraCT, imagen
original conservada y nueva archivada. Incidencia de permisos del candidato resuelta
con rollback real y gateUID999 previo; permiso del WAV nuevo corregido sin tocar
originales. Segundo deploy sin recrear app. Observación180s/7muestrasPASS, sin nuevos
errores/OOM/swap; Prometheus9090 sigue como incidencia previa fuera de este alcance.

[Informe y uso productivo](PHASE7-D077-PRODUCTION.md). Próximo paso: uso de usuario y posterior validación
específica55–60s. No se ejecutó otra inferencia real porAPI: se probaron componentes,
historial/descarga y rechazos. Los apartados siguientes son históricos.

## D077 — preparación del checkpoint y decoder independiente DONE

11 de noviembre de 2026 (Europe/Madrid). Fase 7.4 **IN PROGRESS**.
**Preparación/validación sin inferencia DONE; ensayo real TODO, sin autorizar.**
Dos procesos exclusivos: A persiste referencia+códigos y finaliza; B carga solo las
271 entradas del decoder, después de comprobar PID0 y cgroup vacío. Checkpoint
privado en disco del job, NPY int64 sin pickle, manifest/hashes y commit atómico;
recorte de referencia fiel al backend. Bloques300/context25 por defecto;120 es
experimental y no se selecciona automáticamente.

17 tests locales PASS. En CT627: imports y layout meta sin pesos reales PASS,
escritura sintética y recuperación desde otro contenedor PASS, prueba padre+hijo
cancelada con PID0/cgroup vacío y retirada solo del worker propio. Segunda preparación
idéntica no cambia revisión ni recrea servicios. D076 no contiene checkpoint real
recuperable. Job narracion01 preparado; **ningún peso cargado ni WAV generado**.

CT627 conserva3CPU/10GiB/2GiBswap, workerhard9GiB y guardaCT9,5GiB. Voicebox healthy,
Eduardo/originales/transcripción intactos, Kokoro/Piper descargados;27 configs PVE
sin cambios y0OOM nuevos. Exporters localesHTTP200; Prometheus9090 sigue inaccesible,
incidencia previa sin intervenir. No otrosLXC/CT618/pipeline ni commit/push.

Siguiente paso: revisar [D077](PHASE7-D077-CHECKPOINT-DECODER.md) y autorizar separadamente un único ensayo
A→B300 para medir el efecto de liberar Talker. RAM real del decoder, WAV y calidad
siguen pendientes; no se afirma equivalencia acústica300/120. D076 siguiente es histórico.

## D076 — EOS confirmado; decoder detenido por guarda de memoria

Estado vigente: 11 de noviembre de 2026 (Europe/Madrid). Fase 7.4 **IN PROGRESS**.
Recursos CT627 **DONE**: 3 vCPU, 10 GiB RAM y 2 GiB swap, aplicados en caliente y
reflejados en IaC. Voicebox y CT627 no se han reiniciado durante la intervención.

Tras la autorización explícita de máximo 15 minutos, se ejecutó un único intento02:
Base 0.6B, FP32/SDPA, tres hilos, referencia y transcripción reales de Eduardo.
**Talker emitió EOS: 813 tokens en 634,226 s (1,282 tokens/s)**. Llegó al decoder,
pero el supervisor lo detuvo por CTmemory.current **9,533 GiB > guarda9,5 GiB**.
Worker cgroup máximo5,984 GiB; RSS muestreado6,406 GiB. CT al parar: anon5,906 GiB,
file3,298 GiB. Swap0, PSI local0, nuevos OOM0. Total701,542 s; no fue timeout.
No hay WAV y no se repitió. Objetivo55–60 s **BLOCKED**, sin aceptación de voz.

Voicebox healthy, perfil Eduardo y originales intactos; todos los configs PVE
conservados. Kokoro/Piper siguen descargados; no nueva síntesis funcional. Tras la
parada CT≈3,89 GiB (anon0,35/file3,30), CPU≈0,009 cores, swap0. Los36 exporters
respondieron, uno tras repetir lectura por timeout. Prometheus9090 sigue inaccesible
como antes del ensayo; Grafana DBok. No se acredita cadena central ni alertas.

**Siguiente paso propuesto, sin ejecutar:** persistir códigos antes del decoder,
liberar Talker y evaluar bloques internos300→120 pasos conservando contexto25.
El código instalado ya usa chunking; no es un flag público del wrapper. Mantener
recursos y guardas actuales; no otro piloto sin autorización. Sin cambios en otros
LXC, CT618 o pipeline; sin commit/push. [Informe D076](PHASE7-D076-LONG-NARRATION.md).
Los resultados D075 siguientes son históricos.

## D075 Fase B — intento único FP32 concluido F, sin carga de Qwen

11nov2026,Europe/Madrid. Preflight60sPASS:host≥9,345GiB disponibles,CTPSI0,swap
estable412MiB,sinjobactivo/59UP/disco19GiB. Se lanzó una vez workeraislado CPUFP32
SDPA solicitado,max_new_tokens64,j2/interop1,deadline≤300s yguardas6GiBworker/7GiBCT.
**F: error de cachéNumba/librosa enimportación**, antes decargar pesos/prepararref/
generar. RootFSROsinNUMBA_CACHE_DIRtmpfs: omisión deconfiguración delpiloto.
Worker8,205s,total14,326s,RSSHWM483MiB;0tokens,0WAV,0cargas demodelo. No prueba
defalloFP32/SDPA ni benchmarkdemodelo. No segundo intento porlímiteexpreso.

Proceso paradoRunningfalse/PID0,ExitCode1,0OOM;Voiceboxmismaimagen/ID/iniciohealthy,
Eduardo/referencia/originalintactos.59UP/GrafanaPromPASS,0alertas/nuevosOOM,27configs
PVEconservadas. NoCT618/cAdvisor/otrosLXC/recursos/pipeline/commit/push.
Correcciónpropuesta `NUMBA_CACHE_DIR=/tmp/numba`, no aplicada ni repetida; requeriría
otro lanzamiento autorizado. Fase7.4INPROGRESS; intentoDONE,validaciónFP32BLOCKED.
**Detenido para revisión.** [InformeFaseB](PHASE7-D075-QWEN-FP32-PHASE-B.md).

## D074 ejecutado y D075 Fase A terminada — DONE

11nov2026, Europe/Madrid. Se ejecutó la aprobación exacta del manifiesto
d2396813…fc8b00: **105/105 elementos retirados**,61rutas y44cacheIDs; sin limpieza
globalDocker. Espacio libre7,056→18,997GiB, +11,941GiB reales. Imágenes, modelos,
contenedores,volúmenes,backupscomprimidos,voz/perfil/referencias/audios protegidos
conservados. Sin reinicios,recursos,CT618/cAdvisor,otrosLXC,pipeline,commit/push.

FaseA de segundaopinión: i5-6500/4cores4threads/AVX2FMA/sinBF16nativo; dosDIMM8GB
en canalesA/B. PyTorch2.8CPU real: BF16 frenteFP3210,48–146,33× máslento en matrices
y44,19× enconv1d pequeño, sin cargarQwen. Modelooficial hereda8192tokens; backendno
acota petición. NoEOSdefectuoso demostrado. CINT8D072 sí acotado312frames, último50;
codecconcurrente/WAValfinal, sobrehilos/decoder/ref larga aún pendientes de prueba.

Memoria finalCT: anon0,225/file3,192/kernel0,365GiB; swap413MiB tras releerbackups,
sinOOM. No cache/swapforzados, no interpretarcurrent comoRSS. Preflight detectó y
resolvió auxiliaresSQLite vacíos creados por chequeoD074 (DB/tars intactos), helperAPT
inactivo yselectorbooleanocache sincoincidencias, antes de ampliar ninguna eliminación.

Voiceboxhealthy/mismaimagen/ID/inicio, Eduardo/originales intactos; K/Pdisponibles.
59targetsUP/18Node/18cAdvisor, Grafanadb/dashboards/proxyPromPASS,0alertas actuales,
0OOM/erroresproductivos nuevos,27configuracionesPVE intactas. No nueva generación.
**Fase7.4 IN PROGRESS; FaseADONE,FaseB TODO yno iniciada.** Detenido para revisión
del diagnóstico antes de inferencia. [Informe FaseA](PHASE7-D075-QWEN-HYPOTHESES-PHASE-A.md),
[limpiezaejecutada](evidence/2026-11-11-d074-execution.json).

## Histórico D074 — preparación previa a la aprobación

11nov2026, Europe/Madrid. **Preparación DONE; Fase7.4 IN PROGRESS.** Lista cerrada
de105elementosCT627,11,946GiB potenciales:44cacheIDsBuildKit no usados/compartidos,
47rutasAPT/buildpúblico y14backups expandidos duplicados. SHA256manifiesto
`d2396813e51c98e171052f0bc8765c69476467db53b098d89727954474fc8b00`.
14/14expansiones↔tar idénticos, manifiestosválidos/SQLiteok,14copiasexternas con
SHA256idéntico. Conservar comprimidosCT+externos, modelos,perfil/originales/audio,
volúmenes eimágenesrollback. **0borrados y0cambios de recursos/reinicios.**

cAdvisor618healthy,0reinicios/0OOMnuevo,2880scrapes24hUP; límite128MiB tocado.
Propuesta opcionalIaC256MiB/384MiBRAM+swap/CPU0,50, solo local yno aprobada; no
condición previa impuesta aQwen. No Budibase/CRM/API/otroscontenedores modificados.
Voiceboxhealthy/Kokoro/Piperdisponibles,grabaciones/perfilintactos;18Node/18cAdvisor
y59targetsUP,0nuevasalertas/OOM. HostDiskFilling627FIRING previo sigue activo.
27configsPVE intactas,sinpipeline,commit/push. QwenC ymodelos preservados, sin nueva
inferencia enpreparación; voluntad decontinuarQwen registrada como siguiente objetivo.

Detenido para aprobación de **[lista exacta105](PHASE7-D074-CLEANUP-LIST.md)** antes de eliminación;
CT618 requiere permiso separado si se decide aplicar propuesta. [InformeD074](PHASE7-D074-CONTROLLED-MAINTENANCE.md).

## D073 — capacidad auditada; sin limpieza ni nueva inferencia — DONE

11nov2026, Europe/Madrid. Fase7.4 IN PROGRESS; vozQwen larga BLOCKED. Auditoría
de solo lectura: host15,50GiB físicos/9,07GiB disponibles en snapshot; límitesLXC
activos55,61GiB no son reservas. SinQwen,PSIfullhost alcanzó5,67% en60s; stall
host1,189s/cAdvisor6181,190s/CT6270,000029s, cAdvisor618 a128MiB y+4918eventosmax.
Fuente de presión actual independiente deQwen demostrada; causaexactaD072 no
reconstruida sinPSIcgroup histórico. No cambios enCT618 ni otrosLXC.

CT627 disco7,056GiB libres; Docker/containerd17,482GiB ybackups13,700GiB.
PropuestosA4,748GiB temporales/cache yB7,198GiB copiasbackup expandidas condicionadas
a integridad/restore/retención: hasta11,946GiB, **0bytes eliminados/archivados**.
Modelos,perfil,originales,historial eimágenesrollback protegidos. Voiceboxhealthy,
mismaimagen/ID/inicio,0jobs/modelosactivos; K/Pdisponibles yWAVsD072PASS legibles,
sin nueva generaciónD073.59targetsUP,HostDiskFilling627FIRING sinresolver;27configs
PVE intactas,otros17CTgestionados sin cambios; sinpipeline,recursos,commit/push.

Recomendación: revisar límitecAdvisor618 mediante permiso separado, decidir limpieza
acotada tras revisar informe, no ampliarRAM ni otroQwen ahora. **Detenido para
revisión del propietario; ninguna limpieza/corrección ni nuevo piloto autorizado.**
[Informe D073](PHASE7-D073-CAPACITY-AUDIT.md).

## D072 — Qwen C/BLAS: piloto detenido por seguridad

11nov2026, Europe/Madrid. **Fase7.4 IN PROGRESS; diagnóstico/piloto acotado DONE,
clonación optimizada y narración BLOCKED.** Base0.6B INT8 carga5,738s y comienza
ICL real; sin WAV. Corte~123s porPSIfull del host sostenido≥2%, pico9,10%.
PicoRSS3,697GiB,worker3,712GiB,CT5,094GiB,OOM0; no prueba de exceso del límite7GiB.
Parada exclusiva del piloto3,406s,PID0, sin reiniciarVoicebox/CT. NoINT4/BF16
ni15/30/60s tras fallo corto. No sustituir producción ni declarar voz aceptada.

ProducciónD069healthy, referencia/original/perfil intactos, sin trabajos activos.
Kokoro/Alex2,58s/8,745s yPiper2,113s/2,029s comprobados después;59targetsUP.
**Aviso de discoCT627:7,1GiB libres/14,43%,HostDiskFilling PENDING**; no limpieza
ni borrado de imágenes/backups. ConfiguracionesPVE ajenas conservadas; sin pipeline,
ampliación,commit/push. OpenVoiceD071 rechazado por propietario y parado.
Recomendación: optimizar/diagnosticar más, sin descartar porRAM ni integrar.
Siguiente: revisar presiónhost y remediación acotada de espacio antes de otro piloto;
WAV y escucha necesarios antes de promover. [Informe D072](PHASE7-D072-QWEN-C.md).

## D070 — cancelación recuperada; Qwen largo bloqueado

11nov2026, Europe/Madrid. **Fase7.4 IN PROGRESS para narración personal de un minuto.**
D070 diagnóstico/cancelación/comparación **DONE**; D069 conserva solo la aceptación
de su muestra corta. Trabajo d7ce3d31 de896caracteres: tras~20min seguía en fase
de tokens. La API marcó cancelado pero el hilo nativo seguía a~1,97núcleos. Con
autorización adicional expresa se reinició únicamente DockerVoicebox, sin reiniciar
CT627 ni cambiar imagen, perfil, referencia, recursos u otrosLXC.

Verificación real: healthy, sin trabajos activos ni inferenciaQwen residente; CPU
prácticamente en reposo, referencias/originales idénticos, sinOOM. Kokoro yPiper
generan audios breves en helpers offline sin perfiles nuevos.59targetsUP/sin alertas;
configuracionesPVE ajenas conservadas. Snapshot privado previo al reinicio y copia
restaurada fueraPVE; backupsD069 retenidos. No pruebasQwen largas, motores nuevos,
pipeline, commit ni push.

Comparación por código/documentación/metadata, no benchmarksCPU inventados:
OpenVoiceV2+MeloES es primera candidata propuesta; XTTSv2 alternativa si la identidad
no resulta aceptable; ChatterboxMTL tiene mayor presión de carga y riesgo de soporte.
Tiempos yRAM alternativos aún sin medir enCT627. Siguiente: revisar propuesta antes
de descargar/desplegar un nuevo motor. No autorización implícita de piloto.
[Informe, comparación y evidencias](PHASE7-D070-CPU-ALTERNATIVES.md).

## D069 — perfil personal único y primera muestra Base — DONE, aceptada

El propietario sustituye el objetivo de voces adicionales por su voz real. CT627
conserva3vCPU,7GiB,swap512MiB,50GiB. Perfil único **Eduardo — Mi Voz**,
`1fd00418-2a79-4178-883f-af6c3f5e07ee`, referencia real ytranscripción confirmada.
Grabación preservada yverificada fueraGit/enalmacenamiento privado persistente.
Ocho perfiles sobrantes retirados tras inventario, backup/restore yexports privados;
no motores desinstalados ni catálogos integrados borrados.

Guard0.6B corregido porUUID real (buscaba nombreantiguo);1.7B bloqueado por tamaño.
**Base0.6B generó WAV6,40s en106,86s**: prompt23,85s,tokens41,27s,codec33,37s.
Cgroup observado5,18GiB,HWM4,68GiB,swap+5,32MiB,OOM0; no cortes.
El propietario confirma parecido, contenido yacento: **ACCEPTED_BY_OWNER**. No60s
validado ni rendimiento de narración larga demostrado. Los cierres D068 inferiores
son históricos; ya no se exige perfil masculino/femenino ni otras grabaciones
para iniciar la clonación, puesto que la referencia real ya está incorporada.

Fase7.4/D069 **DONE — Accepted** para perfil único yprimera muestra.
[La muestra personal](http://192.168.1.127:17493/audio/925f8b71-6ad7-46f0-a48a-ffa3881004ef)
ya está aceptada. Siguiente: uso de la voz personal; narración larga requiere
validación separada. [Informe D069](PHASE7-D069-PERSONAL.md).
No otrosLXC,pipeline,recursos,commit nipush.

## Histórico D068 — 7 GiB y dos voces operativas; Qwen bloqueado

2026-11-10 (Europe/Madrid). **Fase 7.4 IN PROGRESS.** CT627: **3 vCPU,7168 MiB,
swap512 MiB,50 GiB**; plan inicial solo memoria627 y un reinicio, sin recrear LXC.
Kokoro/Alex conservados y Piper es_ES-sharvard F operativo por API, con muestras
reproducibles masculina/femenina. Edad/acento/calidad pendientes de escucha.
Ocho perfiles; personal no creado hasta grabaciones reales, originales privados
 yflujo Base0.6B implementado/guardado, sin descargar ni probar clonación real.

Qwen se instrumentó por etapas: códigos reales y entrada al codec, no deadlock
observado del generador. Probes finitos parados por PSIfull2,51% yswap+80,94MiB;
pico cgroup4,97GiB y ceroOOM. No PruebaA completa niB/C, sin tiempo por minuto.
Los600s anteriores eran el plazo del supervisor; causa completa sin determinar.
No forzar másRAM ni otra carga tras el veto. CustomVoiceCPU bloqueado enproducción.

Imagen operativa PiperR2 fijada y archivada (27blobs verificados); originalD063
retenida. Serialización real probada: dos trabajos completados, máximo1modeloTTS,
mutación concurrente409; doble deploy sin recrear/reiniciar. Otros17CT y59targets
conservados; observación final ybackup/restauración enel informe. Una muestra antigua
D063 ausente se recuperó con suUUID/WAV exactos sin revertir datos nuevos; origen
no determinado, no se emitieron borrados. No pipeline, commit ni push.

Siguiente: escucha/aceptación de muestras y grabaciones reales cuando elpropietario
quiera. Clonación noDONE sinprueba real; diagnóstico adicionalQwen solo propuesta.
[Informe y evidencias](PHASE7-D068-VOICEBOX.md).

## D067 — piloto 6 GiB terminado sin audio Qwen; recuperación PASS

2026-11-10 (Europe/Madrid). **Fase 7.4 IN PROGRESS**. Piloto ejecutado: Qwen
CustomVoice0.6B BF16/SDPA cargó (3,87 s interna/9,84 s API), pero la frase corta
agotó el plazo operativo600 s sin WAV. No se ejecutaron30/60 s. Pico cgroup
incluida parada4,22 GiB, RSS observado3,03 GiB, swap4 KiB, ceroOOM. Es un fallo
por timeout, no por superarRAM. No se demuestra velocidad ni viabilidad de60 s.

Configuración final restaurada: **3072 MiB,3 CPU,swap512,disco50**, imagen original,
Kokoro/Alex verificados. El retorno automático de imagen funcionó; el plan guardado
RAM falló por un manifiesto modificado durante el ensayo y se recuperó con un plan
nuevo revisado solo627. Automatización corregida localmente, no repetir piloto.
Recreación Docker conserva7 perfiles y25 hashes; segunda aplicación Compose sin
recrear/reiniciar. Otros17 CT intactos,59targetsUP,Grafana Fleet/DetailsPASS.
Observación180s/7PASS; TerraformNotes solo627 y segundaaplicación0/0/0;
clienteAPIKokoro realPASS. Backupfinal restaurado:39archivos/13audios.

Masculino basado enAlex con muestra real; femeninoSerena registrado pero
**BLOCKED: sin muestra y sin acento español validado**. Personal sinID ficticio;
procedimiento deWAV privado preparado, Base0.6B sin carga/inferencia probadas.
Los tres rechazados siguen conservados. No pipeline, commit ni push.
Siguiente: revisión auditiva masculina y decisión sobre diagnóstico de rendimiento
Qwen; no recomendar másRAM ni promover esta candidata. [Informe](PHASE7-D067-QWEN-6G.md).

## D066 — piloto ejecutado y restaurado; Qwen no aceptado

2026-11-10 (Europe/Madrid), **Fase 7.4 IN PROGRESS**. D066 **DONE como ensayo
controlado**, resultado Qwen **FAIL por parada preventiva**, recuperación **PASS**.
CustomVoice 0.6B cargó realmente en CPU BF16/SDPA (3,81 s de carga interna;
9,83 s por API). En la frase corta alcanzó 3,54 GiB de cgroup y 2,50 GiB RSS:
se detuvo al superar el umbral de 3,5 GiB. Sin OOM; no terminó audio Qwen ni se
probó la narración de 60 s. No se demuestra todavía viabilidad de narración.

Rollback automático: imagen original, Kokoro y Alex verificados; RAM actual
3072 MiB, máximo temporal 4096 MiB. Observación posterior 180 s/7 muestras PASS,
18 Node/18 cAdvisor/19 Blackbox UP; configuraciones de los otros 17 CT intactas.
Perfiles y muestras rechazados conservados, sin borrados. Sin cambios al pipeline,
sin commit/push. Recomendación propuesta: optimizar más antes de otro ensayo,
sin promover Qwen ni descartar el hardware solo por pesos teóricos. Autorización
D066 consumida por este piloto; siguiente paso: revisar resultados y una eventual
propuesta de optimización con nueva autorización, sin repetir la prueba tras HALT.
[Informe](PHASE7-D066-QWEN-PILOT.md).

## D065 — revisión Qwen optimizada, diagnóstico previo terminado

**Fase7 IN PROGRESS.** CT627 sigue operativo con3vCPU,3072MiB RAM,512MiBswap y50GiB.
D064 creó cuatro candidatas y amplió2→3GiB por18,4%RAMlibre/PENDING, con backup,
restore yplan solo627. Reboot/persistencia/Kokoro posteriorPASS;180s/7muestras,
18Node/18cAdvisor/19BlackboxUP, sinOOM; segundaaplicaciónTerraform ycatálogo sin cambios.
El propietario considera **Alex aceptable** y descarta Dora/Santa/Emma nuevos.
Sus perfiles siguen conservados hasta la revisión previa solicitada; originalD063
protegido. No se asignan edades ni certificación adicional deacento.

D065 reabre viabilidad: backendactualCPUFP32, peroBF16 puede reducir pesos0.6B a~2GiB.
Operadores pequeñosBF16/FP16CPU PASS; no son cargaQwen ni prueba denarración.
Transformers4.57.3 ignora low_cpu_mem_usage. Descarga alvolumen sin carga es posible;
Kokoro puede mantenerse endisco yliberarse deRAM. Cuantización no integrada enelfork.

[Diagnóstico/recomendación](PHASE7-D065-QWEN-OPTIMIZATION.md),
[catálogo/resultadosD064](PHASE7-D064-VOICES-QWEN.md).
**PruebaBF16, descargaQwen, ampliación4GiB ylimpieza: preparadas, NO ejecutadas**
después de laúltima instrucción. Antes de más cambios productivos elpropietario exige
presentar diagnóstico yrecomendación. Siguiente: revisar prueba0.6B secuencial,
piloto y~60s bajo4GiB, conmediciónRSS/cgroup/swap/OOM yrollback. No pipeline, otrosCT,
umbralesPrometheus, commit ni push. D063 conserva su cierre histórico deprovisioning.


## D064 — catálogo español y diagnóstico Qwen — IN PROGRESS

2026-11-10 (Europe/Madrid). Autorizado soloCT627: auditar perfiles/modelos, conservar
Kokoro y sus perfiles, generar muestras comparables y evaluar Qwen dentro del límite
máximo4GiB. Ampliaciones3/4GiB solo justificadas por medición/capacidad, con backup,
rollback y reinicios documentados; no crear/reemplazar CT, tocar otrosLXC, reglas
Prometheus, pipeline, exposiciónWAN ni commit/push. No aceptar acento/edad/calidad
sin revisión auditiva del propietario. D063 conserva su cierre técnico previo.
Primero distinguir error deperfil de disponibilidad/modelo y presupuestar tensores
CPU antes de descargas/cargas. [Informe](PHASE7-D064-VOICES-QWEN.md).


## D063 — primer provisioning real Voicebox — DONE técnico

CT627 **infra-voicebox** operativo en http://192.168.1.127:17493, solo LAN.
3vCPU, **2048MiB RAM**,512MiB swap,50GiB local-lvm. Se comenzó con1080MiB de
plantilla106 y se amplió1536→2048MiB por mediciones, según permiso del propietario.
SSH por clave y hardeningD062 realesPASS; incidenciaDSA recuperada sin reemplazo.
Kokoro CPU/español: WAV24kHzmono6,46s generado en12,94s y recuperado porcliente.
Persistencia trasreinicio, backup/restauraciónaislada eimagen exacta archivadaPASS.

Cobertura18Node/18cAdvisor/19BlackboxUP,18filas Fleet saludables ysinUNKNOWN;
627 seleccionable enFleet/Details sin modificar dashboards. UptimePVEdelta30s.
600s/21muestras sinanomalías niFIRING/PENDING.17configuracionesPVE y56targets
previos idénticos. Terraformfinal0/0/0; Compose0recreaciones/0reinicios;
monitorización0escrituras/0recargas.16testsprovisioning y15inventarioPASS.

[Informe y17criterios](PHASE7-D063-VOICEBOX.md),
[resultado](evidence/2026-11-10-d063-result.json),
[inventario627](../inventory/627-LXC-INVENTORY.md).
SinUAT/escucha humana ni nuevoensayoTelegram; no se amplían dispensas anteriores.
API sin autenticación integrada acreditada, restringida porreglaLAN; otrosmotores,
concurrencia, rangoDHCP/retención yDRglobal pendientes. Primer intento1080MiB fallido
conservado en historial, seguido de tres audios completados. Sin commit/push.
Fase7 globalINPROGRESS;7.2/7.3 OUTOFSCOPE. Siguiente: uso interno/revisión del
propietario; integración futura delpipeline requiere intervención separada.

## Antecedente D-062 — cierre local anterior a D063

**Implementación local DONE; despliegue/aceptación real PENDING VERIFICATION.**
7.4 sigue READY FOR FIRST REAL PROVISIONING TEST. Bootstrap aditivo por pct exec,
clave pública del propietario, openssh-server, acceso por clave antes de endurecer,
sshd -t/-T, rollback y consola conservados; provider admite inyección opt-in con
conjunto completo de claves heredadas revisado. 15 tests provisioning +14 inventario,
dos mocks de un solo CT y parser real OpenSSH PASS. Sin producción, nuevos CT,
contraseñas modificadas, SSH de los17, commits ni push. Riesgo tainted tras fallo
del provisioner: recuperar y revisar estado; nunca reaplicar con reemplazo automático.
[Informe y límites](PHASE7-D062-SSH.md), [runbook](../runbooks/NEW-LXC-PROVISIONING.md).
Siguiente: autorización específica del primer CT real; ejecución productiva detenida.

## D-061 — cierre del alcance solicitado

**7.1 Git Consolidation: DONE.** Cinco commits principales publicados por SSH
normal, sin force; main/origin sincronizados0/0. Cierre documental separado.
**7.4: READY FOR FIRST REAL PROVISIONING TEST.** Flujo sobre módulo/inventario
existentes, dos fixtures con/sinDocker, Notes/ficha, exporters/targets/candidatos
preparados y dos planes mock1alta/0cambios/0destrucciones. Ningún CT creado.
**7.2 Security Hardening y7.3 Disaster Recovery: OUT OF SCOPE**, no DONE.
Cambios ajenos y secretos/estado/backups locales conservados fuera del commit.
[Informe](PHASE7-D061-EXECUTION.md), [Git](evidence/2026-11-10-d061-git-published.json),
[runbook](../runbooks/NEW-LXC-PROVISIONING.md).

## Fase actual

**Fase 6. Grafana & Dashboards — DONE**, conforme a los once criterios autorizados
D-060. Fases1–5 conservan sus cierres y límites de aceptación. **Fase7 IN PROGRESS**
con7.1 publicada D061 y7.4 DONE técnico delprimeralta VoiceboxD063;7.2/7.3 OUT OF SCOPE, no DONE.

Fleet Overview y LXC Details están desplegados, enlazados en ambos sentidos y
verificados en navegador. Los nueve dashboards son IaC, incluidos siete anteriores
preservados con UID, modelo y carpeta. Providers duplicados resueltos; receta
Compose con tres mounts efectivos e imagen actual fijada por digest.
Environment y tabla Componentes Docker no reaparecen en Fleet; Docker sí está en Details.

## Producción comprobada al cerrar F6 — histórico D060

Lectura **10 nov08:08 CET**:17/17 Node,17/17cAdvisor,18/18 Blackbox y exporter PVE UP;
sondas success1, tres checks periódicos Odoo/PG con resultado1, sin FIRING/PENDING.
Reglas F5 y catálogo de targets idénticos a baseline D060. Grafana disponible y
nueve dashboards provisionados. Salud consolidada de17 CT sin UNKNOWN y uptime real.
[Resultado](evidence/2026-11-10-d060-result.json).

CT 613 sin app de negocio verificada; Application N/A, sin exención por DEMO.
CT 621 ping JSONFocalboard; CT 623 Odoo8069+PG y CT 625 pg_isready periódicos; CT 618 readiness CRM.
CT 611/616 N/A solo como negocio; Monitoring real. STOPPED solo desde PVE.

## Validación y persistencia

Implementación/navegador09 nov:34 escenarios,663 consultas instantáneas/28 históricas,
654 frames reales, filtros y navegación CT/rango, sin errores. Uptime comparado con PVE
para17 CT, máximo20 s. Revisión10 nov y reaplicación final sin escrituras/recargas/
reinicios; sin cambios en Grafana activo ni reglas/targets.

Persistencia probada por arranque aislado del candidato exacto y SQLite consistente,
misma imagen, red none/sin puertos; nueve modelos cargados y carpetas conservadas.
Ensayo detenido y preservado. No recreación de Grafana productivo ni nueva UAT de apps.
[Ensayo final](evidence/2026-11-10-d060-recreation-replay-final-20261110.json).
Backups CT/fuera PVE y originales conservados, sin commits/push.

## Pendientes externos a F6

| Estado | Pendiente | Límite / siguiente acción |
|---|---|---|
| TODO | F4-05: scrape propio Grafana | Job aún ausente; sonda HTTP no lo sustituye |
| IN PROGRESS | F4-06: observabilidad completa del host | Estado/uptime CT resueltos; host físico completo no aceptado |
| TODO | F7: secretos históricos/estado Terraform, SSH/TLS global, CI/herramientas y DR continuo | No resueltos por snapshots o cierre de dashboards |
| TODO | Digest EVA, prevenciónsGTM, UAT/GA4 y deriva inventario/discos | Requieren alcance específico; no certificados por HTTP/readiness |
| DONE | Consolidación Git curada D061 | Publicada; cambios funcionales ajenos conservados fuera del commit |

Límites representados:sin contador fiable de reinicios Docker; capacidad del filesystem
en vez decuota PVE/Terraform; descripción decontrato dealerta con evaluación enlazada
a Prometheus; inventarioslocales sin hospedaje web. No quedan componentes esenciales
pendientes dentro de los once criterios F6. Aceptación visual humana no se inventa;
D060 autoriza el cierre tras comprobaciones objetivas y de navegador.

## Autorización y siguiente paso

D063 sustituye la prohibición histórica de crearCT exclusivamente para el alta627,
su aplicación y su integración aditiva. Ejecución solicitada terminada; no habilita
otras altas, apps existentes, exposiciónWAN ni modificaciones delpipeline.
No commit/push ni borrado de backups/originales/evidencias.7.2/7.3 siguen fuera de
alcance, noDONE. Nuevas ampliaciones o integraciones requieren alcance específico.
No deploy-all ni aplicar planes generales sobre la deriva heredada.
Siguiente: uso interno deVoicebox; futuro contrato devoz enoff documentado, sin
implementación delpipeline. Los apartadosD061/D062 inferiores son antecedentes.

## Historial

[Revisión anterior D059](DOCUMENTATION-D059-REVIEW.md),
[historial previo](CURRENT-STATUS-HISTORY.md),
[decisiones](DECISIONS.md). Los informes originales conservan sus fechas/evidencias;
no reutilizar siguientes pasos históricos como permisos actuales.

## Preparado frente a desplegado en D061

Compatibilidad sinDocker en regla de ausencia y dashboards es código preparado,
no recargado en producción. Los17actuales mantienen el despliegueD060/F5 intacto.
El primer CTsinDocker exige autorización e integración coordinada de ese cambio.
Bootstrap/recibo son candidatos locales; estabilidad, segunda aplicación real y
cadena end-to-end no están probadas por mocks. Siguiente: autorización específica
del primer alta real. Sin hardening/DR global ni rotación histórica.

D063 completa elprimeralta Docker627; los límites sinDocker deD061 anteriores
permanecen históricos yno autorizan cambios globales en servicios existentes.

## Inventario del host para LLM — 2026-11-13 — IN PROGRESS

Fase 7. Inventario autorizado de solo lectura como root en PVE; sin instalaciones,
benchmarks, inferencias ni cambios de guests/configuración. Única escritura remota
solicitada: `/root/inventario-host.md`. Preparación del informe y evidencias locales.
Siguiente: capturar hardware, memoria, guests y todos los storages con SSH estricto.

### Inventario del host para LLM — resultado DONE

13nov2026 Europe/Madrid, Fase 7. Lecturas como root por SSH estricto completadas.
[Informe](INVENTARIO-HOST-2026-11-13.md), copia idéntica SHA256 en `/root/inventario-host.md` del PVE;
evidencia filtrada `2026-11-13-host-inventory.json` y scripts `scripts/inventory-host/`.
RAM31,23GiB utilizable/MemFree1,17/MemAvailable22,49; compromisos69,66GiB,
presupuesto sin sobrecompromiso0 incluso excluyendo onboot0. DDR4 A/B2133MT/s,
34,128GB/s teóricos; modo efectivo/sostenido no medidos. SSDpool178,64GiB libres,
HDD1276,49; virtual191,96%/uso55,35%; SMARTPASS con1bloqueNAND reasignado.
Swap2,47GiB; ARC960bytes/sinpools; red100Mb/s. Riesgos documentados.
Única escritura remota: informe solicitado; sin instalaciones, cambios operativos,
benchmarks, inferencias, commits/push. Recomendación propuesta, no aprobación:
SSD para modelos/rootfs; resolver presupuesto concurrente antes de nuevosCT.
Fase7 permanece IN PROGRESS; siguiente: revisar planificación RAM y elegir alcance.


## IA-CHAT-A — preflight autorizado — IN PROGRESS

13 de noviembre de 2026 (Europe/Madrid). Fase 7. IaC Reliability, Security & Disaster Recovery; subproyecto IA local, Fase A (la «Fase 1» del encargo no renumera el roadmap). Solo lecturas PVE/API pública, hashes y plan local. No crear CT, instalar, descargar pesos, cargar modelos ni modificar CT existentes/627/red/storage.cfg. Parada obligatoria tras plan, B–F requieren confirmación. Sin commit/push.

### IA-CHAT-A — resultado BLOCKED

13nov2026 Europe/Madrid. Qwen y mmproj ausentes de la ruta declarada en PVE; hashes locales imposibles. Parada aplicada sin crear/modificarCT. Plan parcial630/631, IP230/231 pendientes DHCP, Gemma Unsloth14,249GB seleccionado por metadatos; Debian12 en catálogo/no descargado. MemAvailable22,42GiB puntual, red100Mb/s. Versiones/compatibilidad aún incompletas; no declarar A DONE. [Informe y evidencias](IA-CHAT-PREFLIGHT-2026-11-13.md). Sin despliegue/inferencia/commit/push. Siguiente: aclarar ruta Qwen, completar preflight y pedir confirmación antes de B–F. Fase7 global IN PROGRESS; pendientes ajenos conservados.


## IA-CHAT A–F — reanudación autorizada — IN PROGRESS

13nov2026 Europe/Madrid. El propietario sustituye bloqueo por ausencia de pesos:
autoriza descarga en630, altas630/631 DHCP, volúmenes96GiBSSD, instalación,
compilación, benchmarks/validaciones, reinicios solo nuevosCT, backups/jobs propios,
README /root/ia-local y reservas MikroTik exclusivamente si acceso existente.
627 excluido por completo; exclusión de uso manual/riesgo aceptado, sin mecanismos.
Sin cambios otrosCT/storage.cfg/redhost ni commit/push. Guardas: parar SHA tras
dos intentos, MemAvailable<21GiB antes de cargas, afectación fuera alcance o
aceptación sin solución interna. No pedir permiso entre fases. IPs antiguas propuestas
230/231 descartadas: usar DHCP y reserva si acceso existente; si no, comandos al dueño.
Siguiente: completar A y ejecutar B–F condicionado a guardas; no repetir otros trabajos.

### IA-CHAT — compatibilidad Docker en631

Runtime runc actual rechaza sysctl dentro deLXC conAppArmor antiguo (lxc-pve6.0.0-1). Se prepara OCI crun1.31 oficial/SHAfijo y registro exclusivoDocker631; elección de implementación dentro delCTnuevo. No actualización delhost, no cambiosAppArmor/seccomp ni CTexistentes, no downgrade. Validación pendiente; no afirmar resuelto.

### IA-CHAT — excepción AppArmor631 aprobada

13nov2026 Europe/Madrid. Tras falla real tanto runc como crun1.31, propietario
autoriza expresamente `lxc.apparmor.profile: unconfined` SOLO631 y reinicio deeseCT.
Mantener unprivileged/namespaces/seccomp; pérdida deAppArmor exterior aceptada
solo631, sin extender aotrosCT ni modificar perfiles/paquetes globales. Volver
a runtimeoficialrunc. Crun queda evidencia deintento/no configuración activa.
B–F siguen autorizadas conguardas originales; implementación/validación pendientes.

### IA-CHAT — ajuste interno de memoria de llama.cpp

Primer benchmarkGemma interrumpido(SIGINT/rc130), no válido: repacking por defecto
duplica pesos, RSS≈21,2GiB ymemory.high en630; sinOOM, swap630≈0,76GiB yhost
≈7,12GiB frentea2,47previos. No modificar otrosCT ni swapglobal. Se desactiva
repacking (`--repack 0` enbench, `no-repack=true` enpreset), mmap ybatch512/ubatch128.
Repetir solo benchmarks incompletos conguarda21GiB, sin ampliar recursos.

### IA-CHAT — B DONE; C/D IN PROGRESS

Cuatro pesos verificados al primer intento; volumen630 RO/backup0 y plantillaDebian12.
630/631 creados, IP DHCP67/66 yreservas pendientes delpropietario. Primerbenchmark
válido Gemma3h:pp51216,395t/s,tg1287,961t/s sinrepacking. ExcepciónAppArmor631
aprobada/aplicada ySearXNG JSON10resultados; WebUI noarrancado aún. E/F TODO.
[Informe vigente](IA-CHAT-EXECUTION-2026-11-13.md); siguiente: completar benchmarks/router/WebUI/backups/aceptación
con guardas, sin627/otrosCT ni commit/push. Fase7 global IN PROGRESS.

### IA-CHAT — contexto Qwen reducido según guarda90%

Chat inicial correcto, pero RSSrouter+hijoQwen19,8195GiB supera90% de22GiB
(19,8GiB), aunqueworkingset17,10GiB. Se reduce contexto total131072→65536,
dos slots32768, sin modificarRAM ni otrosCT. Evidencia inicial conservada y
revalidación pendiente. Watcher vigila tantoRSS como workingset. Gemma65536 intacto.

### IA-CHAT — validación y ajustes dentro de los CT nuevos

Qwen con65536total: RSS18,96GiB, chatPASS. FalsoHALT alvolver aGemma: workingset
incluía caché no mapeada delmodelo descargado; RSS6,53GiB/anon0,15GiB aldetenerse.
Observador corregido: máximoderesident_tasks(anon+file_mapped+kernel) yRSS,
conserva current/working_set porseparado; Gemma65536 revalidado. SinOOM.
Visión: primera imagen pixelada falló enQwen; PNG DejaVuSans normal pasó4821
enambos. Sin cambio deversión/modelo/proyector. Thinkingoff0chars/on1040chars
yrespuestaCarlaPASS. STTsmallint8>1GiB incremental ytranscripción errónea; se
usa baseint8. FP32 descartado por2,97GiBworking/1GiBswap en631 sinOOM ysinmejorar.
RAM631 permanece3072MiB. Propuesta noaprobada:4096MiB solo si se quisiera investigar
FP32; no necesaria paraelperfilint8 elegido. STTaproximado4/5palabras: sustituye
prueba→nueva; exactitud limitada se conserva comoresultado, no transcripción exacta.
Criterio operativo de«parecerse»: WER<=20%, registrando errores; noUAT humana.
RAG/STT concurrentes yreboots/limpieza/idempotencia todavía pendientes.

### IA-CHAT — corrección de configuración persistida de audio

Auditoría de SQLite detecta `audio.stt.whisper_model="small"` pese al cambio de
entorno a base. Los ensayos etiquetados base anteriores siguieron usando small;
se conserva su evidencia y se corrige esa clasificación. El pico FP32 de2,97GiB
corresponde a small/FP32. Se precarga base en caché local y se fija mediante API
admin `/api/v1/audio/config/update`, verificando respuesta y valor persistido.
Repetir STT y concurrencia/RAM antes del cierre; no reutilizar sus cifras como
evidencia de base. El backup13:41 se conserva como anterior a esta corrección.
Sin cambios de RAM/otrosCT/627 ni commit/push.


## IA-CHAT — ampliación de alcance aprobada: patrón del repositorio y observabilidad

13nov2026 Europe/Madrid. El propietario solicita integración reproducible completa de
630/631 en Terraform/inventario YAML, docs/inventory, monitorización y Grafana como
el resto del pool; autoriza los cambios necesarios para ello. Aprobación limitada
a los dos CT nuevos y modificaciones aditivas de observabilidad que los incorporen,
con backup/rollback, validación e idempotencia. No rollout global de exporters,
no cambios de aplicaciones/recursos de otros CT y **627 excluido por completo**.
Sin commit/push ni aumento automático de RAM631. Mantener DHCP y reservas pendientes,
unprivileged, volúmenes/modelos y contratos CPU/RAM del repositorio.

Estado IN PROGRESS: la receta pct aislada anterior no basta como cierre del patrón
solicitado; preparar adopción Terraform sin recreación, SSH verificado si procede,
exporters apropiados para630sinDocker y631conDocker, integración aditiva enPrometheus/
Blackbox/Grafana e inventario. Conservar cambios previos ajenos. La validación devoz
sigue pendiente tras corregir WHISPER_MODEL persistido; no declararla aprobada.

## NOTA — 2026-11-16: Incidente de bucle `read_files` y regla 18

Durante la preparación del plan de swap para CT618, Cline entró en un bucle de
llamadas idénticas a `read_files` que impidió avanzar. La tarea se reanudó al
cambiar a `run_commands` con `cat` para leer el inventario.

**Acción tomada**: se creó la regla `.clinerules/18-avoid-read-files-loop.md`
que obliga a usar `run_commands` (`cat`, `sed`, `rg`, `git diff`) en lugar de
`read_files` para inspeccionar archivos en este repositorio.

**Causa raíz**: no confirmada. Posibles causas: permisos, ruta relativa vs
absoluta, o límite de tamaño del archivo.


## CT618 — migración de interfaz CRM (TODO)

19/11/2026 Europe/Madrid. Diagnóstico Git y runtime de solo lectura completado.
[Plan propuesto e issues](planes/CRM-UI-MIGRATION-PLAN.md). Los tres proyectos
requieren aceptación secuencial. Autenticación, enrutamiento y retención por
resolver. Diez issues publicados con autorización del propietario. Cline empieza
por [#22](https://github.com/eduardo152030/mailerblend-platform-infra/issues/22).
Sin autorización de corte ni retirada en esta ronda.


## CRM UI — acceso GoTrue (#25, DONE técnico)

20/11/2026. GoTrue desplegado en CT618 y sustituida Basic Auth en CT109.
Verificados PostgreSQL aislado, Chromium en producción y ambas ingestiones.
[Release y reversión](planes/CRM-AUTH-RELEASE.md).

### Evidencia anterior al despliegue

20/11/2026. GoTrue y Mailpit validados con PostgreSQL 16 sintético en CT9618.
Supabase JS: login, refresh, logout, expiración y revocación de refresh PASS.
Modelo de roles aprobado y probado con JWT sintéticos y 401/403 HTTP.
Pendiente aplicarlo a consultas y mutaciones reales, la UI y el proxy.

20/11/2026 Europe/Madrid. Permisos y pruebas de sesión, API e
integraciones preparados. Pendientes proveedor, roles efectivos y
publicación del #24. Sin despliegue. [Contrato](planes/CRM-UI-AUTH-CONTRACT-PLAN.md).

## CT618 — contratos de migración CRM (IN PROGRESS)

### CRMAPI — contrato de servicio LinkedIn (#49)

Implementado y probado en aislado POST /v1/linkedin-sourcing/leads/import/service
con X-LinkedIn-Import-Token y el mismo contrato de importación. Pendiente el release
del API, aprovisionar el token para el consumidor y habilitar solo esa ruta en CT109.


19/11/2026 Europe/Madrid. Issue #22 en revisión. OpenAPI público e interno
coincidentes, seis operaciones del cliente sin coincidencia. Matriz por proyecto
y bloqueos registrados. Pendiente cotejo del catálogo legado autenticado,
roles, automatizaciones y titularidad DNS/proxy. Solo diagnóstico, sin corte
ni UAT. [Evidencia y siguiente paso](planes/CRM-UI-COMPOSABLE-CONTRACT.md).

Seguimiento #22, 19/11/2026: contrastados guía, ERD, esquema e intake.
Registrados candidatos de paridad para formularios, pipeline, calendario y
facturación, y prueba pendiente de reenvío de intake. Pendiente cotejo del
catálogo publicado efectivo. Sin escrituras en producción.

Seguimiento #22: Lovable guarda la edición de contacto mediante la mutación
de alta. Brecha registrada como condición del primer corte. Próximo trabajo
preparatorio: #23, con rotación efectiva sujeta a autorización.

## CT618 — credencial expuesta (#23, IN PROGRESS)

19/11/2026 Europe/Madrid. Inventario #22 aceptado para avanzar; cotejo de
catálogo publicado requerido en #28 antes del corte. Valor anterior retirado
de las fuentes activas de la rama. Pendientes helper y ensayo aislado. Sin
rotación en producción. [Plan y evidencia](planes/CRM-COUCHDB-CREDENTIAL-ROTATION-PLAN.md).

Seguimiento #23: identificados los dos proyectos Compose activos y los
originales detenidos. Archivo privado D051 0600; entorno heredado 0644.
Pendientes runtime aislado, helper y ensayo de rotación/rollback.

Seguimiento #23: preflight de archivos privados y coincidencia Compose
preparado, cinco casos sintéticos PASS. Pendiente ensayo Docker aislado.
Rotación general diferida al #36 tras las pruebas.

Seguimiento #23: generación de candidatos privados y validación Compose
simulada completadas. Sin aplicación; ensayo de motor y rollback pendientes.

Seguimiento #23: ensayo aislado de CouchDB preparado con digest observado.
Sintaxis Bash validada. GitHub rechazó publicar el workflow (403); ejecución
Docker y prueba de consumidor siguen pendientes.

Seguimiento #23: Docker temporal arrancó localmente. El mapeo de grupos
bloqueó la extracción de la imagen. Ensayo y rotación siguen pendientes.

Seguimiento #23: CouchDB 3.5.1 ejecutado desde capas verificadas en
aislación local. Cambio y reversión PASS, credencial retirada 401 y base
conservada 200. Pendiente ensayo Docker y Budibase D051.

Seguimiento #23: entrypoint aislado confirmó que cambiar solo el entorno
con INI persistente conserva el valor anterior. INI nuevo y reversión PASS
con datos sintéticos. Pendiente prueba conjunta Docker y Budibase D051.


## CT618 — preview CRM UI (#24, IN PROGRESS)

19/11/2026 Europe/Madrid. Traslado neutral, build y pruebas locales de
preview. API real desconectada. Pendientes Docker, proxy/TLS y lint heredado.
Sin despliegue. [Plan y evidencia](planes/CRM-UI-PREVIEW-PLAN.md).

Seguimiento #24: Nginx por digest, health, SPA, assets y API
bloqueada verificados en entorno aislado. Compose y TLS pendientes.

Seguimiento #24: Compose config real y proxy TLS local probado con acceso
anónimo 401, ruta autenticada 200 y API 503. Pendientes ejecución Compose,
idempotencia y TLS en el proxy definitivo. Sin despliegue.

Seguimiento #24: build y dos aplicaciones Compose reales PASS en VM
desechable. Mismo contenedor, inicio, imagen y health. API bloqueada.
Pendientes proxy y TLS definitivos. Sin despliegue en CT618.

Seguimiento #23: ensayo Docker CouchDB PASS en VM desechable.
Reversión y persistencia sintética verificadas. Réplica D051 en pruebas;
CT618 sin cambios.

Preflight #23: Budibase usa una URL autenticada persistida en /data/.env.
Rotación y reversión deben incluir esa tercera fuente. Sin cambios en CT618.

20/11/2026 Europe/Madrid. #23: réplica Budibase, CouchDB y Redis PASS
en cambio coordinado, login, segunda aplicación y reversión. Healthcheck
D051 PASS tras reversión. Rotación real pendiente; CT618 sin cambios.

20/11/2026 Europe/Madrid. #23: normalización privada de duplicados
probada con Compose y coherencia de los tres candidatos. Solo hay evidencia
localizada de copia histórica. Siguiente paso: respaldo actual y restauración
verificada en ventana operativa; parada antes de cambios en CT618.

20/11/2026 Europe/Madrid. #24: CT109 confirmado como proxy vigente.
Vhost separado versionado y probado con TLS de laboratorio. Pendiente
confirmar host, DNS y certificado para la ventana de publicación.
Sin cambios en producción.

20/11/2026 Europe/Madrid. #23 IN PROGRESS: snapshot CT618 y restauración
aislada CT9618 PASS, checksum, CouchDB, D051 y login sintético verificados.
CT9618 apagado y aislado. Runbook listo; rotación real pendiente de ventana
y OK. #24 pendiente de hostname, DNS y certificado concretos.
[Resultado y runbook](planes/CRM-CT618-SNAPSHOT-RESTORE-PLAN.md).

20/11/2026 Europe/Madrid. #23: rotación real DONE técnica, 35 s,
valor previo 401, D051 healthy, HTTPS 200 y segunda aplicación sin cambios.
Login humano y aceptación pendientes. #24 sin publicar, #36 diferido.
[Runbook y evidencia](planes/CRM-CT618-ROTATION-RUNBOOK.md).

## CRMAPI — contención en CT109 (#49)

20/11/2026, 09:49 Europe/Madrid. Tras el respaldo del vhost se aplicó Basic
Auth a /_svc/. /_svc/health permanece público. Solo POST a
/_svc/v1/intake/webform queda exento de Basic Auth y conserva X-Ingest-Secret.
TLS, contactos anónimo 401 y autenticado 200, ingesta sin token 401,
health 200 y login Budibase 200. Golden sintético de ingesta y snapshot
200, con UTM, formulario, historial y oportunidad verificados.
Los logs muestran dos IP públicas de titularidad pendiente de confirmar.
Continuar con el corte #24 manteniendo esta protección.

## CRM UI — corte directo aplicado (#24)

20/11/2026, 09:52 Europe/Madrid. Imagen 7082472b compilada y publicada
en CT618 con Compose. CT109 sirve la UI en el dominio original bajo Basic
Auth, conserva TLS, la protección de CRMAPI y la excepción de webform.
Rollback ensayado: Budibase volvió a 200 y contactos anónimo mantuvo 401.
Corte reaplicado. HTML autenticado 200, rutas UI anónimas 401, health 200,
webform sin token 401 y golden autenticado PASS. Budibase, CouchDB y
Redis siguen activos. Siguiente paso: ensayo aislado de GoTrue (#25).

### Hardening CRM CT109 (#49)

Cabeceras, CSP y límite del API de usuario aplicados y verificados el
20/11/2026. Chromium y ambas ingestiones verificados tras el cambio.
Continúan auditoría de API y controles del repositorio.

Auditoría CRM #49 en curso. [Resultados y pendientes](planes/CRM-HARDENING-AUDIT.md).

20/11/2026. Entradas #58 desplegadas; TLS, 401, ambos golden y alertas verificados. Continúa la revisión SQL y de cuerpos de #49.

#49 bloqueado tras tres intentos. API y UI #58 activos. [Evidencia de hardening](planes/CRM-HARDENING-AUDIT.md).

20/11/2026. #49 desplegado y verificado con 5 min sin FIRING relacionados. Siguiente #28.

20/11/2026. FormEntries #28 desplegado y verificado. Reencolado diferido en #62. Siguiente #29.

### Fase 7 — Relay compartido y aviso de contactos

20/11/2026 Europe/Madrid. [Infra-mail #69](../../services/infra-mail/README.md)
IN PROGRESS. Política de cuota verificada localmente con dos identidades.
Pendientes provisión IaC, ensayo SMTP con Mailpit, monitorización de cola y
entrega real. #68 depende del relay para producción. #31 mantiene como
requisitos la sustitución del aviso y el respaldo restaurado en aislamiento,
seguidos de 24 horas de observación antes de retirar los volúmenes.

20/11/2026 Europe/Madrid. #69, segunda ronda: DMARC confirmado en
dns1.nominalia.com. El plan Terraform dirigido a infra-mail muestra
únicamente alta de CT 632. Instalador y reglas de cola preparados;
reserva de IP, ensayo Mailpit, recarga de Prometheus y recepción real
pendientes. Mantener #68 detrás de #69.

20/11/2026 Europe/Madrid. #69, dirección LAN vía DHCP por decisión del
propietario. Plan acotado verificado con una alta y IPv4 DHCP. El ensayo
en VM desechable cubre autenticación, cuota y entrega a Mailpit.

20/11/2026 Europe/Madrid. El propietario limita infra-mail a correo de
negocio. CRMAPI y GoTrue son los consumidores iniciales. Alertmanager y
Grafana conservan su canal Telegram y su configuración. Proxmox 8.3 tiene
webhook nativo y un matcher activo hacia sendmail; su redirección a Telegram
se limita al enrutamiento de avisos de Proxmox.

20/11/2026 Europe/Madrid. #28–#30 verificados. #31 autorizado por etapas.
El [inventario y plan de retirada](planes/CRM-LEGACY-EXIT.md) exige verificar
#68, restaurar el respaldo final y observar 24 horas antes del borrado.

20/11/2026 Europe/Madrid. #68 desplegado con imágenes e7193974 tras migración de
PostgreSQL. Se verificaron acceso de administrador, configuración de avisos,
ambas ingestiones y aceptación SMTP de los dos mensajes de prueba. El rollback
del release conserva los estados previos de los tres servicios y del vhost.

20/11/2026 Europe/Madrid. #79. Confirmados el matcher activo hacia sendmail,
PVE 8.3 y el esquema nativo del webhook. El procedimiento prueba Telegram
antes de cambiar la ruta y guarda la configuración pública y privada.

20/11/2026 Europe/Madrid. #26. La única identidad autorizada es la del
administrador. Dry-run de GoTrue en producción sin cambios. Ensayo de
repetición tras un fallo parcial, cuenta deshabilitada y rol inesperado
sin duplicación ni elevación. La convivencia se canceló por decisión del
propietario y no constituye una prueba ejecutada.

20/11/2026 Europe/Madrid. #27. Ensayo aislado con Nginx y backends
sintéticos: candidato inválido rechazado, vhost previo recuperado, Budibase
200 y CRMAPI 401/200 según autenticación. La repetición no recarga Nginx.
El rollback real del corte quedó registrado en #52. El ensayo actual no
interviene el vhost JWT de producción.

## Sistenovo · Remediación de captación y CRM — IN PROGRESS

30/11/2026 Europe/Madrid, Fase 7. Plan maestro y conciliación de Lambda publicados para revisión. E2E con persistencia y auditoría autenticada requieren entorno y
roles de QA. El cambio de marca pasó smoke local y está en revisión.
Siguiente paso: preparar QA aislado y verificar atribución y CDK diff.
[Plan maestro](planes/SISTENOVO-REMEDIATION-PLAN.md).

30/11/2026, ronda de seguimiento Sistenovo. Se verificó la fuente pública
Amplify, el catálogo PostgreSQL y el diff de Lambda. R1 requiere QA real.
La corrección de checkout #120 y el diseño R2 #121 están en revisión.

30/11/2026, R2 implementado en cuatro PR separadas para revisión. Compose de QA
probado aislado en CT103, CI de #118 recuperado. Pendiente ruta TLS QA y
ejecución E2E real. [Plan maestro](planes/SISTENOVO-REMEDIATION-PLAN.md).

30/11/2026, Sistenovo R2. QA HTTPS desplegado en CT103 con relay y Gateway
exclusivos. Aceptación de 3 probes más 76 casos reales y 5 negativos.
R2 #109 y #126 en revisión. #118 abierta por consultas de dashboard fuera
del permiso del operador. [Plan](planes/SISTENOVO-REMEDIATION-PLAN.md).
## Fase 7 · Gobernanza de revisión · IN PROGRESS

3 de diciembre de 2026 (Europe/Madrid). #242 integró el modelo de revisión
independiente. 4 de diciembre: el propietario autorizó preparar la
[enmienda de independencia y worktree](planes/INDEPENDENT-REVIEW-GOVERNANCE-PROPOSAL.md),
publicada en [PR #268](https://github.com/eduardo152030/mailerblend-platform-infra/pull/268).
Siguiente paso: revisión de otra sesión y aceptación posterior del SHA final;
la propuesta no habilita su propia integración.

## Fase 7 · Ensayo infra-auth #186 en Actions — DONE

ADR-INFRA-AUTH-001 registrado en #236 y #184 cerrado. Dos ciclos sintéticos en runners hospedados
con 76 comprobaciones PASS, revisión reforzada y aceptación. #247 integrado. #185 conserva su dependencia del PASS de
#186 y #188 conserva los controles de corte productivo.
[Plan y reproducción](planes/INFRA-AUTH-REHEARSAL-186-PLAN.md).

## Fase 7 · infra-auth #185 — IN PROGRESS

#247 integrado y #186 cerrado con 76 comprobaciones PASS. CT639
propuesto; plan Terraform acotado con una creación, sin apply. El
repositorio externo NFS, su bind revisado y las ACL son guardas de
activación. [Plan #185](planes/INFRA-AUTH-185-PROVISIONING-PLAN.md).

## Fase 7 · infra-auth #185 — despliegue BLOCKED

#248 integrado en `8b7daf46`. Preflight confirma VMID y MAC de CT639
libres; falta un export externo fuera de PVE y confirmar DHCP/reserva.
Sin bind, plan final ni apply. [Evidencia y secuencia](planes/INFRA-AUTH-185-DEPLOYMENT-READINESS.md).
#187 sigue pendiente de la aceptación de #185.

## Fase 7 · CT639 alta aislada #185 — IN PROGRESS

#249 integrado. El propietario autorizó provisionar CT639 con DHCP y
persistencia local tras aceptar el SHA revisado y el plan. Backup
externo/PITR diferidos a #250; #188 conserva sus puertas.
[Alcance y aceptación](planes/INFRA-AUTH-639-ISOLATED-EXECUTION.md).

## Fase 7 · CT639 creado, servicio pendiente · IN PROGRESS

Apply de #185: un CT añadido; SSH y DHCP verificados. El runtime
aislado y la aceptación en vivo siguen pendientes. [Evidencia](planes/INFRA-AUTH-639-ISOLATED-EXECUTION.md). #187 aún no abierto a ejecución.

## Fase 7 · CT639 runtime y monitorización #185 — IN PROGRESS

3 de diciembre de 2026, Europe/Madrid. Despliegue aislado y pruebas de
autenticación PASS; Prometheus y Grafana Fleet/Details PASS; segunda
aplicación sin recreaciones ni recargas. El propietario confirmó la
recepción de las notificaciones Telegram FIRING y RESOLVED.
Plan de Notes aprobado por el propietario para aplicar solo la descripción
de CT639, sujeto a verificación del hash y vigencia. #187 se ejecuta tras cerrar #185.
[Evidencia del alta](planes/INFRA-AUTH-639-ISOLATED-EXECUTION.md).

## Fase 7 · #185 DONE · #187 IN PROGRESS

3 de diciembre de 2026, Europe/Madrid. PR #257 integrado en
`dad5a41aae87404c34d14560cf24fb2dc63d36b0`. Recepción Telegram confirmada.
Plan exacto de Notes aplicado con un cambio de descripción. PVE confirmó
el contenido y Terraform dirigido devolvió cero cambios de recursos y
outputs. Issue #185 cerrado. En #187 se ejecutaron pruebas sintéticas en
CT639, CRMAPI, recuperación por Mailpit y sondas de Dex y Outline.
[Resultados y criterios pendientes](planes/INFRA-AUTH-187-CONSUMER-VALIDATION.md).

## Fase 7 · #187 validación de consumidores — IN PROGRESS

4 de diciembre de 2026, Europe/Madrid. Pasaron el proxy candidato en
CT639, recuperación Mailpit, STARTTLS autenticado y autorización del
remitente en CT632, regresión Outline con sesión y documento, y el
harness de ownership/roles de #186. Alerta funcional FIRING/RESOLVED
confirmada en Telegram por el propietario, que aceptó CRM y Outline.
Entrega SMTP externa NOT VERIFIED. Pendiente integrar el PR de evidencia.
[Resultados #187](planes/INFRA-AUTH-187-CONSUMER-VALIDATION.md) ·
[Solicitud de autorización #188](planes/INFRA-AUTH-188-AUTHORIZATION.md).


## Fase 7 · #187 DONE · #188 BLOCKED para corte

4 de diciembre de 2026, Europe/Madrid. #187 cerrado tras integrar #258.
#188 tiene candidatos de proxy, perfil de GoTrue y transferencia reversible.
Pendientes recuperación aplicable, reserva DHCP y flujos, consumidores
externos y EVA, aprovisionamiento y sonda privada. La parada selectiva
de GoTrue legado y la ventana siguen pendientes de aprobación.
[Preflight y procedimiento](planes/INFRA-AUTH-188-CUTOVER.md).


## Fase 7 · #188 ejecución autorizada al pasar las puertas

4 de diciembre de 2026, Europe/Madrid. #265 integrado en
`cfba2468dc613a0cf4089851b9e095d16870c065`. El propietario autorizó el
stop acotado, la salvaguarda puntual y ambas direcciones de transferencia,
con SMTP externo NOT VERIFIED. DHCP de CT639 sin reserva confirmado.
La sonda y el aprovisionamiento requieren revisión del cambio posterior.
El corte sigue bloqueado por direccionamiento estable, verificación de
flujos, dependencias externas y recuperación comprobada.
[Procedimiento y evidencia](planes/INFRA-AUTH-188-CUTOVER.md).

## Fase 7 · #188 plan dirigido de red estática CT639

4 de diciembre de 2026, Europe/Madrid. El propietario autorizó
192.168.1.75/24 estática y aceptó el riesgo residual de conflicto al
no cambiar el servidor DHCP. ARP y PVE comprobaron la MAC del único
respondedor y no encontraron duplicados en el inventario vivo de PVE.
Terraform propone un único update in situ de inicialización de red
de CT639. Pendientes revisión, CI, aprobación del plan exacto y
verificación en vivo antes de retomar el corte.
[Preflight y procedimiento](planes/INFRA-AUTH-188-CUTOVER.md).

## Fase 7 · #188 corte ejecutado, observación PASS

4 de diciembre de 2026, Europe/Madrid. CT639 quedó con IP estática
192.168.1.75/24, Terraform converge. Tras una reversión verificada del
primer intento, el reintento reconcilió auth y CT109 quedó apuntando
a CT639. GoTrue legado detenido y NOLOGIN. CRM, EVA, sonda privada y
transporte SMTP PASS. SMTP externo NOT VERIFIED, riesgo aceptado.
Treinta minutos y contrato público final PASS. Pendientes aceptación final
e integración de evidencia antes de #189.
[Resultados #188](planes/INFRA-AUTH-188-EXECUTION.md) ·
[Preparación #189](planes/INFRA-AUTH-189-RETIREMENT.md).


## Fase 7 · #188 DONE · #189 retirada acotada IN PROGRESS

4 de diciembre de 2026, Europe/Madrid. #188 aceptado y cerrado tras
integrar #270. CT639 es la autoridad productiva. La custodia privada
verificó la salvaguarda existente. El candidato #189 mueve la activación
legado a recuperación, conserva esquema NOLOGIN, imagen y volúmenes,
y prepara Notes de CT639 con cambio de descripción únicamente.
Pendientes revisión/CI/aprobación exacta y verificación de retirada.
[Procedimiento #189](planes/INFRA-AUTH-189-RETIREMENT.md).

## Fase 7 · EPIC #183 y #189 DONE

4 de diciembre de 2026, Europe/Madrid. PR #271 integrado en
`e070a79c4862a650b5362ef9d455a8bcd72d36e8`. GoTrue legado retirado
sin pérdida de esquema, imagen, volúmenes o copias. CT639 es el único
escritor. Las comprobaciones finales de CRM, EVA, Outline, QA, CT632,
Grafana y sonda privada pasaron. Terraform dirigido sin cambios.
Entrega SMTP externa NOT VERIFIED con riesgo aceptado. Custodia
en almacenamiento privado existente; guardia Infraestructura/PVE/CRM.
[Resultados #189](planes/INFRA-AUTH-189-RETIREMENT.md).

## Fase 7 · Rotación de cuenta SMTP upstream de CT632 · IN PROGRESS

04/12/2026 Europe/Madrid. El proveedor aceptó TLS 1.3, AUTH y el remitente
interno en una prueba sin mensaje. Rotador y reversión preparados. El
propietario autoriza la operación en CT632. Pendientes revisión independiente,
aceptación del SHA, ensayo Mailpit y verificación productiva. La prueba
externa requiere un destinatario controlado autorizado.
[Plan](planes/CT632-UPSTREAM-ROTATION-PLAN.md).

## Fase 7 · Traducción de remitente externo CT632 · DONE

04/12/2026 Europe/Madrid. PR #284 integrado y cambio aplicado solo en CT632.
Recepción externa confirmada con From y Return-Path nuevos. SPF, DKIM, DMARC
y autenticación compuesta PASS. El mensaje llegó a correo no deseado
(SCL 5, dest:J, BCL 0), limitación residual sin causa atribuida. La revisión
de referencias legadas se completó en solo lectura. El relay sigue con la
configuración aceptada.
[Plan y evidencia](planes/CT632-SENDER-TRANSLATION-PLAN.md).

## Fase 7 · CT614 DECOMMISSIONED · PRODUCTION VERIFIED

8 de diciembre de 2026. PR #321 y #322 MERGED. Backup completo/off-host con
SHA-256 coincidente, CT90614 restaurado detenido/aislado y archivos legibles.
CT109 devuelve 410 solo en rutas retiradas y conserva CT617. Prometheus sin
targets ni alertas CT614, CT615/CT617 UP; dashboards provisionados sin reinicios.
Terraform Apply: 0/0/1, solo CT614; VMID 614 ausente de PVE/state y segundo Plan
sin cambios. [Resultado y evidencia](CT614-PRODUCTION-RESULT.md). Cierre documental
y notificación final se registran en el PR de cierre y en issue #320.


## Fase 7 · CT614 retirada permanente · PREPARACIÓN LOCAL; producción PENDIENTE

8 de diciembre de 2026 (Europe/Madrid). [Issue #320](https://github.com/eduardo152030/mailerblend-platform-infra/issues/320)
· [PR #321](https://github.com/eduardo152030/mailerblend-platform-infra/pull/321)
· [plan vigente](planes/CT614-DECOMMISSION-PLAN.md). Rama `ops/ct614-decommission`,
worktree `/home/jainer/work/mailerblend-platform-infra-ct614-decommission`.
El Product Owner aprobó la retirada permanente; la ejecución productiva requiere gates separados.

Inventario activo reconciliado a 16 LXC, targets y reglas CT614 retirados, receta compartida
CT615 preservada y dashboards regenerados. Existe candidato CT109 que devuelve 410 solo
en rutas CT614 y conserva CT617 `/orbit/*`. Terraform Plan privado contra state vigente:
0 altas, 0 cambios, 1 destrucción, exclusivamente CT614; no aplicado. Backup D044 histórico
verificado, pero se exige nuevo vzdump completo, copia off-host y ensayo aislado antes del destroy.
La sesión que completa esta implementación no puede emitir la siguiente revisión independiente.
Siguiente paso: revisión independiente del nuevo SHA, aceptación exacta de merge y autorizaciones
separadas para backup/ensayo, CT109/Prometheus y destrucción Terraform.


## Fase 7 · Mac–WSL Qwen4 · ACCEPTED / REVIEW PENDING

8 de diciembre de 2026 (Europe/Madrid). [Issue #312](https://github.com/eduardo152030/mailerblend-platform-infra/issues/312) · [PR #313](https://github.com/eduardo152030/mailerblend-platform-infra/pull/313) · [evidencia Qwen4](evidence/mac-wsl-remote-ai-2026-12-08/QWEN4-SYNC.md). Owner: health/auth/Qwen4/chat PASS. Ejecución secuencial MCA CLI, OpenCode Read y tarea aislada PASS: Read ×3, Write ×1, Bash ×1, archivos de escritura/comando verificados por bytes y solo contenido text. Conflictos de roadmap resueltos por unión sin perder cambios de `main`. Comercial/Codex y Mac sin cambios; VS Code GUI NOT_TESTED. Pendientes regresión final, revisión independiente y merge ya autorizado condicionalmente por PO; #312 se cierra tras el merge.

## Fase 7 · Mac–WSL Remote AI · IN PROGRESS

7 de diciembre de 2026 (Europe/Madrid). [Issue #312](https://github.com/eduardo152030/mailerblend-platform-infra/issues/312) · [plan](planes/MAC-WSL-REMOTE-AI-PLAN.md) · [aceptación](evidence/mac-wsl-remote-ai-2026-12-07/ACCEPTANCE.md). `mac-ai 1.0.0` y OpenCode `1.19.6` instalados en WSL real. Chat, agente, permisos, sesiones, paths, terminal nueva y rollback: 34/34 PASS; 12/12 tests locales. Sin cambios Mac/Cline, SSH, túneles ni credenciales expuestas en artefactos. Riesgos residuales: HTTP LAN sin cifrar, controles de aplicación no sandbox y clave preexistente en historial local. Outline pendiente por falta de credencial autorizada. Siguiente paso: PR y revisión independiente reforzada; merge bloqueado hasta aceptación del SHA final.

# Fase 7 · #314 Agent Notifications · DONE

`OWNER_ACCEPTANCE_PASS`: confirmación humana del PO para Telegram 4430 y documento 4431. Producción saludable, outbox sin pendientes, n8n activo y Prometheus UP. Issue #314 cerrado; #316 y Outline continúan seguimiento independiente. [Evidencia final](evidence/2026-12-08-agent-notifications-owner-acceptance.json).



# Fase 7 · #314 Agent Notifications · PRODUCTION_DEPLOYED / OWNER_ACCEPTANCE PENDING

8 de diciembre de 2026. CT622 API+PostgreSQL+worker saludables, CT619 workflow activo y CT610 target UP. Backup/restauración/copia cifrada PASS. Informe productivo real DELIVERED a la configuración propietaria verificada `Blazer1x`: Telegram 4430 y documento 4431. Outbox sin pendientes. Issue #314 no se cierra hasta confirmación de recepción y aceptación PO. #316 sigue abierto; Outline pendiente. [Evidencia](evidence/2026-12-08-agent-notifications-production-deployed.json).



# Fase 7 · #314 AI Agent Notifications · MERGED / READY_FOR_PRODUCTION_DEPLOYMENT

8 de diciembre de 2026 (Europe/Madrid). Merge PR #315: `0c9097fd701bf4f24d672ca5a7fd37cc94bd6ba5`, árbol idéntico al aprobado. Producción **NOT DEPLOYED**. Issue #314 permanece abierto hasta aceptación productiva y confirmación humana.

Preparación sin escrituras productivas: inventario CT622/619/610, CLI y secretos locales Cline/Kimi 0600, paquete de fuente verificado. Gates antes de apply: owner Telegram explícito, N8N_API_KEY, autorización CT622/619/610; después backup restaurable, imagen SHA, migración, workflow inicialmente inactivo y Prometheus. [Runbook productivo](../runbooks/AGENT-NOTIFICATIONS-PRODUCTION.md). Codex/OpenCode quedan en #316; Outline sigue BLOCKED por identidad Content Agent autorizada.



# Fase 7 · #314 Review 01 · QA completada; re-revisión pendiente

8 de diciembre de 2026 (Europe/Madrid). Los doce hallazgos P1/P2 quedan corregidos y con regresiones en PR #315. Matriz: [review-01](planes/AI-AGENT-NOTIFICATIONS-REVIEW-01.md).

**29 pruebas locales PASS; 16/16 herméticas CT637 PASS; 503 webhook+CLI PASS.** Recovery/fencing, rate concurrency, 5xx ambiguos, body streaming, redacción, readiness/métricas, n8n status, intención persistente, contrato, fragmentación, informes y despliegue reproducible incluidos. Sin nuevas entregas reales ni cambios productivos; otros proyectos QA preservados. Recepción humana del informe/fragmentos anterior confirmada por PO.

Pendientes: paquete/CI final, revisión independiente del SHA definitivo, Outline con identidad autorizada y autorizaciones de merge/despliegue.


# Fase 7 · #314 AI Agent Telegram Notifications · QA DONE; producción BLOCKED

7 de diciembre de 2026 (Europe/Madrid). [Issue #314](https://github.com/eduardo152030/mailerblend-platform-infra/issues/314),
[PR #315](https://github.com/eduardo152030/mailerblend-platform-infra/pull/315) y [plan](planes/AI-AGENT-TELEGRAM-NOTIFICATIONS.md).
Gateway n8n + outbox/worker EVA + CLI + regla 17 implementados en rama candidata. CT637 conserva los proyectos existentes y añade seis contenedores propios `agent-notifications-qa`.

14 unitarias PASS, 11/11 herméticas PASS y 6/6 pruebas reales `[TEST]` DELIVERED (IDs 4420–4429; documento 4425). No se expusieron token/chat; secreto real temporal eliminado, mock/destino sintético restaurados y outbox sin pendientes. Evidencias: [hermética](evidence/2026-12-07-agent-notifications-qa-hermetic.json), [real](evidence/2026-12-07-agent-notifications-qa-real.json).

Sin despliegue productivo, merge, DNS ni proxy. PlantUML render validado. Outline BLOCKED por ausencia de clave de agente con escritura. Siguiente: revisión independiente reforzada del SHA final de PR #315, publicación documental y decisiones de integración/despliegue separadas.


## Fase 7.4 · SSH Operator Access Gate · IN PROGRESS

4 de diciembre de 2026 (Europe/Madrid). [Issue #301](https://github.com/eduardo152030/mailerblend-platform-infra/issues/301)
· [PR #302](https://github.com/eduardo152030/mailerblend-platform-infra/pull/302)
· [runbook canónico](../runbooks/NEW-LXC-PROVISIONING.md). Rama `feat/lxc-operator-ssh`, worktree
`/tmp/mailerblend-lxc-operator-ssh`, base de la ronda
`8d926ea11d8ee32b97e308f23e7ee19f587e604a`.

Implementación local revisable con auditoría SSH de solo lectura y activación
condicionada al recibo de la estación designada. 86 pruebas PASS, una omitida
por falta de binarios PostgreSQL 16 desechables. Ambos planes mock dieron
1 alta, 0 cambios y 0 destrucciones. Sin conexiones a PVE, cambios de
producción ni cambios en el SSH real del propietario. D063 conserva su cierre
histórico. Outline pendiente de credencial de alcance acotado y revisión del
procedimiento. Próximo paso: revisión independiente y autorización separada
para un alta de ensayo y su aceptación desde la estación designada.

5 de diciembre de 2026 (Europe/Madrid), ronda `review-01` sobre
`4e0595a5d3a2193336ff29bb5c40a5f6953a014e`.
[Revisión independiente](https://github.com/eduardo152030/mailerblend-platform-infra/pull/302#pullrequestreview-6198031313).
Correcciones locales para revocar intentos obsoletos, verificar los pins
persistentes del alias y reutilizar la interfaz de gestión de `net0`.
89 pruebas PASS y una omitida por falta de binarios desechables PostgreSQL 16.
Dos planes mock PASS, ambos 1 alta, 0 cambios y 0 destrucciones. Sin acceso a PVE,
apply, cambios de CT ni escrituras en el SSH real. El issue permanece abierto
hasta el ensayo autorizado desde la estación, la auditoría viva y la aceptación
documental en Outline. Retirar la copia de entrada no versionada tras la
aceptación. Próximo paso: revisión independiente del nuevo SHA.

5 de diciembre de 2026 (Europe/Madrid), ronda `review-02` sobre
`b6bde169a03d6fee88194ff9bcc31440b210d6a8`.
[Segunda revisión independiente](https://github.com/eduardo152030/mailerblend-platform-infra/pull/302#pullrequestreview-6198146091).
El activador de CT610 exige una respuesta de la sesión SSH en curso y coteja
los targets del CT y la regla con los candidatos del intento vigente.
92 pruebas locales PASS y una omitida por falta de binarios PostgreSQL 16
desechables. Regresiones de recibo revocado, replay, Blackbox, regla y rollback
PASS. La prueba de sesión usó un proceso local. Sin acceso a CT610/PVE,
apply ni cambios de SSH. Siguiente paso: revisión independiente del nuevo SHA.
El issue #301 sigue abierto para la aceptación operativa.


## Fase 7 · LSS · recuperación n8n IN PROGRESS

5 de diciembre de 2026 (Europe/Madrid). #287, #303, #288, #289, #307, #294 y #304 integrados.
Migración 30 y CRM `4ccfe1d7` desplegados en CT637. Primer E2E real
n8n→CRM PASS: execution 8, replay con el mismo lead/batch, Gemma real y
lead visible en Chromium. #308 corregido y ensayado en PostgreSQL desechable;
pendiente revisión independiente. #306 conserva activación autónoma HOLD.
[Estado y evidencias](planes/LSS-N8N-CRM-173.md).

5 de diciembre de 2026 (Europe/Madrid). Persistencia n8n preparada contra
mock desechable. Contrato, replay, duplicado y errores verificados localmente.
E2E pendiente de #289 revisado y desplegado. La carga autónoma CT630 queda
pendiente de autorización. [Ronda #173](planes/LSS-N8N-CRM-173.md).

4 de diciembre de 2026 (Europe/Madrid). HTTPS privado activo para LSS
en CT637 y CT109, Route 53 INSYNC. n8n abre autenticado en Chromium.
Ejecución manual 4 PASS con Gemma real, 40,641 s de inferencia y cero
acciones externas nuevas. Ventana cerrada tras drenar el socket.
CRM HTTPS con login GoTrue y Leads 200, Dashboard y Knowledge Base 500.
#295–#298 integrados. Siguiente paso: persistencia y replay tras corregir
los hallazgos de #286 y #289 entregados a Kimi.
Acceso final: cuenta propietaria compartida de QA en n8n y cuenta
personal editora en CRM; credenciales entregadas fuera de Git.
[Evidencia del transporte y handoff](planes/LSS-CT630-TRANSPORT-PLAN.md).

5 de diciembre de 2026 (Europe/Madrid). El propietario autorizó la
preparación y prueba aislada del piloto de inferencia bajo demanda.
El candidato conserva el transporte cifrado, añade el supervisor CT630
y el broker PVE de perfil fijo, con reserva persistente y reversión.
La activación requiere SHA revisado, autorización final y evidencia de
exclusión de cargas competidoras. El candidato CRM real fue instalado y validado
en execution 8; el workflow permanece inactivo y la ventana se cerró tras drenar.
[Plan de piloto](../../services/infra-sistenovo-qa/lss/inference/transport/on-demand/README.md).

La primera demostración n8n–CRM terminó PASS con replay y lead/batch reales.
#289 y #307 se integraron tras revisión y autorización exactas. #306 conserva
wake con preservación de propiedad; su activación sigue HOLD hasta cobertura
demostrable del consumidor directo CT631 y del resto del ingreso de modelos.

El listener candidato integra cola persistente y despacho asíncrono WAIT, pero
la frontera de ingreso compartido, la admisión conjunta y el cierre de bypass
siguen pendientes de pruebas y autorización antes de cualquier activación.


## Fase 7 · #278 CPU CT637 · DONE

4 de diciembre de 2026 (Europe/Madrid). [PR #279](https://github.com/eduardo152030/mailerblend-platform-infra/pull/279),
SHA revisado `1ee8e5b0` y merge `ece4da8b` con árbol idéntico. La
[revisión independiente reforzada](https://github.com/eduardo152030/mailerblend-platform-infra/pull/279#issuecomment-7409177567)
y la aceptación explícita del propietario precedieron al apply acotado.

CT637 publica una única serie CPU cgroup v2 con capacidad/contrato válido 4,
`collector_success=1`, frescura <=45 s, `node_textfile_scrape_error=0` y CPU
percent presente. Grafana Fleet/Details PASS con 4 cores, 6 GiB y 24 contenedores
activos. `LxcCpuCollectorInvalid` salió de Alertmanager y Telegram aceptó el
RESOLVED sin nuevos fallos; la recepción humana no queda acreditada por la API.

Estabilidad 600 s/21 muestras y segunda ejecución sin escrituras de configuración
ni recreaciones: PASS. Se conservaron IDs, imágenes, arranques, estados y los seis
volúmenes de Sistenovo, LSS, rehearsal y monitorización; CT637, Docker y
containerd no se reiniciaron. Backup completo verificado en
`/opt/ct637-monitoring/.rollback/cpu-20261204T105414Z`. Sin cambios de targets,
reglas, umbrales, aplicaciones ni otros CT. [Issue #278](https://github.com/eduardo152030/mailerblend-platform-infra/issues/278)
y [plan/evidencia](planes/CT637-MONITORING-PLAN.md).


## Fase 7 · Output local reasoning-content · PROPUESTA

4 de diciembre de 2026 (Europe/Madrid). [PR #272](https://github.com/eduardo152030/mailerblend-platform-infra/pull/272)
amplía `terraform/proxmox/.gitignore` para ignorar todo `reasoning-content/`,
conservando evidencias y worktrees. Patrones anidados, ausencia de archivos
rastreados y documentación normal no ignorada: PASS. [Plan](planes/REASONING-CONTENT-GITIGNORE.md).
Siguiente: revisión independiente antes de integrar. Sin cambios de runtime.


## Fase 7 · CT637 Official Shared QA Environment · PROPUESTA

4 de diciembre de 2026 (Europe/Madrid). El propietario autorizó preparar la
oficialización de CT637 como entorno QA compartido y el
[runbook único](../runbooks/CT637-SHARED-QA.md). La lectura estricta verificó
Sistenovo, LSS integrado, rehearsal y monitorización activos; no acredita por sí
sola aceptación funcional. [Plan](planes/CT637-SHARED-QA-OFFICIALIZATION.md).
[PR #269](https://github.com/eduardo152030/mailerblend-platform-infra/pull/269).
Siguiente paso: revisión independiente y aceptación exacta del SHA
final antes de integrar. Sin cambios de runtime, AWS, CT637 ni Wave 3.


## Reglas AWS y QA CT637 — cambio documental

02/12/2026 (Europe/Madrid), Fase 7. Reglas 12 y 13 incorporadas junto a sus
referencias en `AGENTS.md`. Validación limitada a enlaces, contenido y diff;
sin operaciones en AWS, cambios en CT637 ni pruebas de aceptación, por tratarse
de documentación. [Plan](planes/CLINE-AWS-CT637-RULES-PLAN.md).


## sGTM Sistenovo — loader propio y sonda DONE

01/12/2026. El PR web #6 se publicó mediante Amplify #85. Blackbox exige
HTTP 200 en la ruta exacta del loader. CT638 tiene cinco targets UP,
tres sondas y datasource Grafana verificado.
[Plan](planes/CT638-MONITORING-PLAN.md).


## CT637 — Topología Sistenovo QA publicada en Outline

03/12/2026 (Europe/Madrid), Fase 7. Documento en Sistenovo con Draw.io
reabierto tras recarga, PNG y fuente PlantUML verificados. Incluye la
referencia protegida de Basic Auth del runner Chromium. Revisión 9: propósito,
equivalencia funcional y casos de uso antes de la topología. Siguiente paso:
revisión del propietario. [Plan y evidencia](planes/CT637-KNOWLEDGE-TOPOLOGY-PLAN.md).


## LinkedIn Stealth Sourcing Wave 2 — CT637 QA preparación local; despliegue BLOCKED

03/12/2026 (Europe/Madrid). Lectura estricta sobre PVE/CT637 y Prometheus confirma
el estado desplegado Sistenovo: 10 contenedores QA + cAdvisor, PostgreSQL 16.16,
atribución/offline y volumen `sistenovo-crm-qa_qa_postgres` conservados. CPU/RAM/
swap/disco coinciden con inventario; hay 8,9 GiB libres. La ventana Prometheus
disponible es de 48 puntos horarios: máximo 0,0823 cores, ~567 MiB RAM y ~12 MiB
swap. Backups manuales locales existen, pero no schedule/off-host/restore actual.

**CT637 QUALIFIED SUBJECT TO RESOURCE EXPANSION.** Profile B 4 vCPU/6 GiB/2 GiB
swap/30 GiB es la recomendación mínima, no un cambio aprobado. Faltan aislamiento
IPv4/IPv6/DOCKER-USER, builds/SBOM #192, backup/restore y aceptación Wave 1/Sistenovo.
#245 ya tiene endpoint candidate con mocks locales, pendiente de revisión/integración.

La rama `feat/lss-wave2-ct637-qa` añade preservación, lifecycle guardado, mocks,
observabilidad y runbooks; 16 tests locales PASS, sin Docker Engine local. El plan
Profile B tiene plan reconciliado 0 add/1 in-place change/0 destroy con el state
autoritativo y tags preservados; apply/resize siguen no autorizados. Disco usa receta
guardada separada, nunca shrink.
#253 resuelve la fixture #246 localmente; integración temporal #244+#246: 60 passed,
0 skipped. No se ejecutó apply, resize, despliegue, migración, reinicio, cambio de
CT109/CT610 ni actividad externa. #192/#240 abiertos;
[PR #252](https://github.com/eduardo152030/mailerblend-platform-infra/pull/252)
publicado para revisión, sin merge ni despliegue.
[Plan](planes/LSS-WAVE2-CT637-QA.md) ·
[arquitectura](../projects/linkedin-stealth-sourcing/LSS-QA-ARCHITECTURE.md).


## Fase 7 · Infra-auth #184 — IN PROGRESS

3 de diciembre de 2026 (Europe/Madrid). [ADR aprobada y hallazgos](planes/INFRA-AUTH-ADR-PROPOSAL.md).
Catálogo vivo sin dependencias SQL cruzadas detectadas en los controles
ejecutados. La arquitectura está aprobada. La continuidad requiere el
ensayo sintético autorizado tras el cierre de #184. Siguiente paso: #186,
restauración aislada; aprovisionamiento permanente pendiente.

## Fase 7 · Auditoría crm-auth e infra-auth — diagnóstico DONE, implementación TODO

3 de diciembre de 2026 (Europe/Madrid). Producción confirma GoTrue en CT618
con PostgreSQL local y Dex independiente para Outline en CT633. El
[diagnóstico](planes/INFRA-AUTH-EXTRACTION-AUDIT.md) recoge evidencia de solo lectura,
dependencias y riesgos de continuidad. La dirección arquitectónica está
aprobada. La ejecución productiva queda pendiente de autorización. Siguiente paso: ADR de alcance, comprobación
del esquema auth y restauración en aislamiento.
[PR #182](https://github.com/eduardo152030/mailerblend-platform-infra/pull/182) · [Epic #183](https://github.com/eduardo152030/mailerblend-platform-infra/issues/183) · [ADR #184](https://github.com/eduardo152030/mailerblend-platform-infra/issues/184).

## LinkedIn Stealth Sourcing — Wave 1 listo para revisión local

03/12/2026. Wave 0 DONE: main `06e45713a02c3f1d6829035c815de213809bf7dc`.
CRM integrity local: import sin falsos INVITE, reconciliación evidence-preserving,
estados separados, aprobaciones autenticadas/atomicas y ledger USER_REPORTED/
UNVERIFIED append-only. 13/13 tests sintéticos socket-only PASS, incluida fixture 67,
controles legítimos/ambiguos, concurrencia, rollback guard e interrupción. Sin despliegue.

CT620 security local en rama independiente: enrichment token fail-closed, health
mínimo, browser Compose default-off y policy checker; 7/7 tests PASS. Namespace nft
INPUT/FORWARD/idempotencia/rollback PASS; Docker NAT/IPv6 runtime BLOCKED. #230/#231
y CRM issues quedan abiertos; regla 06 exige revisión independiente separada y high-risk PO.
QA y aceptación. #216 OPEN; governance #243 OPEN. PRs #244/#245 en revisión local.
Producción sin cambios/BLOCKED.


## LinkedIn Stealth Sourcing — target manual-only aprobado; release BLOCKED

03/12/2026. Decisiones PO-01…05 registradas en cinco ADR. AS-IS sin cambios:
CT620 conserva enrichment autorizado y linkedin-worker se retira en #238; n8n se
limita a research/enrichment/qualification/drafts/reminders, sin LinkedIn browser,
invitaciones, mensajes ni retries externos. Aprobación = AWAITING_MANUAL_ACTION;
reporte humano = USER_REPORTED/UNVERIFIED. CT637 es candidato QA condicionado a
#240, no autorización de provisión/reuso. Backup objetivo: diario, RPO24/RTO4,
retención 30 días y restauración cronometrada.

GitHub verificado: 51 issues abiertos, 50 activos más #216 SUPERSEDED pendiente;
P0=10/P1=34/P2=7 (activos P2=6), padres/dependencias/comentarios sin errores y
sin cierres/ciclos. [PR #237](https://github.com/eduardo152030/mailerblend-platform-infra/pull/237)
continúa como entrega documental. Siguiente: quality gates, revisión independiente
y merge PO; no implementación, despliegue, activación ni outreach ejecutados.


## LinkedIn Stealth Sourcing — auditoría y backlog DONE local; release BLOCKED

03/12/2026 (Europe/Madrid). Snapshot auditado `c0a2f46d`; rama documental basada
en `f56f64bf`. Tres CT y dependencias inventariados sin escrituras. Estado real:
67 leads NEW/67 falsos intentos de invitación completada, cero timestamps de
invitación y cero aprobaciones/conversaciones/outcomes; 11 workflows n8n inactivos
y cero ejecuciones; workers saludables solo a nivel proceso. Scoring, clasificación,
aprobación, autenticación de workers, presupuestos, recuperación, Cal.com y
conversión a oportunidades conservan brechas verificadas.

GitHub verificado: root #173; Epics #174–#181; 48 issues independientes con
etiquetas, padres y `blocked_by` nativos (P0 10, P1 32, P2 6, P3 0). Se reutilizan
#31/#65 sin cerrar historia. [Índice y grafo](../projects/linkedin-stealth-sourcing/GITHUB-BACKLOG.md).
[Plan](planes/LINKEDIN-STEALTH-SOURCING-AUDIT.md) ·
[PR #237](https://github.com/eduardo152030/mailerblend-platform-infra/pull/237).
Siguiente: revisión del PR documental,
decisiones PO #190/#225/#231 y revisión de implementación. No se autoriza ni
declara despliegue, activación, outreach, merge o aceptación de producción.


## CT101 — Migración de Docmost a Outline — DONE

03/12/2026 (Europe/Madrid). Cierre editorial y visual de la Fase 7 con 92
páginas conservadas y verificadas en Chromium, nueve índices en diez
colecciones privadas, 27 relaciones de jerarquía y seis PNG verificados por
SHA-256. Los 26 bloques del inventario gráfico corresponden a 21 Draw.io,
cuatro PlantUML y un bloque vacío conservado. Se eliminaron exclusivamente
los dos borradores vacíos autorizados. CT101 sigue en servicio.
[Plan y evidencia](planes/CT101-DOCMOST-OUTLINE-MIGRATION.md) ·
[PR #172](https://github.com/eduardo152030/mailerblend-platform-infra/pull/172).

## CT633–635 · Rendimiento — piloto gzip CT634 DONE técnico

03/12/2026 (Europe/Madrid), Fase 7. Baseline autenticada sin escrituras:
documento Outline mediano 873 ms/LCP 964 ms, sin motivo para escalar CT633;
CT635 render 26 ms. Recreación autorizada solo de `infra-diagrams-gateway-1`:
`nginx -t`, salud y gzip PASS. Bundle externo 2,88 MB (−74,1%), segunda
aplicación `Sin cambios Nginx`; Draw.io wall −38,7% y LCP −17,3% en tres
muestras, no test de carga. `files.create` 200 y ambas figuras editables tras
recarga. PlantUML `unchanged`, revisión 18, PNG/fuente válidos; línea SHA256
restaurada tras edición nativa conservando el exterior. Draw.io y cAdvisor
permanecen `Up 12 days`; no hay otros cambios, probes, recursos ni Terraform.
[Plan](planes/CT633-635-KNOWLEDGE-PERFORMANCE-PLAN.md) ·
[runbook](../runbooks/KNOWLEDGE-PLATFORM-PERFORMANCE.md) ·
[evidencia](evidence/2026-12-03-knowledge-gzip-result.json).
Siguiente: autorización separada para instrumentación CT633/probes.


## Fase 7 · Plataforma de conocimiento — Regla 16 DONE

4 de diciembre de 2026, 16:23:25 (Europe/Madrid). La [regla 16](../../.clinerules/16-centralized-knowledge-documentation.md)
quedó integrada en `main` y verificada desde `AGENTS.md`. El propietario
aceptó los riesgos residuales y las condiciones de adopción tras la
[revisión independiente reforzada](https://github.com/eduardo152030/mailerblend-platform-infra/pull/291#issuecomment-7415717623)
del SHA `bcda59c17954167c57d236fb72534a93f8b4cf67`.
[PR #291](https://github.com/eduardo152030/mailerblend-platform-infra/pull/291) ·
[squash `a657ad06`](https://github.com/eduardo152030/mailerblend-platform-infra/commit/a657ad06e198aeb6ea2dbc73aa44337cfc54aca9) ·
[issue #290 cerrado](https://github.com/eduardo152030/mailerblend-platform-infra/issues/290).
El alcance fue documental en Git y GitHub. Próximo paso: aplicar la regla
en los encargos documentales que correspondan, según su autorización.

## Sistenovo · L4 despliegue comercial DONE · activación pendiente

## Plataforma de conocimiento — E2E de Outline, Draw.io y PlantUML DONE técnico

02/12/2026 (Europe/Madrid), Fase 7. Documento sintético único en Welcome,
UUID `14b33e83-3218-402a-bad1-4d298264e459`, conservado para revisión.
Login Dex `/home`, popup Draw.io autoalojado, rectángulo y elipse tras recarga
y reapertura, SVG/PNG por CT635 y lectura de PNG/fuente: PASS. Publicaciones
repetidas sin cambio de revisión ni adjuntos; revisión final 15. Los ocho nodos
vacíos dejados por sondas se retiraron conservando el exterior y el Draw.io real.
Sin cambios de permisos, infraestructura, otras páginas ni issues #94–97.
[Plan](planes/CT633-635-KNOWLEDGE-PLATFORM-PLAN.md) ·
[evidencia](evidence/2026-12-02-knowledge-e2e-result.json) ·
[Content Agent](../runbooks/knowledge-platform/CONTENT-AGENT.md).
La guía define 31 preguntas previas, taxonomía por proyectos, decisiones por
dominio y el flujo híbrido API para contenido/PlantUML y navegador para Draw.io.
03/12/2026, review-02. El subcomando `prepare` usa la API con la clave del agente.
Creación, reutilización del UUID, patch y diagnóstico HTTP verificados con REST
simulado. Siguiente: revisión del propietario; #94–97 permanecen diferidos.


## Sistenovo · L4 release IN PROGRESS

03/12/2026. Reconciliación #167 ejecutada y validada. CloudFormation y el candidato CDK sintetizado coinciden con el ZIP productivo y el Gateway existente. Se conservaron las 32 identidades, los permisos, y prod dds51n. [Evidencia](planes/SISTENOVO-L4-RELEASE.md#reconciliación-cloudformation-167).

03/12/2026. Captación comercial productiva verificada con POST real y replay idempotente. Gateway prod incorpora bootstrap, receipt y withdraw; Lambda mantiene esas operaciones apagadas. Candidato de consentimiento v2 en revisión, con decisiones separadas para analítica y medición publicitaria. La activación espera la aprobación y publicación del aviso, la verificación de destinatarios y transferencias, y una nueva decisión aplicable. CSV manual espera además los cuatro objetivos publicitarios. [Runbook y evidencias](planes/SISTENOVO-L4-RELEASE.md). Fase 4b sigue en el [backlog #163](https://github.com/eduardo152030/mailerblend-platform-infra/issues/163).

## Sistenovo · Atribución y conversiones offline V1

02/12/2026 (Europe/Madrid). Fase 0 aceptada en #158. Web y Lambda conservan
borradores y gates. Fase 3 CRM IN PROGRESS, con candidato y evidencia
aislada para revisión independiente. El lint global conserva fallos base.
Autoridad anónima, roles efectivos e integración verificados en CT637 QA.
Fase 4a DONE en CT637 QA. R01–R04 corregidos, revisión independiente favorable y CSV sintéticos validados por LAN con GoTrue. Release productivo, Amplify y R6 siguen su propio seguimiento. [Aceptación QA de Fase 4a](planes/SISTENOVO-PHASE-4A.md#aceptación-qa-ct637--02122026).
[Plan](planes/SISTENOVO-CRM-ATTRIBUTION-PLAN.md). [Revisión 01 y handoff](planes/SISTENOVO-CRM-INTEGRATION-V1.md).

Fase 3I con aceptación funcional local 40/40 PASS. E2E-09 productor
QA, E2E-24 mutación SQL sintética y E2E-38 PITR/ledger quedaron verificados.
La coordinación sigue BLOCKED para publicación Web (INT-G35) y el merge
sigue pendiente de coordinación de las ramas de lint. Producción y Fase 4b
siguen sin ejecutar.
En el preflight histórico, L3-A quedó BLOCKED antes de B1. Entonces faltaban
revisión Web exacta, aislamiento completo, rutas/grants, artefactos, backup
y rollback verificables. QUALITY-02 deja #160 en 0 errores/12 avisos.
[Preflight CT637](planes/CT637-L3-PREFLIGHT.md).
[Plan de Fase 3I](planes/SISTENOVO-PHASE-3I.md).

02/12/2026. L3-EXEC y ROLLBACK-02 aprobados por Product Owner. CT637 ejecutó B1 y B2, y reabrió el ingreso privado en B3. B3 PASS por Chromium autenticado desde LAN. Aceptación integrada L3 y Fase 3I funcional DONE. [Ejecución L3](planes/CT637-L3-P-CANDIDATE.md#cierre-l3-b3-desde-lan).


## CT637 — Monitorización Sistenovo QA DONE

01/12/2026 (Europe/Madrid). Node y cAdvisor UP en Prometheus. Fleet y Details
verificados desde el datasource Grafana, 3 cores, 3 GiB y 11 series de
contenedor. Se recuperaron los diez contenedores QA tras un reinicio de
Docker durante la instalación. Instalador corregido y repetición sin
reinicios, HTTP QA 200. Plantilla de alta exige verificación Prometheus y
Grafana. [Plan, evidencia y rollback](planes/CT637-MONITORING-PLAN.md).

## sGTM Sistenovo — infraestructura validada, snippet web DONE

01/12/2026 (Europe/Madrid). CT638 y CT109 verificados con GET 200, HTTP 301,
TLS e IP original. El [PR web #5](https://github.com/eduardo152030/p-ginas-encantadoras-276855f0/pull/5)
se integró por autorización del propietario y Amplify #84 publicó el commit
1019d3f4. Producción sirve GTM-PCTN89RW en portada y contacto. Chromium confirmó
los tres eventos del formulario mediante un POST interceptado. La prueba
no observó peticiones a sGTM; transporte y recepción GA4 siguen pendientes.
[Plan y PR IaC](SISTENOVO-SGTM-DEPLOY.md).

Logging sGTM v2 DONE. Instalado en CT109 tras OK, con backup, nginx -t y
reload. Los tres healthchecks devolvieron 200; la sonda pública G-TEST quedó
registrada en formato anonimizado. Rotación diaria, 14 copias.
Siguiente: observar tráfico de medición real. [Evidencia](SISTENOVO-SGTM-DEPLOY.md).

Monitorización CT638: dos sondas Blackbox UP (HTTP 200), Node y cAdvisor UP.
Inventario y datasource verificados desde Grafana. Prometheus conservó sus
targets previos y la segunda aplicación no recargó.
[Plan y rollback](planes/CT638-MONITORING-PLAN.md).

## CT636 — EVA UI junto a CT622 — IN PROGRESS

26/11/2026 (Europe/Madrid). UI desplegada detrás de CT109 con TLS válido.
CT636 sirve el bundle verificado y CT622 una API web aislada con GoTrue.
Raíz, /contenido y salud HTTP 200, API anónima HTTP 401 y login sintético
rechazado por GoTrue. Focalboard de servidor leyó ambos tableros. Segunda
aplicación idempotente. Siguen activos los procesos previos de CT622.
Lista para la primera prueba de login del propietario. Quedan aceptación
de navegador, adjuntos, rotación de acceso legado y alta SMTP.
[Plan](planes/CT636-EVA-UI-PLAN.md).

## Fase 7 — Flujo de issues y seguimiento de Outline

21/11/2026 Europe/Madrid. Nueva regla para publicar y verificar issues.
Pendientes diferidos por el propietario: [Inicio y plantilla #94](https://github.com/eduardo152030/mailerblend-platform-infra/issues/94),
[piloto CT618 #95](https://github.com/eduardo152030/mailerblend-platform-infra/issues/95),
[recuperación integral #96](https://github.com/eduardo152030/mailerblend-platform-infra/issues/96)
y [SMTP #97](https://github.com/eduardo152030/mailerblend-platform-infra/issues/97).
Siguiente paso: revisar la regla y ejecutar los issues cuando se retomen.
[Plan](planes/CLINE-ISSUE-WORKFLOW-PLAN.md).

## CT618 — Monitorización del CRM activo — DONE técnico

21/11/2026 (Europe/Madrid). Retirada de Budibase de la disponibilidad
esperada. Prometheus y Alertmanager sin alerta CT618 tras publicar. CRM UI,
API y GoTrue tienen sondas HTTP; UI, API y PostgreSQL tienen healthcheck
Docker; el worker de notificaciones tiene presencia de cgroup fresca.
Siete señales UP y cinco componentes activos visibles en Grafana. Segunda
aplicación sin cambios. Los contenedores de CT618 conservan sus IDs.
Siguiente paso de Fase 7: continuar con las integraciones pendientes.
[Plan](planes/CT618-CRM-MONITORING-PLAN.md).

## CT634 — HTTPS e integración Draw.io — DONE técnico

21/11/2026 (Europe/Madrid). Route 53 y resolver LAN confirmados. CT109
certifica el hostname; upstream CT634 TLS, restrictivo a CT109. Outline
guarda y vuelve a editar mediante su integración nativa. Se añadió una
segunda figura y ambas se recuperaron al reiniciar Draw.io. Sonda UP.
Siguiente paso de Fase 7: SMTP con verificación de certificado.
[Plan](planes/CT634-DRAWIO-HTTPS-PLAN.md).

## CT633–635 — Operación para agentes — IN PROGRESS

21/11/2026 (Europe/Madrid). Outline Community sigue operativo en HTTPS privado.
Publicación PlantUML por bloque con revisión, protección de contenido humano,
idempotencia y conflicto 409 verificados. MCP `tools/list` enumerado con una
clave de lectura. Seis colecciones de proyecto en el workspace. Sondas de
aplicación de los tres CT presentes en Prometheus, alerta cargada.
Copias lógicas cifradas externas programadas con cron y retención de 30 días.
Outline ya usa el origen existente en CT109. Siguiente paso: resolver el
nombre y probar Draw.io desde un navegador con HTTPS. SMTP requiere
transporte con verificación de certificado. Aceptación final pendiente.
[Plan](planes/CT633-635-KNOWLEDGE-PLATFORM-PLAN.md).

## CT632–635 — Visibilidad de observabilidad — DONE técnico

21/11/2026 (Europe/Madrid). Prometheus 4/4 Node Exporter y 3/3 cAdvisor
UP con CPU cgroup válida para los cuatro CT. CT632 nativo con cAdvisor
N/A. Verificación en Grafana Fleet y navegación a Details para los
cuatro. Promtool, respaldo de catálogos y reaplicación sin recarga PASS.
Siguiente paso de la plataforma: completar las integraciones de
aplicación pendientes.
[Plan](planes/CT632-635-MONITORING-PLAN.md).

## CT633 — Entrada de Outline por /login y /home — DONE técnico

21/11/2026 (Europe/Madrid). CT109 deja pasar el Home nativo y normaliza
solo el salto a colección del callback OIDC. Chromium confirmó sesiones
limpias de administrador y miembro, callback a /home y acceso directo a
Operations & Runbooks. Home visible en 1,84 s y 1,74 s desde enviar las
credenciales. Sin reinicio de Outline. Siguiente paso: SMTP verificable.
[Plan](planes/CT633-OUTLINE-LOGIN-HOME-PLAN.md).

## CT633 — Corte HTTPS de Outline en CT109 — DONE técnico

21/11/2026 (Europe/Madrid). El vhost `infra-doc.mailerblend.com` sirve
Outline y Dex. /home lleva a la raíz. TLS, health, login de administrador
y agente y el workspace existente comprobados. El tráfico se limita a la
LAN. Docmost sigue RUNNING. Siguiente paso: origen HTTPS para Draw.io,
prueba de edición desde Outline y SMTP verificable.
[Plan](planes/CT633-OUTLINE-EDGE-CUTOVER.md).

## CT633–635 — Plataforma interna de conocimiento y diagramas — alta DONE, integración IN PROGRESS

21/11/2026 (Europe/Madrid). Alta Terraform y SSH DONE. CT633 ejecuta Outline
Community con PostgreSQL, Redis, Dex y gateway HTTPS en loopback. PASS de
login administrador y agente, REST de lectura/escritura/búsqueda, inicio MCP
con clave de lectura y publicación PlantUML PNG + fuente sobre el mismo UUID.
Adjuntos recuperados después de reiniciar. Segunda aplicación sin reinicios
ni recreaciones. Dump PostgreSQL verificado y restaurado en contenedor aislado.

Draw.io responde en CT634 y falta probar guardado/edición desde Outline.
Siguiente paso: nombres DNS y TLS definitivos, acceso al editor desde
el navegador y pruebas de ida y vuelta. Quedan SMTP, monitorización y
cobertura de backup integral de adjuntos y secretos.
[Plan](planes/CT633-635-KNOWLEDGE-PLATFORM-PLAN.md).

## LXC-NOTES-TAGS — IN PROGRESS

19/11/2026 Europe/Madrid, Fase 7. El workflow completo sincroniza
automáticamente cualquier VMID declarado, con un plan guardado y
validado para la clave de su YAML. Un VMID ausente bloquea el flujo. El encargo
«solo documentación» conserva el cierre local. La etiqueta IP de CT611
está declarada. Conflicto con la actualización de las reglas de Cline
resuelto. Pendientes revisión y prueba en una sesión nueva de Cline.
[Plan](planes/LXC-NOTES-TAGS.md).

## CLINE-VERIFICACIÓN — límite de verificaciones IN PROGRESS

19/11/2026 Europe/Madrid, Fase 7. Tras el bucle de cierre de CT611, se
acota a dos la comprobación del mismo criterio sobre el mismo estado y
se cierra el criterio al obtener evidencia concluyente. Cambio documental
autorizado y preparado localmente. Pendientes revisión y prueba en una
sesión nueva de Cline.
[Plan y evidencia](planes/CLINE-LIMITE-VERIFICACIONES.md).

## CLINE-GIT — trazabilidad por tarea IN PROGRESS

19/11/2026 Europe/Madrid, Fase 7. Reglas actualizadas en el worktree dedicado.
La regla 03 exige plan o issue, comprobación previa de ruta y rama y enlace
recíproco con el PR. Las diez reglas se numeran del 01 al 10. Numeración,
referencias y diff verificados. El cierre exige URL y SHA verificados del
PR del worktree y el diff diferencial local de la ronda según la regla 10.
AGENTS.md aplica las diez reglas a Codex y Cline. Pendiente revisión del
propietario y comprobación en una sesión nueva.
[Plan y evidencia](planes/CLINE-TRAZABILIDAD-GIT-PLAN.md).

## CRM Core Main — cierre local DONE

19/11/2026 Europe/Madrid, Fase 7. Importación completa en la rama dedicada:
129 archivos, sin directorio duplicado ni artefactos Zone.Identifier. Se aclaró
el inicio obligatorio del flujo Git y el cierre según el alcance autorizado.
Validación estructural y diff limpio. El propietario autorizó publicar
la rama de revisión y abrir el PR. Aprobación y validación funcional pendientes.
[Plan y evidencia](planes/CRM-CORE-MAIN-FLATTEN.md).

## PR15 / D-091 — DONE local; despliegue TODO

19/11/2026, Europe/Madrid. Fase 7.4: corregido el worker optimizado real de
Chatterbox, fragmentación sin pérdida, 400 tokens/EOS por fragmento, referencia
preparada una vez, fragmentos persistentes y WAV final atómico. 92 pruebas Python
3.12 y 9 pruebas UI PASS, sin modelos ni grabación personal. Locks/readiness
coherentes; producción D089, Qwen y recursos sin cambios en esta intervención.
Corrección, revisión y fusión de PR15 autorizadas por el propietario. El estado
de integración es el del [PR15](https://github.com/eduardo152030/mailerblend-platform-infra/pull/15).
Narración larga, continuidad acústica y cumplimiento del presupuesto global de
300s siguen TODO; no se deducen de las pruebas simuladas. Fase7 global IN PROGRESS.
Siguiente: preparar despliegue con baseline real/backup/rollback y obtener
autorización para desplegar y realizar un ensayo real acotado.
[Informe](planes/PHASE7-D091-CHATTERBOX-CHUNKING-IMPL.md) ·
[Evidencias](evidence/2026-11-19-d091-pr15-local.json).

## CLINE-LXC-PLAN — DONE local

19/11/2026, Europe/Madrid. Fase 7. El propietario detuvo la sesión CT611
tras fallos de preparación. Los borradores de ficha y Notes quedan en el
workspace original. El workflow ahora invoca un script versionado para CA
PVE, plan privado, validación y parada ante el primer error.
28 pruebas, frescura, Bash y simulaciones de éxito, SSH fallido, Terraform
fallido y drift bloqueado: PASS. No se ejecutó un plan real ni se aplicó
en CT611. Publicación por PR autorizada; pendiente revisión independiente.
Siguiente: tras integrar y rotar la credencial expuesta, retomar CT611
desde §6.1. Fase 7 global IN PROGRESS.

## CLINE-LXC-SSH — DONE documental

19/11/2026, Europe/Madrid. Fase 7. La prueba de CT611 mostró que el alias
directo entra al invitado y que SSH estricto rechaza su clave ED25519 ausente.
Lectura reproducida: alias directo 255, PVE con SSH estricto PASS,
`pct status/config` y lecturas internas con `pct exec 611` PASS. CT611
en ejecución, Docker presente. Workflow y runbook distinguen las dos vías
y fijan el fallback verificado. Alcance documental y lectura, sin cambios
SSH/PVE, plan ni aplicación. Fase 7 global IN PROGRESS. Siguiente: repetir
«documentar CT611» en Cline y usar la vía PVE verificada.
Publicación autorizada en rama propia con PR hacia `main` y revisión pendiente.

## CLINE-LXC-LOOKUP — DONE documental

19/11/2026, Europe/Madrid. Fase 7. El propietario detuvo la prueba de CT611.
La traza confirma lectura del workflow y runbook; la búsqueda recursiva no
resolvió el VMID y alcanzó salidas de `.runtime`. Se corrigió el workflow:
búsqueda exacta en YAML, una coincidencia validada para 611 (infra-grafana),
modo CREAR por ausencia de ficha. Prueba local del comando y diff PASS.
Alcance documental. CT611 sin plan ni aplicación; siguiente: el propietario
repite «documentar CT611» en Cline. Fase 7 global IN PROGRESS.
El propietario autorizó publicar en `origin/main` el workflow, la
documentación de CT610 y sus cambios asociados de inventario y pruebas.

## CT610-NOTES-20261119 — DONE técnico

19/11/2026, Europe/Madrid. Fase 7. IaC Reliability, Security & Disaster Recovery.
Revisión del PR #16 (`832e1b73`). Lectura por API PVE vía SSH estricto: CT610
conserva una descripción de 43 caracteres distinta de la nota fuente.
En una copia del commit, el manifiesto quedó desactualizado y el generador
ignoró `notes` e `inventory`. Al corregir las claves, la etiqueta de Telegram
activó el filtro de secretos por la referencia a una ruta. Con ambas correcciones
en la copia, generación, `--check`, igualdad con la fuente y 16 pruebas PASS.
La validación global añadida en la copia de trabajo bloquea 12 servicios legacy.
El runbook también pasa el plan binario a un validador que espera JSON.
Seguimiento 19/11: ficha y Notes actualizadas con lectura real (25 GiB, 16 GiB
disponibles, componentes y puertos vigentes). Generador compatible con metadatos
legacy, workflow y runbook corregidos. Frescura, 28 pruebas, Terraform validate y
diff PASS. Solo cambia la nota generada de CT610. Terraform acotado con TLS:
primer plan bloqueado por retirada de la etiqueta IP. Se declaró la etiqueta
existente y el segundo plan guardado dio PASS con un cambio, `description`.
El propietario autorizó aplicar ese plan. Resultado Terraform: 0 altas,
1 cambio, 0 bajas. La API PVE verificó igualdad byte por byte de la nota
(SHA256 `295b31e460b7ca3eb3fef619e1c370499ad1dadfe1311e62d0a79a3c7e29defa`)
y configuración restante idéntica, excluido el digest. Segundo plan
acotado con TLS: cero cambios. Copia previa guardada en privado.
Fase 7 global IN PROGRESS. Sin commit ni push. Siguiente: usar el workflow
de Cline con el próximo CT solicitado; esta autorización cubrió solo CT610.
[Ejemplo ejecutado](../runbooks/LXC-DOCUMENTATION-PROCESS.md#7-ejemplo-ejecutado--ct610-19112026).

## CT610-DISK-20261114 — DONE técnico

14/11/2026, Europe/Madrid. Fase 7. IaC Reliability, Security & Disaster Recovery
continúa IN PROGRESS global. Ampliación explícitamente autorizada de CT610 en15GiB:
real10→25GiB reconciliado con YAML existente mediante receta acotada, sin apply general.
Backup completoHDD verificado porSHA256/lectura zstd/tar/extracción deconfiguración;
LV/FS25GiB,≈15,53GiB disponibles (63,38%). Prometheus/AM ready, Node/cAdvisorUP,
HostDiskFilling ausente dePrometheus yAlertmanager a16:26CET. Sin reinicios,
IDs/inicios/restarts Docker yconfiguraciones ajenas intactos. Segunda aplicación
ceroescrituras;16tests/generador/validate/diff PASS. Sin borrados, commit/push.
No restauración funcional ni recepción humanaTelegram verificadas. Mantener respaldo;
no encoger para rollback. Pendientes heredados intactos. Siguiente: vigilancia habitual.
[Informe y evidencias](CT610-DISK-20261114.md).

## CLINE-QWEN-LOCAL — DONE documental (14/11/2026, Europe/Madrid)

Fase 7. IaC Reliability, Security & Disaster Recovery global IN PROGRESS.
[Runbook Windows/Cline](../runbooks/CLINE-QWEN-LOCAL.md): API/clave por ruta, PowerShell,
contexto real 32768, autonomía, perfil servidor, rendimiento medido y checklist.
Evidencia: fuentes oficiales/gist y perfil/mediciones del 13/11; sin nueva lectura
productiva ni inferencia. Enlaces locales y diff del alcance comprobados.
Autorización exclusiva de lectura/documentación, sin CT/configuración, descargas,
commit ni push. Integración/aceptación Windows TODO; timeout dependiente de versión,
tool calling y caché de Cline pendientes de prueba. Ajustes de servidor son propuestas
sin aplicar. Siguiente: propietario configura Cline y ejecuta checklist de cinco pasos;
no se cierran pendientes heredados ni se alteran cambios ajenos.

## IA-LLM-OPTIMIZE — PENDIENTE / BACKLOG (TODO)

Fase 7. Registrada la evaluación futura de optimizaciones CPU en630: KVq8/flash
attention, alias Qwen-code sinmmproj, ub1024, ik_llama.cpp, mmprojQ8 yMTP.
Solo registro: no ejecutar, descargar ni tocar CT/configuración. Sin commit/push.
Adopción condicionada a medición antes/después, guardas ycriterios por subtarea;
MTP exige confirmación previa de descarga. Siguiente: programar evaluación;
Fase7 global IN PROGRESS. [Tarea y criterios](IA-LLM-OPTIMIZE.md).

## IA-CHAT-SWAP-631 — DONE técnico

Fase 7. Swap631 ampliada mediante YAML/script versionado de1024 a1741MiB (~1,7GiB),
autorización expresa del propietario, incluido commit/push. PVE/cgroup/Node/Prometheus
verificados; uso observado~58,8% tras ampliar cuota, RAM4096MiB conservada.
WebUI health200; contenedores intactos, sin reinicios, OOM0. Segunda aplicación
sin escrituras; plan Terraform acotado no-op conTLS,16tests inventario yvalidatePASS.
Notes631 sincronizadas, ficha/generados/README actualizados. Solo631 modificado;
sin627,otrosCT,swapoff ni apply general. Amplía cuota, no swap física delhost.
Siguiente: observar uso habitual; Fase7 global IN PROGRESS, pendientes heredados
conservados. [Informe](IA-CHAT-SWAP-631.md).

## IA-CHAT — documentación y publicación autorizadas (13/11/2026)

Fase 7; documentación DONE y publicación principal DONE, verificada en origin/main. El propietario autoriza
commit y push del alcance IA-CHAT, sustituyendo la prohibición anterior solo para
esta publicación. Cambios ajenos permanecen fuera. Se documentan los 8192 tokens
de Gemma, el presupuesto compartido y el uso de chats cortos/temáticos, carpetas y
búsqueda; estas no amplían la memoria del modelo. Ampliación de contexto TODO, sin
despliegue: resumen, recuperación, slots u otro perfil requieren pruebas y alcance
autorizado. [Plan](IA-CHAT-CONTEXT-PLAN.md). No cambios productivos ni CT627.
Publicación verificada: commit principal `2d945b0`, 37 pruebas PASS, Terraform validate,
inventario y revisión de secretos PASS. README operativo sincronizado.
Siguiente: caso largo del propietario y comparación del plan de contexto;
Fase 7 global IN PROGRESS. No despliegues ni cambios de configuración en este cierre.


## IA-CHAT-LATENCY — DONE técnico (13/11/2026 22:33 CET)

Fase 7. IaC Reliability, Security & Disaster Recovery continúa IN PROGRESS global.
Este resultado sustituye los pendientes de ejecución de latencia anteriores;
no acepta ni dispensa UAT, restauración o alertas heredadas.

Desplegado y comprobado exclusivamente630/631. Gemma, ruta UI real con stream:
344,401s antes →3,571/1,410/1,477s en tres turnos;2peticiones/mensaje →1.
Prompt5324tokens más título314 →60/96/134; cache0/77/112, mismo slot.
Qwen:4,193/4,039/2,634s, cache0/75/120, mismo slot. Objetivo<=10s PASS.
Idle3600:300,779s sin inferencias, mismoPID/RSS17,97GiB; saludo posterior1,609s.
Fecha correcta viernes13/11; búsqueda por botón PASS con3URLs yuna llamada LLM,
49,434s por recuperación/lectura785tokens. Consulta literal larga inicial sin
resultados preservada como fallo; con query-generationOFF usar términos breves.

Matriz r3 completa; Gemma b2048/ub512 yQwen b512/ub512. Prueba real3000tokens:
TTFT177,204/139,371s, picos18,095/19,219GiB (<19,8GiB). Qwen3000 empeora respecto
alos133,432s iniciales; no se oculta esa variación. Repack no repetido sin margen.
Gemma contexto16384total/8192por conversación conSWAcompleta; Qwen65536/32768.
6314096MiB aplicados, RAG/STT concurrentesPASS, sinOOM. max jerárquico delímite
cAdvisor256MiB; max local delCT=0. No certifica contexto lleno/multiusuario.

Fuentes canónicas INI/Jinja/selección, Compose/perfilAPI, YAML, Notes630/631,
fichas/índice yREADME operativo PVE actualizados. Segunda aplicación sin escrituras,
recargas, reinicios nirecreaciones; Terraform acotado no-op conTLS verificado.
37testsPASS, terraform validate, generador ydiff-checkPASS. CPUcgroup/RAM4GiB yhealth
verificados; integraciónGrafana previa conservada, sin cambios a610/611/616.
Usuario/Knowledge/token técnicos retirados, JWT401; propietario ydatos originales
preservados, SQLiteok. 27configuraciones protegidas intactas. CT627 no intervenido;
swap deotrosCT sololectura desdehost. Sin commit/push.

Siguiente: revisión del propietario del perfil/contexto yUAT móvil/voz; reservasDHCP,
restauración funcional yrecepción humana Telegram siguen sin verificar. No hay
autorización nueva para otrosCT ni rolloutF4. [Informe vigente](IA-CHAT-LATENCY-2026-11-13.md).

## IA-CHAT-LATENCY — reanudación y selección validada (13/11/2026, Europe/Madrid)

IN PROGRESS. Matriz completa r3 de ambos modelos: 12 combinaciones y 24 comandos,
pp512/pp2048 a4h, tg128 a3h. Gemma b2048/ub512, Qwen b512/ub512; validación real
3000tokens PASS bajo guarda90%: picos18,095/19,219GiB. TTFT177,204/139,371s;
Qwen no mejora su prueba larga anterior133,432s pese a mejorar llama-bench.
Tres turnos UI Qwen4,193/4,039/2,634s, cache0/75/120tokens. Gemma final, fecha,
búsqueda y300s idle en ejecución. WebUI Compose reconciliado solo631, health200;
SearXNG/cAdvisor sin recreación. Perfil API ysegunda aplicación sin escrituras,
reaplicación llama/Compose/jobs sin reinicios,27configuraciones protegidas intactas.
Terraform630/631 no-op conTLS verificado; Notes actualizadas yverificadas.
Sigue pendiente retirar cuenta/token técnicos ycerrar informe con pruebas finales.
No627 ni otrosCT modificados; swapotrosCT sololecturahost. Sin commit/push.

## IA-CHAT-LATENCY — medición inicial y corrección de caché (13/11/2026)

Fase7 IN PROGRESS. Baseline UI real:5324tokens,344,401s hasta primer delta;
segunda petición de título314tokens (1reutilizado/313procesados). Herramientas
nativas por defecto desactivadas:43tokens y1,362s. Títulos/tareas y consultasOFF:
1petición/mensaje,0,444s con prefijo caliente. Idle3600 aplicado.

Gemma:template canónico preserva prefijo vacío de pensamiento desactivado ySWA
completa; contexto16384total/8192por slot para respetar RAM, frente a65536anterior.
Qwen mantiene65536total. Tres turnos UI:2,835/1,546/1,200s; caché0/60/243tokens,
mismo slot. Cambio de capacidad comunicado durante ejecución; no RAMextra630.
6314096MiB aplicados en vivo y declarados enYAML; no restartWebUI. RAG/STT PASS,
picoresidente2,510GiB. OOM0; delta jerárquicomax90 atribuido a cAdvisor256MiB,
contador local del límiteCT=0. Prueba3000tokens sin caché:Gemma185,868s/Qwen133,432s.

Matriz de benchmarks r3 en curso;630router detenido de forma acotada durante pruebas,
631 activo. Selección final, fecha/weekday,5minidle,idempotencia yretiradafixture
pendientes. Solo630/631 modificados; swapotrosCT sololecturahost. No627,commit/push.
[Informe](IA-CHAT-LATENCY-2026-11-13.md).

## IA-CHAT-LATENCY — IN PROGRESS (13/11/2026, Europe/Madrid)

Fase 7. Optimización autorizada exclusivamente en630/631, sin627 ni otros CT.
Medir primero Open WebUI /api/chat/completions en stream con Gemma cargado y logs
filtrados por petición. Después: desactivar herramientas nativas por defecto y tareas
competidoras (títulos/consultas), idle3600, caché/prefijo/slots, benchmark3repeticiones
por modelo pp512/pp2048/tg128 con b512/2048 y ub128/256/512, generación3h/prompt4h.
Repacking soloGemma si margen medido y sin duplicar pesos. Objetivo<=10s en caliente,
además<=15s tras5minidle. Sistema con fecha/weekday exactos deWebUIv0.13.3.
RAM6314096MiB expresamente aprobada; verificar RAG/STT y memory.events.
Swaphost porCT solo lectura, sin consulta de aplicaciones ni ejecución en627.
Preservar secretos, datos, backups/rollback e idempotencia. Sin commit/push.

## IA-CHAT — Notes e inventarios de 630/631 completados (2026-11-13)

Fase 7. IaC Reliability, Security & Disaster Recovery; tarea IA-CHAT-NOTES DONE.
Identificados en PVE activo y YAML:630 infra-llm y631 infra-webui. Los seis CT activos
fuera del inventario son servicios distintos, no candidatos de este despliegue.
Notes canónicas ampliadas siguiendo la estructura de627 y fichas individuales
completadas con observación real fechada, recursos/red/montajes/apps/persistencia/
healthchecks/monitorización/backups. Notes previas útiles conservadas.
Generador existente actualizado en sus salidas (JSON/manifiesto/índice); fuentes
individuales canónicas, sin cambiar el mecanismo de generación.

Aplicación exclusiva del campo description/Notes en630/631 mediante API PVE con
digest y backup privado; igualdad byte a byte verificada. Resto de configuración,
otros CT e identidades de servicios intactos; sin reinicios, redespliegue, apply
Terraform ni commit/push. CT627 solo referencia documental local, no intervenido.
SearXNG running sin healthcheck Docker: se distingue de healthy.

No verificados: reservasDHCP, dominio/TLS/ACL-WAN efectivas, UAT móvil/voz,
administrador actual del propietario, restauración funcional, ejecución del backup
semanal630 y recepción humana Telegram. Backup631 manual con integridad verificada
previamente y existencia/tamaño reconsultados; no nuevo ensayo de restauración.
Siguiente: propietario completa esos pendientes; Fase7 global sigue IN PROGRESS.
Evidencias: `evidence/ia-chat-2026-11-13/notes-live-audit.json` y
`notes-sync-applied.json`/`notes-sync-verified.json` en la misma carpeta.

## IA-CHAT — integración desplegada y estabilidad PASS (2026-11-13, Europe/Madrid)

Fase 7. IaC Reliability, Security & Disaster Recovery; complementos de Fases 4 y 6.
Implementación y pruebas técnicas DONE: CT 630/631 adoptados en Terraform sin
recreación, plan acotado no-op y 18 entradas anteriores del estado intactas.
YAML y configuración canónica por servicio, inventario individual/global y Notes
actualizados. CPU cgroup y RAM LXCFS verificadas; Node Exporter nativo en ambos,
cAdvisor solo en 631 y cinco targets nuevos. Prometheus/Blackbox integrados de
forma aditiva; Grafana Fleet/Details contempla cAdvisor N/A en 630.

PASS: 600 segundos / 21 muestras sin anomalías, 136 consultas reales de Grafana,
reinicio de ambos CT, autenticación, chat, visión, thinking, búsqueda, RAG e historial.
Segunda aplicación sin escrituras de configuración, recargas ni reinicios.
Backup final de 631 verificado por SHA256/zstd/tar; README operativo en PVE.
27 hashes de configuración PVE protegidos iguales; CT 627 no intervenido.
Sin commits ni push.

Voz funcional con calidad limitada: small/int8, 4 de 5 palabras correctas en el WAV
sintético (WER 20 %). Con RAG/STT y exporters, 631 alcanza 2,69 GiB residentes /
2,85 GiB de working set; propuesta de 4096 MiB sin aplicar, límite de 3072 MiB
conservado. Cuenta y Knowledge técnicos retirados; primer administrador disponible.

Aceptación completa IN PROGRESS: reservas DHCP, administrador y UAT móvil/voz del
propietario. Restauración funcional y recepción Telegram FIRING/RESOLVED de las
nuevas cadenas no realizadas. No declararlas aceptadas bajo el contrato F4 ni cerrar
la Fase 7 global. Siguiente paso: propietario reserva DHCP, crea su administrador,
prueba voz/móvil y valora el margen de RAM; coordinar después la aceptación de
alertas de 630/631. [Informe vigente](IA-CHAT-EXECUTION-2026-11-13.md).

# Estado actual del proyecto

## Red eno1 — 2026-11-13 — diagnóstico DONE, resolución TODO

Fase 7, tarea NET-ENO1. Solo lectura autorizada, SSH estricto; NIC I219-LM/e1000e
soporta/anuncia 1 Gb/s, vecino solo 10/100, negociado 100 Full/autoneg on.
CRC/errores/colisiones cero; RX dropped 2605 acumulados sin causa demostrada.
Sin configuración local forzada en rutas revisadas. Probable puerto vecino
limitado/configurado a100; cable no descartado. Sin cambios productivos,
instalaciones, cable-test, reinicios, commit/push. Siguiente: propietario verifica
puerto gigabit y cable; test disruptivo/cambio de red requiere OK explícito.
Fase7 global IN PROGRESS; pendientes ajenos conservados.
[Informe](NETWORK-ENO1-DIAGNOSTIC-2026-11-13.md).

Actualizado: **2026-11-13 (Europe/Madrid)**. Voicebox entrada1200 desplegada; narración larga Chatterbox pendiente del propietario.
[Roadmap](ROADMAP.md) · [Decisiones](DECISIONS.md) · [Informe F6](PHASE6-D060-CLOSURE.md).

## Capacidad y limpieza autorizadas — 2026-11-13 — DONE técnico

Fases 4/7. Propuesta aprobada por el propietario y ejecutada: cAdvisor619/61211
384MiB,620256MiB, secuenciales;600s/21 porCT PASS, PSI final0, cero OOM/reinicios,
ID/imagen/inicio/mounts/CPU/apps intactos y segunda aplicación sin cambios.
18cAdvisorUP; n8n/NocoDB/CRM/EVA/Focalboard/Prom/AM HTTP200, ceroalertas finales.
Backupsconfig externos extraídos/hashverificados antes de aplicar.
Clones9618/9622 retirados tras SHA256/lectura completa de fuentes618/622 y guardar
configs privadas también fueraPVE;25configs restantes idénticas. Fuentes conservadas.
VM10037149277192bytes copiado alHDD, SHA256idéntico/zstd/VMAverifyPASS, registrado
enProxmox antes de eliminar solo origen. Raíz90→35%,41,60GiB libres; pool178,64GiB
libres,≈54,9GiB recuperados porclones. HDD1276,49GiB libres. Segunda revisión
sinmutacionesPASS. No restauraciónfuncional nueva ni pruebaTelegram/recepciónhumana.
[Informe y evidencia](CAPACITY-APPROVED-EXECUTION-2026-11-13.md).
Sin otrosCT/recursosPVE/reglas/discovery/inferencias/commit/push. Pendientesglobales
conservados. Siguiente: vigilancia existente; no ampliar límites ni borrar otrascopias
automáticamente. Esta entrada sustituye el pendiente de autorización de la auditoría.


## Auditoría de capacidad y respaldos — 2026-11-13 — DONE

Fases4/7: auditoría y preparación completadas, sin cambios productivos. 18cAdvisor
UP y ceroalertas; comparación104,82s confirma presión619(256MiB,PSI5,063%) y
61211(128MiB,1,977%);620presiónmenor. Propuesta:384MiB en619/61211,256en620,
no rolloutglobal.618/623correcciónD088 estable;627sinlímiteDocker explícito,
no cambiar automáticamente. Otros6CTactivos fuera de cobertura de esta receta.
9618/9622 son clones apagados/aislados,90GiBvirtuales≈54,88GiBmapeados. Retirada
propuesta conserva backups fuente618/622; checksums actuales y permiso concreto
pendientes. Raíz90%,7,01GiB libres; backupVM10034,60GiB candidato a traslado
verificado aHDD, no borrado. PoolSSD123,79GiB/HDD1311,08GiB libres.
Hardware:i5-6500,4núcleos/4hilos,32GiB DDR4a2133MT/s,unaHD530integrada sin
VRAMdedicada;PVE8.3/Debian12/x86_64. No benchmark/inferencia ni compra propuesta.
[Informe](CAPACITY-BACKUPS-AI-AUDIT-2026-11-13.md) y evidencias enlazadas.
Sin despliegues, recursos, arranques, borrados, commit/push. Siguiente: revisión y
autorización de objetivos concretos; revalidar backups antes de retirar clones.


## Chatterbox: entrada1200 desplegada; narración larga pendiente

13nov2026 Europe/Madrid, Fase7.4. Despliegue autorizado después de3987cab:
UI/API/controlador/worker coherentes1200; imagen218dc413… basada en21270364
conservada para rollback. CompilaciónUI y salud/configuración operativa verificadas;
sin suite ni inferencias. Backup180archivos verificado en HDD,12generaciones y
perfil/referencia/historial intactos,11audios verificados. Primer intento revertido
por criterio UI no válido; observador corregido y segundo intentoPASS. Idempotencia
sin escrituras/reiniciosPASS. Voicebox/Qwen/CBes/en saludables; Qwen/efectos,
400tokens/EOS/20sWAV/300s/guardas y recursos sin cambios. Sin CTrestart/otrosLXC/pipeline.
Despliegue DONE; generación completa1200sin validar, la probará el propietario.
[Informe y rollback](VOICEBOX-CHATTERBOX-INPUT-1200.md).
Siguiente: prueba manual del propietario; no ejecutar narraciones automáticamente.

## D089 — DONE / ACCEPTED; cierre del alcance validado Voicebox F7.4

13nov2026 Europe/Madrid. Aceptación acústica explícita del propietario: Chatterbox
español5,48s/inglés5,00s y Qwen inglés45,04s. Qwen español D081 preservado.
Auditoría efectiva solo lectura: Chatterbox240caracteres (UI/API/controlador/worker),
400tokens/EOS obligatorio,300s y WAV≤20s; Qwen1200caracteres. No se amplían límites;
Chatterbox1200caracteres o narraciones largas no demostrados ni incluidos en cierre.
Robotic/Radio/Echo Chamber/Deep Voice disponibles para ambos motores; Eduardo
sin efectos por defecto, perfil sin cadena. Disponibilidad comprobada sin DSP/audio.
Voicebox/Qwen/Chatterbox es/en saludables; configuración productiva intacta.
Publicación normal main verificada: commitfuncional `402501e`,197archivos Voicebox/CT627;
recibo y validación post-push en D089. Cambios ajenos y datos privados excluidos. F7 global/7.2/7.3 no se cierran.
[Informe D089](PHASE7-D089-CHATTERBOX-PRODUCTION-VALIDATION.md),
[auditoría](evidence/2026-11-13-d089-acceptance-audit.json).
Siguiente: operación/vigilancia; ampliaciones o ensayos nuevos fuera de este alcance.

## D088 Voicebox completado / D089 BLOCKED antes de producción

Fase 7.4, 13 de noviembre de 2026 (Europe/Madrid). Dos cargas aisladas realizadas:
original detenido por inicialización del tokenizer chino; candidata FP32 completa
38,88 s, sin OOM ni swap worker. Duplicación de pesos demostrada; pico RSS baja
6,556 → 4,557 GiB. Cgroups distintos y caché compartida limitan comparación cgroup.
No se ejecutó referencia, generación ni decoder: su margen aún no está demostrado.
D089 exige esa evidencia antes de desplegar: STOP, Chatterbox deshabilitado.
Suite completa local: 61/69 PASS; 7 errores por soundfile ausente y 1 fallo de
fixture readiness heredado. No se declara PASS global ni aceptación técnica TTS.
Qwen es/en y Voicebox healthy, misma app sin reinicio; recursos/datos intactos.
Siguiente: autorización específica de ensayo aislado instrumentado, sin producción.
[Informe D088 y puerta D089](PHASE7-D088-CHATTERBOX-MEMORY-OPTIMIZATION.md).
No confundir con D088 cAdvisor/CRM, completada e independiente.

## D088 — cAdvisor623/618 y CRM recuperados — DONE técnico

13 de noviembre de 2026 (Europe/Madrid), incidencia operativa Fases4/5/6.
Autorización del propietario: solucionar alertas623/618 con ajuste moderado si
hay presión. cAdvisor limitado a128MiB sufría reclaim/swap;256 insuficiente,
384MiB aplicado en caliente solo a esos exporters, CPU0,5 intacta. RecursosPVE
sin cambios (CT6234GiB, CT6186GiB). CRMAPI618 arrancado sobre mismoID/imagen,
healthy yready200; restartalways enruntime/Compose/IaC. Gestoría200/PGready.
600s/21muestras PASS: ambos targetsUP, máximoscrape0,198s/directo0,047s,
CPU/RAM presentes, ceroalertas; consultasdelFleetdesplegado HEALTHY enambos.
PSI10/60s0 alfinal, OOM0/sinreinicios exporters; idempotenciaPASS. Backupsconfig
externos extraídos/hashverificados; sin cambiosdatos/volúmenes/otrosCT/commit/push.
RecepciónhumanaTelegram noverificada; reboot noensayado. Slabrecuperable618
cerca dellímite siguebajovigilancia, no justifica ampliarRAMLXC automáticamente.
[Informe](PHASES-D088-CADVISOR-CRM-RECOVERY.md),
[resultado](evidence/2026-11-13-d088-result.json).
Siguiente: vigilancia existentePrometheus/AM; si reaparece latencia, medir crecimiento
de slab y revisar alcance antes de ampliarrecursos. Pendientesajenos conservados.


## D087b — Qwen bilingüe DONE / ACCEPTED; Chatterbox BLOCKED

13nov2026 Europe/Madrid. Despliegue corregido21270364… healthy, USER999:999,
entrypoint real y capacidadescero. Copia soloarchivos delrelease; readinesscompleto
incluye guardas/supervisores. Backupnuevo117archivos restaurado externamente;
39tests sininferenciaPASS. Cancelaciónsintética/sharedlockPASS sin modelos ni audio.
A QwenEnglish: EOS33tokens,checkpoint344×16íntegro,WAV2,56s/124,38s; propietario
escuchó y aceptóvoz/texto. Español conserva contrato y audioD081, sin otra inferencia.
B ChatterboxSpanish: parada worker7GiB; pico cgroup7,70GiB (RSS6,52), CT12,04GiB;
61,73s,sinWAV/OOM. C NOejecutado; sin reintentos. Chatterboxdeshabilitado sin
reiniciarapp; Qwenes/en sigue listo. No elevarmásRAMCT ni guardas automáticamente.
Cuatroefectos disponibles, sinvozreal. Perfil/ref/6históricos intactos; historial8,
105archivos ycheckpoints verificados, nuevosjobs archivados privadamente fueraPVE.
20GiB/3CPU/2GiBswap/100GiB/guarda19 yworkers originales conservados. Notes/TF
refresh-only627, planfinal0cambios; otras26configsPVE idénticas. Prom/Blackbox627up1,
Grafanahealth200, ceroalertasFIRING Voicebox, sinresiduales/otrosLXC/pipeline/commit/push.
[InformeD087](PHASE7-D087-QWEN-CHATTERBOX-PRODUCTION-VALIDATION.md).
Siguiente: optimizar/instrumentar memoria delworkerChatterbox antes deotroensayo
explícitamente autorizado. Ingléslargo/Chatterbox/efectos reales no aceptados.
Esta entrada sustituye estados inferiores deD087; D081 conservado comobaseline/rollback.

## D087 — recursos20GiB DONE; despliegue ROLLED BACK / BLOCKED

12nov2026 Europe/Madrid, Fase7.4. Propietario autorizó20GiB y guardaCT19GiB;
aplicados en caliente y reconciliados con Terraform refresh-only exclusivo627,
planfinal0cambios. CPU3/swap2GiB/disco100GiB y workers Qwen9/8,2 y CB8/7 intactos.
Backupnuevo117archivos extraído/verificado fueraPVE; D081/82/84/85 revalidados.
Intento coordinado falló copiando controller/__pycache__, creado por la importación
del preflight. RollbackPASS: D081healthy, mismoID/inicio, agenteactivo, CBdeshabilitado;
ninguna app candidata recreada ni inferenciaA/B/C. Perfil/ref/6WAV/SQLite/checkpoints
intactos; otros26configsPVE idénticos, OOM0. Guarda19GiB permanece aprobada.
Corrección de copia solo local: archivos del release verificados por hash;37tests
sininferenciaPASS. No reintento, efectos, narraciones largas, otrosLXC/pipeline,
commit/push. [InformeD087](PHASE7-D087-QWEN-CHATTERBOX-PRODUCTION-VALIDATION.md).
Siguiente: revisión y autorización de nuevo intento coordinado, conservando este
fallido y sus backups; preflight/backup actualizado antes de ejecutarA→B→C.
Aceptación acústica nueva pendiente. Esta entrada sustituye el bloqueo15GiB inferior.

## D087 — BLOCKED antes del despliegue: margen Chatterbox insuficiente

Fase7.4, 12nov2026 Europe/Madrid. Imagen corregida21270364… verificada con
USER999:999/entrypoint corregido/CMD Uvicorn; receta y lockD087 preparados localmente.
PreflightQwen PASS, pero Chatterbox proyecta15,245GiB frente a guarda14GiB:
CTinicial7,745GiB (anon0,366/file6,893/kernel0,485), falta1,245GiB de margen.
HostMemAvailable≈20,6GiB y pool31,03%libre; swapglobal activo, PSIlocal0,
swapCTestable/OOM0. No se presupone caché liberada ni se modifican guardas.
D081healthy, mismoID/inicio, perfil/referencia/6WAV/SQLite intactos,27configsPVE
idénticas.30tests sininferencias PASS. No despliegue, backupnuevo, rollback necesario,
A/B/C, efectos, recursos/otrosLXC/pipeline, commit ni push. Aceptación acústica pendiente.
[InformeD087](PHASE7-D087-QWEN-CHATTERBOX-PRODUCTION-VALIDATION.md).
Siguiente: aclarar consumo file/swap con diagnóstico y resolver margen; revalidar
preflight y backups antes de reanudar. No ejecutar ensayos automáticamente.

## D086 — arranque UID999 corregido y validado en aislamiento

Corrección candidata DONE técnica, sin despliegue: imagen21270364… mantiene
USER999:999, entrypoint sin gosu/cambio deusuario yCMDUvicorn original. Caché
interna preparada conpropietario999 enbuild; permisos debinds reales intactos.
Prueba completa conentrypoint/CMD reales healthy, PID1UID/GID999 yCapEff/Prm0;
mismaENV/límites/mounts internos con copias privadas, sinred nipuertos.
30testsPython/UI y14API+8efectos+4DSP sintéticosPASS. D081healthy con mismoID/inicio,
agente/fuentes intactos,111archivos/BD/WAV y27configsPVE sin cambios.
NoinferenciasA/B/C, nodeploy productivo, nirecursos/guardas/otrosLXC/commit/push.
[Informe de corrección](PHASE7-D086-UID999-STARTUP-FIX.md). Siguiente: revisión del resultado antes de
continuar despliegue coordinado yensayos; propuesta anterior deUSERroot descartada.

## D086 — fallo de arranque; ROLLED BACK / BLOCKED

Despliegue candidato19af4754… falló antes deAPI porUSER999 incompatible con
entrypoint heredado que usa gosu. Rollback coordinado completado: D08109774c5b…
healthy, agente/src originales restaurados yChatterbox deshabilitado. Cero
inferencias: A/B/C yefectos NOejecutados por parada crítica. Backupnuevo118archivos
restaurado externamente; D081/82/84/85 revalidados. Perfil/ref/6WAV/111archivos y
27configsPVE intactos; otros17LXC sin cambios,OOM0,swap0,PSIlocal0. Disco100GiB,
59,852GiB libres; pool124,152GiB/31,03%. Reconciliaciónrollback no-op.
[Informe D086](PHASE7-D086-QWEN-CHATTERBOX-VALIDATION.md). Siguiente: autorización nueva para corregir contrato de
startup yvalidarlo aislado conentrypoint real antes de repetir despliegue/ensayos.
No se corrigió ni redesplegó traselfallo. Sincommit/push; D081 ACCEPTED intacto.

## D085 — preparación bilingüe, Chatterbox y efectos DONE; despliegue TODO

Candidato D083 preservado por16hashes. Qwen es/en preparado,1200caracteres,
FP32/0.6B/42 yA/B intactos. Chatterbox MultilingualV3 aislado,240caracteres,
5archivos/2,989GiB verificados y113paquetes fijados; sinVCSflotante. Efectos
Robotic,Radio,EchoChamber yDeepVoice preparados por generación conDSP nativo.
UI completa compila;11Python+5UI D085,14API,8envíos deefectos y4DSP sintéticos PASS;
regresiónD08310Python+4UI PASS. Backupnuevo117archivos restaurado externamente;
D084 completo SHA revalidado. Entorno4,796GiB; quedan60,025GiB enCT y124,155GiB
físicos enpool/31,03%, reserva20%respetada. D081healthy/mismoID/inicio/fuentes,
perfil/ref/6WAV/checkpoints intactos,27configsPVE idénticas yotros17sin cambios.
Sin inferencia real, despliegue, recursos/guardas modificados, commit/push.
[Informe D085](PHASE7-D085-QWEN-BILINGUAL-CHATTERBOX.md). Siguiente: revisión yautorización separada de despliegue
coordinado yensayos cortos A→B→C; calidad/RAM/latenciaCB aún pendientes.

## D084 — ampliación SSD CT627 DONE técnico

Rootfs local-lvm50→100GiB yext4 verificados en caliente, mismoUUID/PID/appsinreinicio.
Disponibles65,494GiB; poollibre124,605GiB/31,14%, reserva20%respetada. Backupcompleto
HDD17,651GiB verificado conextracciónaislada,SQLite/modelos/111archivos/permisos.
Terraformrefresh-only exclusivo627 aplicado; planfinaldirigido0cambios. Otros17LXC
sin cambios,OOM0,perfil/referencia/historial/WAV/checkpoints intactos. D081 sigue
ACCEPTED / PRODUCTION; candidatoD08316archivos conservado. Sin inferencias,descargas,
Chatterbox,reinicios,commit/push. [Informe D084](PHASE7-D084-CT627-SSD-RESIZE.md).
Siguiente: Qweninglés yChatterbox enintervención separada; D084cerrada.

## Antecedente D083 Voicebox — auditoría SSD previa a D084

Prioridad: rootfs62750→100GiB enlocal-lvm/SSD, no mp0HDD. Pool400,086GiB,
usados275,051/libres125,035; metadatos2,794%; VGsinextents, sobreasignación
808→858GiB lógicos. Viable para Docker/Chatterbox previsto, condicionado areserva
global ysnapshots; no es reserva física exclusiva de50GiB. Hotgrowth ext4 soportado,
no ejecutado. [Cifras, procedimientoIaC yrollback](PHASE7-D083-CT627-SSD-CAPACITY-AUDIT.md).
En D083, D081 seguía ACCEPTED / PRODUCTION conrootfs50GiB; imágenes,recursos,guardas,
perfiles ydatos intactos. CandidatoQwenbilingüe ytests conservados; Chatterbox
pausado. No resize,descargas,movimientos,reinicios,inferencias,commit/push.
Propuesta autorizada y ejecutada posteriormente en D084; no aplicar losplanes deauditoría.
Estaentrada es F7.4; elD083 de monitorización inferior esunaintervención separada.


## D083 — visibilidad y alertas recuperadas; latencia cAdvisor pendiente

12 de noviembre de 2026, Europe/Madrid. Incidencia operativa de las fases 1/2/5/6.
Prometheus y Alertmanager (610) y Blackbox (616) estaban parados tras el reinicio.
Recuperados sin recrear contenedores ni cambiar imágenes o volúmenes. Política
`restart: always` en Compose y runtime; backup verificado y segunda aplicación
sin reinicios. Grafana: datasource OK, 18 hosts y CPU LXC, 19 sondas.
FIRING y RESOLVED de la prueba desde CPU real recibidos y confirmados por el
propietario; prueba retirada, tres envíos Telegram y cero fallos.
Recuperación central DONE técnico y cadena aceptada. Observación de 180 s / siete
muestras con timeouts intermitentes de cAdvisor en 618/623: estabilidad global
no acreditada, seguimiento TODO. Última lectura: 17/18 cAdvisor, CT 618 con timeout.
CRM API en 618 realmente parada, alerta FIRING; aplicación sin modificar.
Vigilancia externa a PVE propuesta, sin desplegar. Sin commit/push; cambios ajenos
preservados. [Informe y límites](PHASES-D083-MONITORING-RECOVERY.md).
Siguiente: diagnosticar latencia cAdvisor 618/623, tramitar recuperación CRM por
separado y diseñar vigilancia externa para caída total de PVE. F7.4 intacta.


## D082 — D081 ACCEPTED / PRODUCTION; Fase7.4 DONE / ACCEPTED

El propietario escuchó yaceptó voz ycontenido el12nov2026. Referencia final:
1059caracteres,57,36s continuos,total676,18s,EOS ycheckpoint íntegros,picoCT9,625GiB,
sin nuevosOOM. No narraciones5–10min validadas. Mismos recursos/modelo/arquitectura.
Cierre de implementación7.4 DONE / ACCEPTED; publicaciónGitD082 confirmada en
main/origin medianteSHA remoto yverificación productiva sin reinicios. No se cierran otrasfases. [Informefinal](PHASE7-D082-VOICEBOX-FINAL-ACCEPTANCE.md).
Siguiente: uso normal dentro delalcance aceptado. Intervención cerrada; sin nuevas
funcionalidades, inferencias de prueba ni optimizaciones.

### Antecedentes D081

## D081 — versión funcional consolidada; WAV continuo57,36s generado

12nov2026 Europe/Madrid, Fase7.4 IN PROGRESS. D080 aceptado como referencia técnica.
Mismo runtime/recursos/guardas, sinrestarts; backups externos verificados deambas
imágenes y103archivos/SQLite/checkpoints. ReconciliaciónD079 corregida,idempotente.
ÚnicoenvíoUI1059caracteres: EOS718,checkpoint1029×16, WAV57,36s,total676,18s.
PicoCT9,625GiB,swapmáx4KiB,PSIlocal0/OOM0; workersfinalizados,Voiceboxhealthy.
Duraciónligeramente superior a50–55; cuatrovariantesASR pendientesdeescucha, no
aceptación automática devoz olectura. Originales/perfil/checkpoints protegidos.
[Sistema,backups,resultado ylimitaciones](PHASE7-D081-QWEN-CONSOLIDATION.md). Siguiente: escuchar; no másensayos.

### Antecedentes D080

## D080 — recursos DONE técnicos; WAV continuo28,56s generado

12nov2026 Europe/Madrid, Fase7.4 IN PROGRESS. CT62715360MiB RAM ampliada en caliente
mediante recetaIaC yreconciliaciónTerraform; plan exclusivo627, final0cambios.
CPU3/swap2048/disco50 intactos. GuardaCT14GiB, workerhard9GiB/stop8,2GiB.
Preflight predictivoPASS; único job7f348e97… completado, sin segmentación/retries.
EOS358tokens ycheckpoint669×16; WAV28,56s en362,18s. PicoCT8,612GiB,
swap4KiB, sinOOM. Objetivo55–60s aún pendiente; calidad pendiente deescucha.
Perfil y77archivos protegidos preservados; Voicebox/exporters saludables.
[Informe D080](PHASE7-D080-QWEN-15G.md). Siguiente: escuchar elWAV ypreparar una validación60s separada.

### Antecedentes D079

## D079 — corrección desplegada; ensayo BLOCKED por preflight

Seguimiento12nov2026, Europe/Madrid. Fase7.4 **IN PROGRESS**.
Reclamación selectiva de cinco blobs: file reducido1,051445GiB, sin borrados.
Voicebox D079 healthy; admisión predictiva y mensaje de checkpoint corregidos.
36pruebas PASS, segunda aplicación sin recreación. Inicial4,533GiB +4,5 +0,5
proyecta9,533GiB >guarda9,5: **no se cargó Qwen ni se lanzó generación**.
Perfiles, referencia, grabaciones, historial y jobs anteriores conservados.
Recursos/guardas intactos. Siguiente: revisar margen adicional en una intervención
separada; no continuar ensayos automáticamente. [Informe D079](PHASE7-D079-QWEN-CONTINUOUS.md).

### Antecedentes D078

## D078 — diagnóstico DONE; narración desde Voicebox BLOCKED

Seguimiento12nov2026, Europe/Madrid. Fase7.4 **IN PROGRESS**. Alcance exclusivo:
lectura y preparación local; no nuevas inferencias ni cambios de producción.
Dos jobs del mismo texto573caracteres fallaron durante preparación de referencia,
antes de prefill/generación:86dde73b… y73a3755f… (actual historial). **0tokens nuevos,
sin EOS ni checkpoint**, B no iniciado. No se pueden recuperar desde Decoder.

Cambio principal respecto a D077: baselineCT3,896→5,30–5,44GiB, casi todo cachéfile;
anon inicial≈0,35GiB. Al cargar modelo ypreparar la misma referencia, CT9,70–9,78GiB
activó guarda9,5. Swap0/OOM0; high/reclaim sí ocurrió. Worker ML idéntico aD077,
no segundo modelo residente. El texto no llega al modelo hasta después de esa etapa.
La caché aumentó durante el archivadoD077;1,41GiB residentes actuales encontainerd,
con cinco blobs candidatos concretos que suman1,05GiB. No todos son liberables ya.

Propuesta mínima **no ejecutada**: consejo de reclamación acotado a esos cinco
blobs, sin borrar ni purga global, medir margen y conservar todas las guardas.
Después, ensayo continuo60s solo con autorización. No hay evidencia que obligue
asegmentar: D076 ya produjo812pasos≈64,96s nominales conEOS, aunque sinWAVfinal.
Robustez posterior: prompt reutilizable y carga selectiva de componentes FP32.

La UIretry reutiliza el ID; el backend bloquea cualquier carpeta y afirma checkpoint
sin comprobarlo. Política local preparada,6testsPASS: B solo con checkpoint íntegro;
sincheckpoint, nueva inferencia por acción explícita conotro attemptID y errororiginal
conservado. No borrar trabajos ni reiniciar modelos para sortear el bloqueo.

[Informe D078 yplan seguro](PHASE7-D078-QWEN-DIAGNOSIS.md). Voicebox/agente siguen vivos, pero liveness no
acredita generación larga. Perfil/grabaciones/checkpoints y recursos intactos;
no otrosLXC/CT618/pipeline, commit ni push. Detenido para revisión.

## D077 — Qwen personal aceptado y Voicebox productivo DONE técnico

11 de noviembre de2026, Europe/Madrid. **Fase7.4 IN PROGRESS**: duración55–60s
pendiente. El propietario autorizó ensayo único con texto nuevo e integración
productiva; confirmó «Sí, voz y texto correctos» después de escuchar la muestra.

A→B300/context25 PASS: Base0.6B FP32/SDPA, referencia real, semilla42 y3hilos.
EOS136tokens en95,547s; checkpoint447×16 persistido/verificado, A finalizado antes
de B. WAV10,8s/24kHz/mono/PCM16; total183,041s. PicoCT A8,141GiB/B5,660GiB,
RSSHWM A5,592/B2,276GiB;swap0/PSIlocal0/OOM0. No120 ni segundo ensayo.

Voicebox healthy con imagen qwen-isolated-d077 y cola privada, sin Qwen residente
ni Docker socket. AgentePVE voicebox-qwen-627 exclusivamente627, sin puertos nuevos;
A/checkpoint/PID0/B, guardas conservadas. CT3CPU/10GiB/2GiBswap; workerhard9GiB,
guardaCT9,5GiB. UI/API/historial/descargas conservados. Nuevo WAV aceptado publicado
en historial deEduardo, sin inferencia adicional. Perfil/samples idénticos al backup;
Kokoro/Piper conservados. No otrosLXC/CT618/pipeline, commit ni push.

23tests runtimePASS; backup68archivos y restore SQLite verificados fueraCT, imagen
original conservada y nueva archivada. Incidencia de permisos del candidato resuelta
con rollback real y gateUID999 previo; permiso del WAV nuevo corregido sin tocar
originales. Segundo deploy sin recrear app. Observación180s/7muestrasPASS, sin nuevos
errores/OOM/swap; Prometheus9090 sigue como incidencia previa fuera de este alcance.

[Informe y uso productivo](PHASE7-D077-PRODUCTION.md). Próximo paso: uso de usuario y posterior validación
específica55–60s. No se ejecutó otra inferencia real porAPI: se probaron componentes,
historial/descarga y rechazos. Los apartados siguientes son históricos.

## D077 — preparación del checkpoint y decoder independiente DONE

11 de noviembre de 2026 (Europe/Madrid). Fase 7.4 **IN PROGRESS**.
**Preparación/validación sin inferencia DONE; ensayo real TODO, sin autorizar.**
Dos procesos exclusivos: A persiste referencia+códigos y finaliza; B carga solo las
271 entradas del decoder, después de comprobar PID0 y cgroup vacío. Checkpoint
privado en disco del job, NPY int64 sin pickle, manifest/hashes y commit atómico;
recorte de referencia fiel al backend. Bloques300/context25 por defecto;120 es
experimental y no se selecciona automáticamente.

17 tests locales PASS. En CT627: imports y layout meta sin pesos reales PASS,
escritura sintética y recuperación desde otro contenedor PASS, prueba padre+hijo
cancelada con PID0/cgroup vacío y retirada solo del worker propio. Segunda preparación
idéntica no cambia revisión ni recrea servicios. D076 no contiene checkpoint real
recuperable. Job narracion01 preparado; **ningún peso cargado ni WAV generado**.

CT627 conserva3CPU/10GiB/2GiBswap, workerhard9GiB y guardaCT9,5GiB. Voicebox healthy,
Eduardo/originales/transcripción intactos, Kokoro/Piper descargados;27 configs PVE
sin cambios y0OOM nuevos. Exporters localesHTTP200; Prometheus9090 sigue inaccesible,
incidencia previa sin intervenir. No otrosLXC/CT618/pipeline ni commit/push.

Siguiente paso: revisar [D077](PHASE7-D077-CHECKPOINT-DECODER.md) y autorizar separadamente un único ensayo
A→B300 para medir el efecto de liberar Talker. RAM real del decoder, WAV y calidad
siguen pendientes; no se afirma equivalencia acústica300/120. D076 siguiente es histórico.

## D076 — EOS confirmado; decoder detenido por guarda de memoria

Estado vigente: 11 de noviembre de 2026 (Europe/Madrid). Fase 7.4 **IN PROGRESS**.
Recursos CT627 **DONE**: 3 vCPU, 10 GiB RAM y 2 GiB swap, aplicados en caliente y
reflejados en IaC. Voicebox y CT627 no se han reiniciado durante la intervención.

Tras la autorización explícita de máximo 15 minutos, se ejecutó un único intento02:
Base 0.6B, FP32/SDPA, tres hilos, referencia y transcripción reales de Eduardo.
**Talker emitió EOS: 813 tokens en 634,226 s (1,282 tokens/s)**. Llegó al decoder,
pero el supervisor lo detuvo por CTmemory.current **9,533 GiB > guarda9,5 GiB**.
Worker cgroup máximo5,984 GiB; RSS muestreado6,406 GiB. CT al parar: anon5,906 GiB,
file3,298 GiB. Swap0, PSI local0, nuevos OOM0. Total701,542 s; no fue timeout.
No hay WAV y no se repitió. Objetivo55–60 s **BLOCKED**, sin aceptación de voz.

Voicebox healthy, perfil Eduardo y originales intactos; todos los configs PVE
conservados. Kokoro/Piper siguen descargados; no nueva síntesis funcional. Tras la
parada CT≈3,89 GiB (anon0,35/file3,30), CPU≈0,009 cores, swap0. Los36 exporters
respondieron, uno tras repetir lectura por timeout. Prometheus9090 sigue inaccesible
como antes del ensayo; Grafana DBok. No se acredita cadena central ni alertas.

**Siguiente paso propuesto, sin ejecutar:** persistir códigos antes del decoder,
liberar Talker y evaluar bloques internos300→120 pasos conservando contexto25.
El código instalado ya usa chunking; no es un flag público del wrapper. Mantener
recursos y guardas actuales; no otro piloto sin autorización. Sin cambios en otros
LXC, CT618 o pipeline; sin commit/push. [Informe D076](PHASE7-D076-LONG-NARRATION.md).
Los resultados D075 siguientes son históricos.

## D075 Fase B — intento único FP32 concluido F, sin carga de Qwen

11nov2026,Europe/Madrid. Preflight60sPASS:host≥9,345GiB disponibles,CTPSI0,swap
estable412MiB,sinjobactivo/59UP/disco19GiB. Se lanzó una vez workeraislado CPUFP32
SDPA solicitado,max_new_tokens64,j2/interop1,deadline≤300s yguardas6GiBworker/7GiBCT.
**F: error de cachéNumba/librosa enimportación**, antes decargar pesos/prepararref/
generar. RootFSROsinNUMBA_CACHE_DIRtmpfs: omisión deconfiguración delpiloto.
Worker8,205s,total14,326s,RSSHWM483MiB;0tokens,0WAV,0cargas demodelo. No prueba
defalloFP32/SDPA ni benchmarkdemodelo. No segundo intento porlímiteexpreso.

Proceso paradoRunningfalse/PID0,ExitCode1,0OOM;Voiceboxmismaimagen/ID/iniciohealthy,
Eduardo/referencia/originalintactos.59UP/GrafanaPromPASS,0alertas/nuevosOOM,27configs
PVEconservadas. NoCT618/cAdvisor/otrosLXC/recursos/pipeline/commit/push.
Correcciónpropuesta `NUMBA_CACHE_DIR=/tmp/numba`, no aplicada ni repetida; requeriría
otro lanzamiento autorizado. Fase7.4INPROGRESS; intentoDONE,validaciónFP32BLOCKED.
**Detenido para revisión.** [InformeFaseB](PHASE7-D075-QWEN-FP32-PHASE-B.md).

## D074 ejecutado y D075 Fase A terminada — DONE

11nov2026, Europe/Madrid. Se ejecutó la aprobación exacta del manifiesto
d2396813…fc8b00: **105/105 elementos retirados**,61rutas y44cacheIDs; sin limpieza
globalDocker. Espacio libre7,056→18,997GiB, +11,941GiB reales. Imágenes, modelos,
contenedores,volúmenes,backupscomprimidos,voz/perfil/referencias/audios protegidos
conservados. Sin reinicios,recursos,CT618/cAdvisor,otrosLXC,pipeline,commit/push.

FaseA de segundaopinión: i5-6500/4cores4threads/AVX2FMA/sinBF16nativo; dosDIMM8GB
en canalesA/B. PyTorch2.8CPU real: BF16 frenteFP3210,48–146,33× máslento en matrices
y44,19× enconv1d pequeño, sin cargarQwen. Modelooficial hereda8192tokens; backendno
acota petición. NoEOSdefectuoso demostrado. CINT8D072 sí acotado312frames, último50;
codecconcurrente/WAValfinal, sobrehilos/decoder/ref larga aún pendientes de prueba.

Memoria finalCT: anon0,225/file3,192/kernel0,365GiB; swap413MiB tras releerbackups,
sinOOM. No cache/swapforzados, no interpretarcurrent comoRSS. Preflight detectó y
resolvió auxiliaresSQLite vacíos creados por chequeoD074 (DB/tars intactos), helperAPT
inactivo yselectorbooleanocache sincoincidencias, antes de ampliar ninguna eliminación.

Voiceboxhealthy/mismaimagen/ID/inicio, Eduardo/originales intactos; K/Pdisponibles.
59targetsUP/18Node/18cAdvisor, Grafanadb/dashboards/proxyPromPASS,0alertas actuales,
0OOM/erroresproductivos nuevos,27configuracionesPVE intactas. No nueva generación.
**Fase7.4 IN PROGRESS; FaseADONE,FaseB TODO yno iniciada.** Detenido para revisión
del diagnóstico antes de inferencia. [Informe FaseA](PHASE7-D075-QWEN-HYPOTHESES-PHASE-A.md),
[limpiezaejecutada](evidence/2026-11-11-d074-execution.json).

## Histórico D074 — preparación previa a la aprobación

11nov2026, Europe/Madrid. **Preparación DONE; Fase7.4 IN PROGRESS.** Lista cerrada
de105elementosCT627,11,946GiB potenciales:44cacheIDsBuildKit no usados/compartidos,
47rutasAPT/buildpúblico y14backups expandidos duplicados. SHA256manifiesto
`d2396813e51c98e171052f0bc8765c69476467db53b098d89727954474fc8b00`.
14/14expansiones↔tar idénticos, manifiestosválidos/SQLiteok,14copiasexternas con
SHA256idéntico. Conservar comprimidosCT+externos, modelos,perfil/originales/audio,
volúmenes eimágenesrollback. **0borrados y0cambios de recursos/reinicios.**

cAdvisor618healthy,0reinicios/0OOMnuevo,2880scrapes24hUP; límite128MiB tocado.
Propuesta opcionalIaC256MiB/384MiBRAM+swap/CPU0,50, solo local yno aprobada; no
condición previa impuesta aQwen. No Budibase/CRM/API/otroscontenedores modificados.
Voiceboxhealthy/Kokoro/Piperdisponibles,grabaciones/perfilintactos;18Node/18cAdvisor
y59targetsUP,0nuevasalertas/OOM. HostDiskFilling627FIRING previo sigue activo.
27configsPVE intactas,sinpipeline,commit/push. QwenC ymodelos preservados, sin nueva
inferencia enpreparación; voluntad decontinuarQwen registrada como siguiente objetivo.

Detenido para aprobación de **[lista exacta105](PHASE7-D074-CLEANUP-LIST.md)** antes de eliminación;
CT618 requiere permiso separado si se decide aplicar propuesta. [InformeD074](PHASE7-D074-CONTROLLED-MAINTENANCE.md).

## D073 — capacidad auditada; sin limpieza ni nueva inferencia — DONE

11nov2026, Europe/Madrid. Fase7.4 IN PROGRESS; vozQwen larga BLOCKED. Auditoría
de solo lectura: host15,50GiB físicos/9,07GiB disponibles en snapshot; límitesLXC
activos55,61GiB no son reservas. SinQwen,PSIfullhost alcanzó5,67% en60s; stall
host1,189s/cAdvisor6181,190s/CT6270,000029s, cAdvisor618 a128MiB y+4918eventosmax.
Fuente de presión actual independiente deQwen demostrada; causaexactaD072 no
reconstruida sinPSIcgroup histórico. No cambios enCT618 ni otrosLXC.

CT627 disco7,056GiB libres; Docker/containerd17,482GiB ybackups13,700GiB.
PropuestosA4,748GiB temporales/cache yB7,198GiB copiasbackup expandidas condicionadas
a integridad/restore/retención: hasta11,946GiB, **0bytes eliminados/archivados**.
Modelos,perfil,originales,historial eimágenesrollback protegidos. Voiceboxhealthy,
mismaimagen/ID/inicio,0jobs/modelosactivos; K/Pdisponibles yWAVsD072PASS legibles,
sin nueva generaciónD073.59targetsUP,HostDiskFilling627FIRING sinresolver;27configs
PVE intactas,otros17CTgestionados sin cambios; sinpipeline,recursos,commit/push.

Recomendación: revisar límitecAdvisor618 mediante permiso separado, decidir limpieza
acotada tras revisar informe, no ampliarRAM ni otroQwen ahora. **Detenido para
revisión del propietario; ninguna limpieza/corrección ni nuevo piloto autorizado.**
[Informe D073](PHASE7-D073-CAPACITY-AUDIT.md).

## D072 — Qwen C/BLAS: piloto detenido por seguridad

11nov2026, Europe/Madrid. **Fase7.4 IN PROGRESS; diagnóstico/piloto acotado DONE,
clonación optimizada y narración BLOCKED.** Base0.6B INT8 carga5,738s y comienza
ICL real; sin WAV. Corte~123s porPSIfull del host sostenido≥2%, pico9,10%.
PicoRSS3,697GiB,worker3,712GiB,CT5,094GiB,OOM0; no prueba de exceso del límite7GiB.
Parada exclusiva del piloto3,406s,PID0, sin reiniciarVoicebox/CT. NoINT4/BF16
ni15/30/60s tras fallo corto. No sustituir producción ni declarar voz aceptada.

ProducciónD069healthy, referencia/original/perfil intactos, sin trabajos activos.
Kokoro/Alex2,58s/8,745s yPiper2,113s/2,029s comprobados después;59targetsUP.
**Aviso de discoCT627:7,1GiB libres/14,43%,HostDiskFilling PENDING**; no limpieza
ni borrado de imágenes/backups. ConfiguracionesPVE ajenas conservadas; sin pipeline,
ampliación,commit/push. OpenVoiceD071 rechazado por propietario y parado.
Recomendación: optimizar/diagnosticar más, sin descartar porRAM ni integrar.
Siguiente: revisar presiónhost y remediación acotada de espacio antes de otro piloto;
WAV y escucha necesarios antes de promover. [Informe D072](PHASE7-D072-QWEN-C.md).

## D070 — cancelación recuperada; Qwen largo bloqueado

11nov2026, Europe/Madrid. **Fase7.4 IN PROGRESS para narración personal de un minuto.**
D070 diagnóstico/cancelación/comparación **DONE**; D069 conserva solo la aceptación
de su muestra corta. Trabajo d7ce3d31 de896caracteres: tras~20min seguía en fase
de tokens. La API marcó cancelado pero el hilo nativo seguía a~1,97núcleos. Con
autorización adicional expresa se reinició únicamente DockerVoicebox, sin reiniciar
CT627 ni cambiar imagen, perfil, referencia, recursos u otrosLXC.

Verificación real: healthy, sin trabajos activos ni inferenciaQwen residente; CPU
prácticamente en reposo, referencias/originales idénticos, sinOOM. Kokoro yPiper
generan audios breves en helpers offline sin perfiles nuevos.59targetsUP/sin alertas;
configuracionesPVE ajenas conservadas. Snapshot privado previo al reinicio y copia
restaurada fueraPVE; backupsD069 retenidos. No pruebasQwen largas, motores nuevos,
pipeline, commit ni push.

Comparación por código/documentación/metadata, no benchmarksCPU inventados:
OpenVoiceV2+MeloES es primera candidata propuesta; XTTSv2 alternativa si la identidad
no resulta aceptable; ChatterboxMTL tiene mayor presión de carga y riesgo de soporte.
Tiempos yRAM alternativos aún sin medir enCT627. Siguiente: revisar propuesta antes
de descargar/desplegar un nuevo motor. No autorización implícita de piloto.
[Informe, comparación y evidencias](PHASE7-D070-CPU-ALTERNATIVES.md).

## D069 — perfil personal único y primera muestra Base — DONE, aceptada

El propietario sustituye el objetivo de voces adicionales por su voz real. CT627
conserva3vCPU,7GiB,swap512MiB,50GiB. Perfil único **Eduardo — Mi Voz**,
`1fd00418-2a79-4178-883f-af6c3f5e07ee`, referencia real ytranscripción confirmada.
Grabación preservada yverificada fueraGit/enalmacenamiento privado persistente.
Ocho perfiles sobrantes retirados tras inventario, backup/restore yexports privados;
no motores desinstalados ni catálogos integrados borrados.

Guard0.6B corregido porUUID real (buscaba nombreantiguo);1.7B bloqueado por tamaño.
**Base0.6B generó WAV6,40s en106,86s**: prompt23,85s,tokens41,27s,codec33,37s.
Cgroup observado5,18GiB,HWM4,68GiB,swap+5,32MiB,OOM0; no cortes.
El propietario confirma parecido, contenido yacento: **ACCEPTED_BY_OWNER**. No60s
validado ni rendimiento de narración larga demostrado. Los cierres D068 inferiores
son históricos; ya no se exige perfil masculino/femenino ni otras grabaciones
para iniciar la clonación, puesto que la referencia real ya está incorporada.

Fase7.4/D069 **DONE — Accepted** para perfil único yprimera muestra.
[La muestra personal](http://192.168.1.127:17493/audio/925f8b71-6ad7-46f0-a48a-ffa3881004ef)
ya está aceptada. Siguiente: uso de la voz personal; narración larga requiere
validación separada. [Informe D069](PHASE7-D069-PERSONAL.md).
No otrosLXC,pipeline,recursos,commit nipush.

## Histórico D068 — 7 GiB y dos voces operativas; Qwen bloqueado

2026-11-10 (Europe/Madrid). **Fase 7.4 IN PROGRESS.** CT627: **3 vCPU,7168 MiB,
swap512 MiB,50 GiB**; plan inicial solo memoria627 y un reinicio, sin recrear LXC.
Kokoro/Alex conservados y Piper es_ES-sharvard F operativo por API, con muestras
reproducibles masculina/femenina. Edad/acento/calidad pendientes de escucha.
Ocho perfiles; personal no creado hasta grabaciones reales, originales privados
 yflujo Base0.6B implementado/guardado, sin descargar ni probar clonación real.

Qwen se instrumentó por etapas: códigos reales y entrada al codec, no deadlock
observado del generador. Probes finitos parados por PSIfull2,51% yswap+80,94MiB;
pico cgroup4,97GiB y ceroOOM. No PruebaA completa niB/C, sin tiempo por minuto.
Los600s anteriores eran el plazo del supervisor; causa completa sin determinar.
No forzar másRAM ni otra carga tras el veto. CustomVoiceCPU bloqueado enproducción.

Imagen operativa PiperR2 fijada y archivada (27blobs verificados); originalD063
retenida. Serialización real probada: dos trabajos completados, máximo1modeloTTS,
mutación concurrente409; doble deploy sin recrear/reiniciar. Otros17CT y59targets
conservados; observación final ybackup/restauración enel informe. Una muestra antigua
D063 ausente se recuperó con suUUID/WAV exactos sin revertir datos nuevos; origen
no determinado, no se emitieron borrados. No pipeline, commit ni push.

Siguiente: escucha/aceptación de muestras y grabaciones reales cuando elpropietario
quiera. Clonación noDONE sinprueba real; diagnóstico adicionalQwen solo propuesta.
[Informe y evidencias](PHASE7-D068-VOICEBOX.md).

## D067 — piloto 6 GiB terminado sin audio Qwen; recuperación PASS

2026-11-10 (Europe/Madrid). **Fase 7.4 IN PROGRESS**. Piloto ejecutado: Qwen
CustomVoice0.6B BF16/SDPA cargó (3,87 s interna/9,84 s API), pero la frase corta
agotó el plazo operativo600 s sin WAV. No se ejecutaron30/60 s. Pico cgroup
incluida parada4,22 GiB, RSS observado3,03 GiB, swap4 KiB, ceroOOM. Es un fallo
por timeout, no por superarRAM. No se demuestra velocidad ni viabilidad de60 s.

Configuración final restaurada: **3072 MiB,3 CPU,swap512,disco50**, imagen original,
Kokoro/Alex verificados. El retorno automático de imagen funcionó; el plan guardado
RAM falló por un manifiesto modificado durante el ensayo y se recuperó con un plan
nuevo revisado solo627. Automatización corregida localmente, no repetir piloto.
Recreación Docker conserva7 perfiles y25 hashes; segunda aplicación Compose sin
recrear/reiniciar. Otros17 CT intactos,59targetsUP,Grafana Fleet/DetailsPASS.
Observación180s/7PASS; TerraformNotes solo627 y segundaaplicación0/0/0;
clienteAPIKokoro realPASS. Backupfinal restaurado:39archivos/13audios.

Masculino basado enAlex con muestra real; femeninoSerena registrado pero
**BLOCKED: sin muestra y sin acento español validado**. Personal sinID ficticio;
procedimiento deWAV privado preparado, Base0.6B sin carga/inferencia probadas.
Los tres rechazados siguen conservados. No pipeline, commit ni push.
Siguiente: revisión auditiva masculina y decisión sobre diagnóstico de rendimiento
Qwen; no recomendar másRAM ni promover esta candidata. [Informe](PHASE7-D067-QWEN-6G.md).

## D066 — piloto ejecutado y restaurado; Qwen no aceptado

2026-11-10 (Europe/Madrid), **Fase 7.4 IN PROGRESS**. D066 **DONE como ensayo
controlado**, resultado Qwen **FAIL por parada preventiva**, recuperación **PASS**.
CustomVoice 0.6B cargó realmente en CPU BF16/SDPA (3,81 s de carga interna;
9,83 s por API). En la frase corta alcanzó 3,54 GiB de cgroup y 2,50 GiB RSS:
se detuvo al superar el umbral de 3,5 GiB. Sin OOM; no terminó audio Qwen ni se
probó la narración de 60 s. No se demuestra todavía viabilidad de narración.

Rollback automático: imagen original, Kokoro y Alex verificados; RAM actual
3072 MiB, máximo temporal 4096 MiB. Observación posterior 180 s/7 muestras PASS,
18 Node/18 cAdvisor/19 Blackbox UP; configuraciones de los otros 17 CT intactas.
Perfiles y muestras rechazados conservados, sin borrados. Sin cambios al pipeline,
sin commit/push. Recomendación propuesta: optimizar más antes de otro ensayo,
sin promover Qwen ni descartar el hardware solo por pesos teóricos. Autorización
D066 consumida por este piloto; siguiente paso: revisar resultados y una eventual
propuesta de optimización con nueva autorización, sin repetir la prueba tras HALT.
[Informe](PHASE7-D066-QWEN-PILOT.md).

## D065 — revisión Qwen optimizada, diagnóstico previo terminado

**Fase7 IN PROGRESS.** CT627 sigue operativo con3vCPU,3072MiB RAM,512MiBswap y50GiB.
D064 creó cuatro candidatas y amplió2→3GiB por18,4%RAMlibre/PENDING, con backup,
restore yplan solo627. Reboot/persistencia/Kokoro posteriorPASS;180s/7muestras,
18Node/18cAdvisor/19BlackboxUP, sinOOM; segundaaplicaciónTerraform ycatálogo sin cambios.
El propietario considera **Alex aceptable** y descarta Dora/Santa/Emma nuevos.
Sus perfiles siguen conservados hasta la revisión previa solicitada; originalD063
protegido. No se asignan edades ni certificación adicional deacento.

D065 reabre viabilidad: backendactualCPUFP32, peroBF16 puede reducir pesos0.6B a~2GiB.
Operadores pequeñosBF16/FP16CPU PASS; no son cargaQwen ni prueba denarración.
Transformers4.57.3 ignora low_cpu_mem_usage. Descarga alvolumen sin carga es posible;
Kokoro puede mantenerse endisco yliberarse deRAM. Cuantización no integrada enelfork.

[Diagnóstico/recomendación](PHASE7-D065-QWEN-OPTIMIZATION.md),
[catálogo/resultadosD064](PHASE7-D064-VOICES-QWEN.md).
**PruebaBF16, descargaQwen, ampliación4GiB ylimpieza: preparadas, NO ejecutadas**
después de laúltima instrucción. Antes de más cambios productivos elpropietario exige
presentar diagnóstico yrecomendación. Siguiente: revisar prueba0.6B secuencial,
piloto y~60s bajo4GiB, conmediciónRSS/cgroup/swap/OOM yrollback. No pipeline, otrosCT,
umbralesPrometheus, commit ni push. D063 conserva su cierre histórico deprovisioning.


## D064 — catálogo español y diagnóstico Qwen — IN PROGRESS

2026-11-10 (Europe/Madrid). Autorizado soloCT627: auditar perfiles/modelos, conservar
Kokoro y sus perfiles, generar muestras comparables y evaluar Qwen dentro del límite
máximo4GiB. Ampliaciones3/4GiB solo justificadas por medición/capacidad, con backup,
rollback y reinicios documentados; no crear/reemplazar CT, tocar otrosLXC, reglas
Prometheus, pipeline, exposiciónWAN ni commit/push. No aceptar acento/edad/calidad
sin revisión auditiva del propietario. D063 conserva su cierre técnico previo.
Primero distinguir error deperfil de disponibilidad/modelo y presupuestar tensores
CPU antes de descargas/cargas. [Informe](PHASE7-D064-VOICES-QWEN.md).


## D063 — primer provisioning real Voicebox — DONE técnico

CT627 **infra-voicebox** operativo en http://192.168.1.127:17493, solo LAN.
3vCPU, **2048MiB RAM**,512MiB swap,50GiB local-lvm. Se comenzó con1080MiB de
plantilla106 y se amplió1536→2048MiB por mediciones, según permiso del propietario.
SSH por clave y hardeningD062 realesPASS; incidenciaDSA recuperada sin reemplazo.
Kokoro CPU/español: WAV24kHzmono6,46s generado en12,94s y recuperado porcliente.
Persistencia trasreinicio, backup/restauraciónaislada eimagen exacta archivadaPASS.

Cobertura18Node/18cAdvisor/19BlackboxUP,18filas Fleet saludables ysinUNKNOWN;
627 seleccionable enFleet/Details sin modificar dashboards. UptimePVEdelta30s.
600s/21muestras sinanomalías niFIRING/PENDING.17configuracionesPVE y56targets
previos idénticos. Terraformfinal0/0/0; Compose0recreaciones/0reinicios;
monitorización0escrituras/0recargas.16testsprovisioning y15inventarioPASS.

[Informe y17criterios](PHASE7-D063-VOICEBOX.md),
[resultado](evidence/2026-11-10-d063-result.json),
[inventario627](../inventory/627-LXC-INVENTORY.md).
SinUAT/escucha humana ni nuevoensayoTelegram; no se amplían dispensas anteriores.
API sin autenticación integrada acreditada, restringida porreglaLAN; otrosmotores,
concurrencia, rangoDHCP/retención yDRglobal pendientes. Primer intento1080MiB fallido
conservado en historial, seguido de tres audios completados. Sin commit/push.
Fase7 globalINPROGRESS;7.2/7.3 OUTOFSCOPE. Siguiente: uso interno/revisión del
propietario; integración futura delpipeline requiere intervención separada.

## Antecedente D-062 — cierre local anterior a D063

**Implementación local DONE; despliegue/aceptación real PENDING VERIFICATION.**
7.4 sigue READY FOR FIRST REAL PROVISIONING TEST. Bootstrap aditivo por pct exec,
clave pública del propietario, openssh-server, acceso por clave antes de endurecer,
sshd -t/-T, rollback y consola conservados; provider admite inyección opt-in con
conjunto completo de claves heredadas revisado. 15 tests provisioning +14 inventario,
dos mocks de un solo CT y parser real OpenSSH PASS. Sin producción, nuevos CT,
contraseñas modificadas, SSH de los17, commits ni push. Riesgo tainted tras fallo
del provisioner: recuperar y revisar estado; nunca reaplicar con reemplazo automático.
[Informe y límites](PHASE7-D062-SSH.md), [runbook](../runbooks/NEW-LXC-PROVISIONING.md).
Siguiente: autorización específica del primer CT real; ejecución productiva detenida.

## D-061 — cierre del alcance solicitado

**7.1 Git Consolidation: DONE.** Cinco commits principales publicados por SSH
normal, sin force; main/origin sincronizados0/0. Cierre documental separado.
**7.4: READY FOR FIRST REAL PROVISIONING TEST.** Flujo sobre módulo/inventario
existentes, dos fixtures con/sinDocker, Notes/ficha, exporters/targets/candidatos
preparados y dos planes mock1alta/0cambios/0destrucciones. Ningún CT creado.
**7.2 Security Hardening y7.3 Disaster Recovery: OUT OF SCOPE**, no DONE.
Cambios ajenos y secretos/estado/backups locales conservados fuera del commit.
[Informe](PHASE7-D061-EXECUTION.md), [Git](evidence/2026-11-10-d061-git-published.json),
[runbook](../runbooks/NEW-LXC-PROVISIONING.md).

## Fase actual

**Fase 6. Grafana & Dashboards — DONE**, conforme a los once criterios autorizados
D-060. Fases1–5 conservan sus cierres y límites de aceptación. **Fase7 IN PROGRESS**
con7.1 publicada D061 y7.4 DONE técnico delprimeralta VoiceboxD063;7.2/7.3 OUT OF SCOPE, no DONE.

Fleet Overview y LXC Details están desplegados, enlazados en ambos sentidos y
verificados en navegador. Los nueve dashboards son IaC, incluidos siete anteriores
preservados con UID, modelo y carpeta. Providers duplicados resueltos; receta
Compose con tres mounts efectivos e imagen actual fijada por digest.
Environment y tabla Componentes Docker no reaparecen en Fleet; Docker sí está en Details.

## Producción comprobada al cerrar F6 — histórico D060

Lectura **10 nov08:08 CET**:17/17 Node,17/17cAdvisor,18/18 Blackbox y exporter PVE UP;
sondas success1, tres checks periódicos Odoo/PG con resultado1, sin FIRING/PENDING.
Reglas F5 y catálogo de targets idénticos a baseline D060. Grafana disponible y
nueve dashboards provisionados. Salud consolidada de17 CT sin UNKNOWN y uptime real.
[Resultado](evidence/2026-11-10-d060-result.json).

CT 613 sin app de negocio verificada; Application N/A, sin exención por DEMO.
CT 621 ping JSONFocalboard; CT 623 Odoo8069+PG y CT 625 pg_isready periódicos; CT 618 readiness CRM.
CT 611/616 N/A solo como negocio; Monitoring real. STOPPED solo desde PVE.

## Validación y persistencia

Implementación/navegador09 nov:34 escenarios,663 consultas instantáneas/28 históricas,
654 frames reales, filtros y navegación CT/rango, sin errores. Uptime comparado con PVE
para17 CT, máximo20 s. Revisión10 nov y reaplicación final sin escrituras/recargas/
reinicios; sin cambios en Grafana activo ni reglas/targets.

Persistencia probada por arranque aislado del candidato exacto y SQLite consistente,
misma imagen, red none/sin puertos; nueve modelos cargados y carpetas conservadas.
Ensayo detenido y preservado. No recreación de Grafana productivo ni nueva UAT de apps.
[Ensayo final](evidence/2026-11-10-d060-recreation-replay-final-20261110.json).
Backups CT/fuera PVE y originales conservados, sin commits/push.

## Pendientes externos a F6

| Estado | Pendiente | Límite / siguiente acción |
|---|---|---|
| TODO | F4-05: scrape propio Grafana | Job aún ausente; sonda HTTP no lo sustituye |
| IN PROGRESS | F4-06: observabilidad completa del host | Estado/uptime CT resueltos; host físico completo no aceptado |
| TODO | F7: secretos históricos/estado Terraform, SSH/TLS global, CI/herramientas y DR continuo | No resueltos por snapshots o cierre de dashboards |
| TODO | Digest EVA, prevenciónsGTM, UAT/GA4 y deriva inventario/discos | Requieren alcance específico; no certificados por HTTP/readiness |
| DONE | Consolidación Git curada D061 | Publicada; cambios funcionales ajenos conservados fuera del commit |

Límites representados:sin contador fiable de reinicios Docker; capacidad del filesystem
en vez decuota PVE/Terraform; descripción decontrato dealerta con evaluación enlazada
a Prometheus; inventarioslocales sin hospedaje web. No quedan componentes esenciales
pendientes dentro de los once criterios F6. Aceptación visual humana no se inventa;
D060 autoriza el cierre tras comprobaciones objetivas y de navegador.

## Autorización y siguiente paso

D063 sustituye la prohibición histórica de crearCT exclusivamente para el alta627,
su aplicación y su integración aditiva. Ejecución solicitada terminada; no habilita
otras altas, apps existentes, exposiciónWAN ni modificaciones delpipeline.
No commit/push ni borrado de backups/originales/evidencias.7.2/7.3 siguen fuera de
alcance, noDONE. Nuevas ampliaciones o integraciones requieren alcance específico.
No deploy-all ni aplicar planes generales sobre la deriva heredada.
Siguiente: uso interno deVoicebox; futuro contrato devoz enoff documentado, sin
implementación delpipeline. Los apartadosD061/D062 inferiores son antecedentes.

## Historial

[Revisión anterior D059](DOCUMENTATION-D059-REVIEW.md),
[historial previo](CURRENT-STATUS-HISTORY.md),
[decisiones](DECISIONS.md). Los informes originales conservan sus fechas/evidencias;
no reutilizar siguientes pasos históricos como permisos actuales.

## Preparado frente a desplegado en D061

Compatibilidad sinDocker en regla de ausencia y dashboards es código preparado,
no recargado en producción. Los17actuales mantienen el despliegueD060/F5 intacto.
El primer CTsinDocker exige autorización e integración coordinada de ese cambio.
Bootstrap/recibo son candidatos locales; estabilidad, segunda aplicación real y
cadena end-to-end no están probadas por mocks. Siguiente: autorización específica
del primer alta real. Sin hardening/DR global ni rotación histórica.

D063 completa elprimeralta Docker627; los límites sinDocker deD061 anteriores
permanecen históricos yno autorizan cambios globales en servicios existentes.

## Inventario del host para LLM — 2026-11-13 — IN PROGRESS

Fase 7. Inventario autorizado de solo lectura como root en PVE; sin instalaciones,
benchmarks, inferencias ni cambios de guests/configuración. Única escritura remota
solicitada: `/root/inventario-host.md`. Preparación del informe y evidencias locales.
Siguiente: capturar hardware, memoria, guests y todos los storages con SSH estricto.

### Inventario del host para LLM — resultado DONE

13nov2026 Europe/Madrid, Fase 7. Lecturas como root por SSH estricto completadas.
[Informe](INVENTARIO-HOST-2026-11-13.md), copia idéntica SHA256 en `/root/inventario-host.md` del PVE;
evidencia filtrada `2026-11-13-host-inventory.json` y scripts `scripts/inventory-host/`.
RAM31,23GiB utilizable/MemFree1,17/MemAvailable22,49; compromisos69,66GiB,
presupuesto sin sobrecompromiso0 incluso excluyendo onboot0. DDR4 A/B2133MT/s,
34,128GB/s teóricos; modo efectivo/sostenido no medidos. SSDpool178,64GiB libres,
HDD1276,49; virtual191,96%/uso55,35%; SMARTPASS con1bloqueNAND reasignado.
Swap2,47GiB; ARC960bytes/sinpools; red100Mb/s. Riesgos documentados.
Única escritura remota: informe solicitado; sin instalaciones, cambios operativos,
benchmarks, inferencias, commits/push. Recomendación propuesta, no aprobación:
SSD para modelos/rootfs; resolver presupuesto concurrente antes de nuevosCT.
Fase7 permanece IN PROGRESS; siguiente: revisar planificación RAM y elegir alcance.


## IA-CHAT-A — preflight autorizado — IN PROGRESS

13 de noviembre de 2026 (Europe/Madrid). Fase 7. IaC Reliability, Security & Disaster Recovery; subproyecto IA local, Fase A (la «Fase 1» del encargo no renumera el roadmap). Solo lecturas PVE/API pública, hashes y plan local. No crear CT, instalar, descargar pesos, cargar modelos ni modificar CT existentes/627/red/storage.cfg. Parada obligatoria tras plan, B–F requieren confirmación. Sin commit/push.

### IA-CHAT-A — resultado BLOCKED

13nov2026 Europe/Madrid. Qwen y mmproj ausentes de la ruta declarada en PVE; hashes locales imposibles. Parada aplicada sin crear/modificarCT. Plan parcial630/631, IP230/231 pendientes DHCP, Gemma Unsloth14,249GB seleccionado por metadatos; Debian12 en catálogo/no descargado. MemAvailable22,42GiB puntual, red100Mb/s. Versiones/compatibilidad aún incompletas; no declarar A DONE. [Informe y evidencias](IA-CHAT-PREFLIGHT-2026-11-13.md). Sin despliegue/inferencia/commit/push. Siguiente: aclarar ruta Qwen, completar preflight y pedir confirmación antes de B–F. Fase7 global IN PROGRESS; pendientes ajenos conservados.


## IA-CHAT A–F — reanudación autorizada — IN PROGRESS

13nov2026 Europe/Madrid. El propietario sustituye bloqueo por ausencia de pesos:
autoriza descarga en630, altas630/631 DHCP, volúmenes96GiBSSD, instalación,
compilación, benchmarks/validaciones, reinicios solo nuevosCT, backups/jobs propios,
README /root/ia-local y reservas MikroTik exclusivamente si acceso existente.
627 excluido por completo; exclusión de uso manual/riesgo aceptado, sin mecanismos.
Sin cambios otrosCT/storage.cfg/redhost ni commit/push. Guardas: parar SHA tras
dos intentos, MemAvailable<21GiB antes de cargas, afectación fuera alcance o
aceptación sin solución interna. No pedir permiso entre fases. IPs antiguas propuestas
230/231 descartadas: usar DHCP y reserva si acceso existente; si no, comandos al dueño.
Siguiente: completar A y ejecutar B–F condicionado a guardas; no repetir otros trabajos.

### IA-CHAT — compatibilidad Docker en631

Runtime runc actual rechaza sysctl dentro deLXC conAppArmor antiguo (lxc-pve6.0.0-1). Se prepara OCI crun1.31 oficial/SHAfijo y registro exclusivoDocker631; elección de implementación dentro delCTnuevo. No actualización delhost, no cambiosAppArmor/seccomp ni CTexistentes, no downgrade. Validación pendiente; no afirmar resuelto.

### IA-CHAT — excepción AppArmor631 aprobada

13nov2026 Europe/Madrid. Tras falla real tanto runc como crun1.31, propietario
autoriza expresamente `lxc.apparmor.profile: unconfined` SOLO631 y reinicio deeseCT.
Mantener unprivileged/namespaces/seccomp; pérdida deAppArmor exterior aceptada
solo631, sin extender aotrosCT ni modificar perfiles/paquetes globales. Volver
a runtimeoficialrunc. Crun queda evidencia deintento/no configuración activa.
B–F siguen autorizadas conguardas originales; implementación/validación pendientes.

### IA-CHAT — ajuste interno de memoria de llama.cpp

Primer benchmarkGemma interrumpido(SIGINT/rc130), no válido: repacking por defecto
duplica pesos, RSS≈21,2GiB ymemory.high en630; sinOOM, swap630≈0,76GiB yhost
≈7,12GiB frentea2,47previos. No modificar otrosCT ni swapglobal. Se desactiva
repacking (`--repack 0` enbench, `no-repack=true` enpreset), mmap ybatch512/ubatch128.
Repetir solo benchmarks incompletos conguarda21GiB, sin ampliar recursos.

### IA-CHAT — B DONE; C/D IN PROGRESS

Cuatro pesos verificados al primer intento; volumen630 RO/backup0 y plantillaDebian12.
630/631 creados, IP DHCP67/66 yreservas pendientes delpropietario. Primerbenchmark
válido Gemma3h:pp51216,395t/s,tg1287,961t/s sinrepacking. ExcepciónAppArmor631
aprobada/aplicada ySearXNG JSON10resultados; WebUI noarrancado aún. E/F TODO.
[Informe vigente](IA-CHAT-EXECUTION-2026-11-13.md); siguiente: completar benchmarks/router/WebUI/backups/aceptación
con guardas, sin627/otrosCT ni commit/push. Fase7 global IN PROGRESS.

### IA-CHAT — contexto Qwen reducido según guarda90%

Chat inicial correcto, pero RSSrouter+hijoQwen19,8195GiB supera90% de22GiB
(19,8GiB), aunqueworkingset17,10GiB. Se reduce contexto total131072→65536,
dos slots32768, sin modificarRAM ni otrosCT. Evidencia inicial conservada y
revalidación pendiente. Watcher vigila tantoRSS como workingset. Gemma65536 intacto.

### IA-CHAT — validación y ajustes dentro de los CT nuevos

Qwen con65536total: RSS18,96GiB, chatPASS. FalsoHALT alvolver aGemma: workingset
incluía caché no mapeada delmodelo descargado; RSS6,53GiB/anon0,15GiB aldetenerse.
Observador corregido: máximoderesident_tasks(anon+file_mapped+kernel) yRSS,
conserva current/working_set porseparado; Gemma65536 revalidado. SinOOM.
Visión: primera imagen pixelada falló enQwen; PNG DejaVuSans normal pasó4821
enambos. Sin cambio deversión/modelo/proyector. Thinkingoff0chars/on1040chars
yrespuestaCarlaPASS. STTsmallint8>1GiB incremental ytranscripción errónea; se
usa baseint8. FP32 descartado por2,97GiBworking/1GiBswap en631 sinOOM ysinmejorar.
RAM631 permanece3072MiB. Propuesta noaprobada:4096MiB solo si se quisiera investigar
FP32; no necesaria paraelperfilint8 elegido. STTaproximado4/5palabras: sustituye
prueba→nueva; exactitud limitada se conserva comoresultado, no transcripción exacta.
Criterio operativo de«parecerse»: WER<=20%, registrando errores; noUAT humana.
RAG/STT concurrentes yreboots/limpieza/idempotencia todavía pendientes.

### IA-CHAT — corrección de configuración persistida de audio

Auditoría de SQLite detecta `audio.stt.whisper_model="small"` pese al cambio de
entorno a base. Los ensayos etiquetados base anteriores siguieron usando small;
se conserva su evidencia y se corrige esa clasificación. El pico FP32 de2,97GiB
corresponde a small/FP32. Se precarga base en caché local y se fija mediante API
admin `/api/v1/audio/config/update`, verificando respuesta y valor persistido.
Repetir STT y concurrencia/RAM antes del cierre; no reutilizar sus cifras como
evidencia de base. El backup13:41 se conserva como anterior a esta corrección.
Sin cambios de RAM/otrosCT/627 ni commit/push.


## IA-CHAT — ampliación de alcance aprobada: patrón del repositorio y observabilidad

13nov2026 Europe/Madrid. El propietario solicita integración reproducible completa de
630/631 en Terraform/inventario YAML, docs/inventory, monitorización y Grafana como
el resto del pool; autoriza los cambios necesarios para ello. Aprobación limitada
a los dos CT nuevos y modificaciones aditivas de observabilidad que los incorporen,
con backup/rollback, validación e idempotencia. No rollout global de exporters,
no cambios de aplicaciones/recursos de otros CT y **627 excluido por completo**.
Sin commit/push ni aumento automático de RAM631. Mantener DHCP y reservas pendientes,
unprivileged, volúmenes/modelos y contratos CPU/RAM del repositorio.

Estado IN PROGRESS: la receta pct aislada anterior no basta como cierre del patrón
solicitado; preparar adopción Terraform sin recreación, SSH verificado si procede,
exporters apropiados para630sinDocker y631conDocker, integración aditiva enPrometheus/
Blackbox/Grafana e inventario. Conservar cambios previos ajenos. La validación devoz
sigue pendiente tras corregir WHISPER_MODEL persistido; no declararla aprobada.

## NOTA — 2026-11-16: Incidente de bucle `read_files` y regla 18

Durante la preparación del plan de swap para CT618, Cline entró en un bucle de
llamadas idénticas a `read_files` que impidió avanzar. La tarea se reanudó al
cambiar a `run_commands` con `cat` para leer el inventario.

**Acción tomada**: se creó la regla `.clinerules/18-avoid-read-files-loop.md`
que obliga a usar `run_commands` (`cat`, `sed`, `rg`, `git diff`) en lugar de
`read_files` para inspeccionar archivos en este repositorio.

**Causa raíz**: no confirmada. Posibles causas: permisos, ruta relativa vs
absoluta, o límite de tamaño del archivo.


## CT618 — migración de interfaz CRM (TODO)

19/11/2026 Europe/Madrid. Diagnóstico Git y runtime de solo lectura completado.
[Plan propuesto e issues](planes/CRM-UI-MIGRATION-PLAN.md). Los tres proyectos
requieren aceptación secuencial. Autenticación, enrutamiento y retención por
resolver. Diez issues publicados con autorización del propietario. Cline empieza
por [#22](https://github.com/eduardo152030/mailerblend-platform-infra/issues/22).
Sin autorización de corte ni retirada en esta ronda.


## CRM UI — acceso GoTrue (#25, DONE técnico)

20/11/2026. GoTrue desplegado en CT618 y sustituida Basic Auth en CT109.
Verificados PostgreSQL aislado, Chromium en producción y ambas ingestiones.
[Release y reversión](planes/CRM-AUTH-RELEASE.md).

### Evidencia anterior al despliegue

20/11/2026. GoTrue y Mailpit validados con PostgreSQL 16 sintético en CT9618.
Supabase JS: login, refresh, logout, expiración y revocación de refresh PASS.
Modelo de roles aprobado y probado con JWT sintéticos y 401/403 HTTP.
Pendiente aplicarlo a consultas y mutaciones reales, la UI y el proxy.

20/11/2026 Europe/Madrid. Permisos y pruebas de sesión, API e
integraciones preparados. Pendientes proveedor, roles efectivos y
publicación del #24. Sin despliegue. [Contrato](planes/CRM-UI-AUTH-CONTRACT-PLAN.md).

## CT618 — contratos de migración CRM (IN PROGRESS)

### CRMAPI — contrato de servicio LinkedIn (#49)

Implementado y probado en aislado POST /v1/linkedin-sourcing/leads/import/service
con X-LinkedIn-Import-Token y el mismo contrato de importación. Pendiente el release
del API, aprovisionar el token para el consumidor y habilitar solo esa ruta en CT109.


19/11/2026 Europe/Madrid. Issue #22 en revisión. OpenAPI público e interno
coincidentes, seis operaciones del cliente sin coincidencia. Matriz por proyecto
y bloqueos registrados. Pendiente cotejo del catálogo legado autenticado,
roles, automatizaciones y titularidad DNS/proxy. Solo diagnóstico, sin corte
ni UAT. [Evidencia y siguiente paso](planes/CRM-UI-COMPOSABLE-CONTRACT.md).

Seguimiento #22, 19/11/2026: contrastados guía, ERD, esquema e intake.
Registrados candidatos de paridad para formularios, pipeline, calendario y
facturación, y prueba pendiente de reenvío de intake. Pendiente cotejo del
catálogo publicado efectivo. Sin escrituras en producción.

Seguimiento #22: Lovable guarda la edición de contacto mediante la mutación
de alta. Brecha registrada como condición del primer corte. Próximo trabajo
preparatorio: #23, con rotación efectiva sujeta a autorización.

## CT618 — credencial expuesta (#23, IN PROGRESS)

19/11/2026 Europe/Madrid. Inventario #22 aceptado para avanzar; cotejo de
catálogo publicado requerido en #28 antes del corte. Valor anterior retirado
de las fuentes activas de la rama. Pendientes helper y ensayo aislado. Sin
rotación en producción. [Plan y evidencia](planes/CRM-COUCHDB-CREDENTIAL-ROTATION-PLAN.md).

Seguimiento #23: identificados los dos proyectos Compose activos y los
originales detenidos. Archivo privado D051 0600; entorno heredado 0644.
Pendientes runtime aislado, helper y ensayo de rotación/rollback.

Seguimiento #23: preflight de archivos privados y coincidencia Compose
preparado, cinco casos sintéticos PASS. Pendiente ensayo Docker aislado.
Rotación general diferida al #36 tras las pruebas.

Seguimiento #23: generación de candidatos privados y validación Compose
simulada completadas. Sin aplicación; ensayo de motor y rollback pendientes.

Seguimiento #23: ensayo aislado de CouchDB preparado con digest observado.
Sintaxis Bash validada. GitHub rechazó publicar el workflow (403); ejecución
Docker y prueba de consumidor siguen pendientes.

Seguimiento #23: Docker temporal arrancó localmente. El mapeo de grupos
bloqueó la extracción de la imagen. Ensayo y rotación siguen pendientes.

Seguimiento #23: CouchDB 3.5.1 ejecutado desde capas verificadas en
aislación local. Cambio y reversión PASS, credencial retirada 401 y base
conservada 200. Pendiente ensayo Docker y Budibase D051.

Seguimiento #23: entrypoint aislado confirmó que cambiar solo el entorno
con INI persistente conserva el valor anterior. INI nuevo y reversión PASS
con datos sintéticos. Pendiente prueba conjunta Docker y Budibase D051.


## CT618 — preview CRM UI (#24, IN PROGRESS)

19/11/2026 Europe/Madrid. Traslado neutral, build y pruebas locales de
preview. API real desconectada. Pendientes Docker, proxy/TLS y lint heredado.
Sin despliegue. [Plan y evidencia](planes/CRM-UI-PREVIEW-PLAN.md).

Seguimiento #24: Nginx por digest, health, SPA, assets y API
bloqueada verificados en entorno aislado. Compose y TLS pendientes.

Seguimiento #24: Compose config real y proxy TLS local probado con acceso
anónimo 401, ruta autenticada 200 y API 503. Pendientes ejecución Compose,
idempotencia y TLS en el proxy definitivo. Sin despliegue.

Seguimiento #24: build y dos aplicaciones Compose reales PASS en VM
desechable. Mismo contenedor, inicio, imagen y health. API bloqueada.
Pendientes proxy y TLS definitivos. Sin despliegue en CT618.

Seguimiento #23: ensayo Docker CouchDB PASS en VM desechable.
Reversión y persistencia sintética verificadas. Réplica D051 en pruebas;
CT618 sin cambios.

Preflight #23: Budibase usa una URL autenticada persistida en /data/.env.
Rotación y reversión deben incluir esa tercera fuente. Sin cambios en CT618.

20/11/2026 Europe/Madrid. #23: réplica Budibase, CouchDB y Redis PASS
en cambio coordinado, login, segunda aplicación y reversión. Healthcheck
D051 PASS tras reversión. Rotación real pendiente; CT618 sin cambios.

20/11/2026 Europe/Madrid. #23: normalización privada de duplicados
probada con Compose y coherencia de los tres candidatos. Solo hay evidencia
localizada de copia histórica. Siguiente paso: respaldo actual y restauración
verificada en ventana operativa; parada antes de cambios en CT618.

20/11/2026 Europe/Madrid. #24: CT109 confirmado como proxy vigente.
Vhost separado versionado y probado con TLS de laboratorio. Pendiente
confirmar host, DNS y certificado para la ventana de publicación.
Sin cambios en producción.

20/11/2026 Europe/Madrid. #23 IN PROGRESS: snapshot CT618 y restauración
aislada CT9618 PASS, checksum, CouchDB, D051 y login sintético verificados.
CT9618 apagado y aislado. Runbook listo; rotación real pendiente de ventana
y OK. #24 pendiente de hostname, DNS y certificado concretos.
[Resultado y runbook](planes/CRM-CT618-SNAPSHOT-RESTORE-PLAN.md).

20/11/2026 Europe/Madrid. #23: rotación real DONE técnica, 35 s,
valor previo 401, D051 healthy, HTTPS 200 y segunda aplicación sin cambios.
Login humano y aceptación pendientes. #24 sin publicar, #36 diferido.
[Runbook y evidencia](planes/CRM-CT618-ROTATION-RUNBOOK.md).

## CRMAPI — contención en CT109 (#49)

20/11/2026, 09:49 Europe/Madrid. Tras el respaldo del vhost se aplicó Basic
Auth a /_svc/. /_svc/health permanece público. Solo POST a
/_svc/v1/intake/webform queda exento de Basic Auth y conserva X-Ingest-Secret.
TLS, contactos anónimo 401 y autenticado 200, ingesta sin token 401,
health 200 y login Budibase 200. Golden sintético de ingesta y snapshot
200, con UTM, formulario, historial y oportunidad verificados.
Los logs muestran dos IP públicas de titularidad pendiente de confirmar.
Continuar con el corte #24 manteniendo esta protección.

## CRM UI — corte directo aplicado (#24)

20/11/2026, 09:52 Europe/Madrid. Imagen 7082472b compilada y publicada
en CT618 con Compose. CT109 sirve la UI en el dominio original bajo Basic
Auth, conserva TLS, la protección de CRMAPI y la excepción de webform.
Rollback ensayado: Budibase volvió a 200 y contactos anónimo mantuvo 401.
Corte reaplicado. HTML autenticado 200, rutas UI anónimas 401, health 200,
webform sin token 401 y golden autenticado PASS. Budibase, CouchDB y
Redis siguen activos. Siguiente paso: ensayo aislado de GoTrue (#25).

### Hardening CRM CT109 (#49)

Cabeceras, CSP y límite del API de usuario aplicados y verificados el
20/11/2026. Chromium y ambas ingestiones verificados tras el cambio.
Continúan auditoría de API y controles del repositorio.

Auditoría CRM #49 en curso. [Resultados y pendientes](planes/CRM-HARDENING-AUDIT.md).

20/11/2026. Entradas #58 desplegadas; TLS, 401, ambos golden y alertas verificados. Continúa la revisión SQL y de cuerpos de #49.

#49 bloqueado tras tres intentos. API y UI #58 activos. [Evidencia de hardening](planes/CRM-HARDENING-AUDIT.md).

20/11/2026. #49 desplegado y verificado con 5 min sin FIRING relacionados. Siguiente #28.

20/11/2026. FormEntries #28 desplegado y verificado. Reencolado diferido en #62. Siguiente #29.

### Fase 7 — Relay compartido y aviso de contactos

20/11/2026 Europe/Madrid. [Infra-mail #69](../../services/infra-mail/README.md)
IN PROGRESS. Política de cuota verificada localmente con dos identidades.
Pendientes provisión IaC, ensayo SMTP con Mailpit, monitorización de cola y
entrega real. #68 depende del relay para producción. #31 mantiene como
requisitos la sustitución del aviso y el respaldo restaurado en aislamiento,
seguidos de 24 horas de observación antes de retirar los volúmenes.

20/11/2026 Europe/Madrid. #69, segunda ronda: DMARC confirmado en
dns1.nominalia.com. El plan Terraform dirigido a infra-mail muestra
únicamente alta de CT 632. Instalador y reglas de cola preparados;
reserva de IP, ensayo Mailpit, recarga de Prometheus y recepción real
pendientes. Mantener #68 detrás de #69.

20/11/2026 Europe/Madrid. #69, dirección LAN vía DHCP por decisión del
propietario. Plan acotado verificado con una alta y IPv4 DHCP. El ensayo
en VM desechable cubre autenticación, cuota y entrega a Mailpit.

20/11/2026 Europe/Madrid. El propietario limita infra-mail a correo de
negocio. CRMAPI y GoTrue son los consumidores iniciales. Alertmanager y
Grafana conservan su canal Telegram y su configuración. Proxmox 8.3 tiene
webhook nativo y un matcher activo hacia sendmail; su redirección a Telegram
se limita al enrutamiento de avisos de Proxmox.

20/11/2026 Europe/Madrid. #28–#30 verificados. #31 autorizado por etapas.
El [inventario y plan de retirada](planes/CRM-LEGACY-EXIT.md) exige verificar
#68, restaurar el respaldo final y observar 24 horas antes del borrado.

20/11/2026 Europe/Madrid. #68 desplegado con imágenes e7193974 tras migración de
PostgreSQL. Se verificaron acceso de administrador, configuración de avisos,
ambas ingestiones y aceptación SMTP de los dos mensajes de prueba. El rollback
del release conserva los estados previos de los tres servicios y del vhost.

20/11/2026 Europe/Madrid. #79. Confirmados el matcher activo hacia sendmail,
PVE 8.3 y el esquema nativo del webhook. El procedimiento prueba Telegram
antes de cambiar la ruta y guarda la configuración pública y privada.

20/11/2026 Europe/Madrid. #26. La única identidad autorizada es la del
administrador. Dry-run de GoTrue en producción sin cambios. Ensayo de
repetición tras un fallo parcial, cuenta deshabilitada y rol inesperado
sin duplicación ni elevación. La convivencia se canceló por decisión del
propietario y no constituye una prueba ejecutada.

20/11/2026 Europe/Madrid. #27. Ensayo aislado con Nginx y backends
sintéticos: candidato inválido rechazado, vhost previo recuperado, Budibase
200 y CRMAPI 401/200 según autenticación. La repetición no recarga Nginx.
El rollback real del corte quedó registrado en #52. El ensayo actual no
interviene el vhost JWT de producción.

## Sistenovo · Remediación de captación y CRM — IN PROGRESS

30/11/2026 Europe/Madrid, Fase 7. Plan maestro y conciliación de Lambda publicados para revisión. E2E con persistencia y auditoría autenticada requieren entorno y
roles de QA. El cambio de marca pasó smoke local y está en revisión.
Siguiente paso: preparar QA aislado y verificar atribución y CDK diff.
[Plan maestro](planes/SISTENOVO-REMEDIATION-PLAN.md).

30/11/2026, ronda de seguimiento Sistenovo. Se verificó la fuente pública
Amplify, el catálogo PostgreSQL y el diff de Lambda. R1 requiere QA real.
La corrección de checkout #120 y el diseño R2 #121 están en revisión.

30/11/2026, R2 implementado en cuatro PR separadas para revisión. Compose de QA
probado aislado en CT103, CI de #118 recuperado. Pendiente ruta TLS QA y
ejecución E2E real. [Plan maestro](planes/SISTENOVO-REMEDIATION-PLAN.md).

30/11/2026, Sistenovo R2. QA HTTPS desplegado en CT103 con relay y Gateway
exclusivos. Aceptación de 3 probes más 76 casos reales y 5 negativos.
R2 #109 y #126 en revisión. #118 abierta por consultas de dashboard fuera
del permiso del operador. [Plan](planes/SISTENOVO-REMEDIATION-PLAN.md).
## Fase 7 · Gobernanza de revisión · IN PROGRESS

3 de diciembre de 2026 (Europe/Madrid). #242 integró el modelo de revisión
independiente. 4 de diciembre: el propietario autorizó preparar la
[enmienda de independencia y worktree](planes/INDEPENDENT-REVIEW-GOVERNANCE-PROPOSAL.md),
publicada en [PR #268](https://github.com/eduardo152030/mailerblend-platform-infra/pull/268).
Siguiente paso: revisión de otra sesión y aceptación posterior del SHA final;
la propuesta no habilita su propia integración.

## Fase 7 · Ensayo infra-auth #186 en Actions — DONE

ADR-INFRA-AUTH-001 registrado en #236 y #184 cerrado. Dos ciclos sintéticos en runners hospedados
con 76 comprobaciones PASS, revisión reforzada y aceptación. #247 integrado. #185 conserva su dependencia del PASS de
#186 y #188 conserva los controles de corte productivo.
[Plan y reproducción](planes/INFRA-AUTH-REHEARSAL-186-PLAN.md).

## Fase 7 · infra-auth #185 — IN PROGRESS

#247 integrado y #186 cerrado con 76 comprobaciones PASS. CT639
propuesto; plan Terraform acotado con una creación, sin apply. El
repositorio externo NFS, su bind revisado y las ACL son guardas de
activación. [Plan #185](planes/INFRA-AUTH-185-PROVISIONING-PLAN.md).

## Fase 7 · infra-auth #185 — despliegue BLOCKED

#248 integrado en `8b7daf46`. Preflight confirma VMID y MAC de CT639
libres; falta un export externo fuera de PVE y confirmar DHCP/reserva.
Sin bind, plan final ni apply. [Evidencia y secuencia](planes/INFRA-AUTH-185-DEPLOYMENT-READINESS.md).
#187 sigue pendiente de la aceptación de #185.

## Fase 7 · CT639 alta aislada #185 — IN PROGRESS

#249 integrado. El propietario autorizó provisionar CT639 con DHCP y
persistencia local tras aceptar el SHA revisado y el plan. Backup
externo/PITR diferidos a #250; #188 conserva sus puertas.
[Alcance y aceptación](planes/INFRA-AUTH-639-ISOLATED-EXECUTION.md).

## Fase 7 · CT639 creado, servicio pendiente · IN PROGRESS

Apply de #185: un CT añadido; SSH y DHCP verificados. El runtime
aislado y la aceptación en vivo siguen pendientes. [Evidencia](planes/INFRA-AUTH-639-ISOLATED-EXECUTION.md). #187 aún no abierto a ejecución.

## Fase 7 · CT639 runtime y monitorización #185 — IN PROGRESS

3 de diciembre de 2026, Europe/Madrid. Despliegue aislado y pruebas de
autenticación PASS; Prometheus y Grafana Fleet/Details PASS; segunda
aplicación sin recreaciones ni recargas. El propietario confirmó la
recepción de las notificaciones Telegram FIRING y RESOLVED.
Plan de Notes aprobado por el propietario para aplicar solo la descripción
de CT639, sujeto a verificación del hash y vigencia. #187 se ejecuta tras cerrar #185.
[Evidencia del alta](planes/INFRA-AUTH-639-ISOLATED-EXECUTION.md).

## Fase 7 · #185 DONE · #187 IN PROGRESS

3 de diciembre de 2026, Europe/Madrid. PR #257 integrado en
`dad5a41aae87404c34d14560cf24fb2dc63d36b0`. Recepción Telegram confirmada.
Plan exacto de Notes aplicado con un cambio de descripción. PVE confirmó
el contenido y Terraform dirigido devolvió cero cambios de recursos y
outputs. Issue #185 cerrado. En #187 se ejecutaron pruebas sintéticas en
CT639, CRMAPI, recuperación por Mailpit y sondas de Dex y Outline.
[Resultados y criterios pendientes](planes/INFRA-AUTH-187-CONSUMER-VALIDATION.md).

## Fase 7 · #187 validación de consumidores — IN PROGRESS

4 de diciembre de 2026, Europe/Madrid. Pasaron el proxy candidato en
CT639, recuperación Mailpit, STARTTLS autenticado y autorización del
remitente en CT632, regresión Outline con sesión y documento, y el
harness de ownership/roles de #186. Alerta funcional FIRING/RESOLVED
confirmada en Telegram por el propietario, que aceptó CRM y Outline.
Entrega SMTP externa NOT VERIFIED. Pendiente integrar el PR de evidencia.
[Resultados #187](planes/INFRA-AUTH-187-CONSUMER-VALIDATION.md) ·
[Solicitud de autorización #188](planes/INFRA-AUTH-188-AUTHORIZATION.md).


## Fase 7 · #187 DONE · #188 BLOCKED para corte

4 de diciembre de 2026, Europe/Madrid. #187 cerrado tras integrar #258.
#188 tiene candidatos de proxy, perfil de GoTrue y transferencia reversible.
Pendientes recuperación aplicable, reserva DHCP y flujos, consumidores
externos y EVA, aprovisionamiento y sonda privada. La parada selectiva
de GoTrue legado y la ventana siguen pendientes de aprobación.
[Preflight y procedimiento](planes/INFRA-AUTH-188-CUTOVER.md).


## Fase 7 · #188 ejecución autorizada al pasar las puertas

4 de diciembre de 2026, Europe/Madrid. #265 integrado en
`cfba2468dc613a0cf4089851b9e095d16870c065`. El propietario autorizó el
stop acotado, la salvaguarda puntual y ambas direcciones de transferencia,
con SMTP externo NOT VERIFIED. DHCP de CT639 sin reserva confirmado.
La sonda y el aprovisionamiento requieren revisión del cambio posterior.
El corte sigue bloqueado por direccionamiento estable, verificación de
flujos, dependencias externas y recuperación comprobada.
[Procedimiento y evidencia](planes/INFRA-AUTH-188-CUTOVER.md).

## Fase 7 · #188 plan dirigido de red estática CT639

4 de diciembre de 2026, Europe/Madrid. El propietario autorizó
192.168.1.75/24 estática y aceptó el riesgo residual de conflicto al
no cambiar el servidor DHCP. ARP y PVE comprobaron la MAC del único
respondedor y no encontraron duplicados en el inventario vivo de PVE.
Terraform propone un único update in situ de inicialización de red
de CT639. Pendientes revisión, CI, aprobación del plan exacto y
verificación en vivo antes de retomar el corte.
[Preflight y procedimiento](planes/INFRA-AUTH-188-CUTOVER.md).

## Fase 7 · #188 corte ejecutado, observación PASS

4 de diciembre de 2026, Europe/Madrid. CT639 quedó con IP estática
192.168.1.75/24, Terraform converge. Tras una reversión verificada del
primer intento, el reintento reconcilió auth y CT109 quedó apuntando
a CT639. GoTrue legado detenido y NOLOGIN. CRM, EVA, sonda privada y
transporte SMTP PASS. SMTP externo NOT VERIFIED, riesgo aceptado.
Treinta minutos y contrato público final PASS. Pendientes aceptación final
e integración de evidencia antes de #189.
[Resultados #188](planes/INFRA-AUTH-188-EXECUTION.md) ·
[Preparación #189](planes/INFRA-AUTH-189-RETIREMENT.md).


## Fase 7 · #188 DONE · #189 retirada acotada IN PROGRESS

4 de diciembre de 2026, Europe/Madrid. #188 aceptado y cerrado tras
integrar #270. CT639 es la autoridad productiva. La custodia privada
verificó la salvaguarda existente. El candidato #189 mueve la activación
legado a recuperación, conserva esquema NOLOGIN, imagen y volúmenes,
y prepara Notes de CT639 con cambio de descripción únicamente.
Pendientes revisión/CI/aprobación exacta y verificación de retirada.
[Procedimiento #189](planes/INFRA-AUTH-189-RETIREMENT.md).

## Fase 7 · EPIC #183 y #189 DONE

4 de diciembre de 2026, Europe/Madrid. PR #271 integrado en
`e070a79c4862a650b5362ef9d455a8bcd72d36e8`. GoTrue legado retirado
sin pérdida de esquema, imagen, volúmenes o copias. CT639 es el único
escritor. Las comprobaciones finales de CRM, EVA, Outline, QA, CT632,
Grafana y sonda privada pasaron. Terraform dirigido sin cambios.
Entrega SMTP externa NOT VERIFIED con riesgo aceptado. Custodia
en almacenamiento privado existente; guardia Infraestructura/PVE/CRM.
[Resultados #189](planes/INFRA-AUTH-189-RETIREMENT.md).

## Fase 7 · Rotación de cuenta SMTP upstream de CT632 · IN PROGRESS

04/12/2026 Europe/Madrid. El proveedor aceptó TLS 1.3, AUTH y el remitente
interno en una prueba sin mensaje. Rotador y reversión preparados. El
propietario autoriza la operación en CT632. Pendientes revisión independiente,
aceptación del SHA, ensayo Mailpit y verificación productiva. La prueba
externa requiere un destinatario controlado autorizado.
[Plan](planes/CT632-UPSTREAM-ROTATION-PLAN.md).

## Fase 7 · Traducción de remitente externo CT632 · DONE

04/12/2026 Europe/Madrid. PR #284 integrado y cambio aplicado solo en CT632.
Recepción externa confirmada con From y Return-Path nuevos. SPF, DKIM, DMARC
y autenticación compuesta PASS. El mensaje llegó a correo no deseado
(SCL 5, dest:J, BCL 0), limitación residual sin causa atribuida. La revisión
de referencias legadas se completó en solo lectura. El relay sigue con la
configuración aceptada.
[Plan y evidencia](planes/CT632-SENDER-TRANSLATION-PLAN.md).
