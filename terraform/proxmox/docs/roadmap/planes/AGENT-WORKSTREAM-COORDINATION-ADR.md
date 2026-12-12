# ADR propuesta · Coordinación de workstreams de agentes y gobernanza de merges

- **Epic:** #392 · **Issue de descubrimiento:** #393
- **Estado:** PROPUESTA — pendiente de revisión independiente (Codex) y de la puerta de rollout del Product Owner
- **Fecha:** 2026-12-12
- **Base verificada:** `861d919dc8e657c3452151d3befa54d69fd94a03` (`origin/main`)
- **Evidencia:** `evidence/AGENT-WORKSTREAM-CAPABILITY-MATRIX.md` (A1–A8)

## Contexto

Varios agentes (Kimi, MCA, Codex, Cline) trabajan en paralelo sobre el mismo repositorio y
comparten archivos de roadmap. Históricamente (#391, #366, #388, #382) se han producido
regresiones por candidatos obsoletos que revierten contenido de `main` — tanto en merges
limpios como en resoluciones de conflicto donde el lado del candidato gana. No existe
protección nativa de rama en `main` (aceptado explícitamente por el Product Owner el
2026-12-12), por lo que cualquier control es advisory y debe documentarse como tal.

## Línea base verificada

- **Identidad y ownership:** `normalize_agent` (`bin/memory:58-64`) y `authorize_run_owner`
  upstream son la única entrada de identidad; la atribución es señal de workflow, no frontera
  de seguridad (mismo usuario Unix puede leer todas las claves).
- **Claims y leases:** el claim atómico upstream (expiración perezosa + busy-check + asignación
  de secuencia en una sola transacción SQLite) es la exclusión mutua autoritativa a nivel de
  workstream. El TTL de 90 s está verificado en `store/src/workstream.rs:15`
  (`LEASE_MICROS = 90 * 1_000_000`); la expiración es perezosa, sin sweeper.
- **Replay protection:** el spool HMAC del adapter (`bin/memory-adapter:280-470`) garantiza
  entrega at-most-once de páginas de eventos de memoria; NO protege mutaciones Git/externas.
  Defecto verificado en `drain_spool` (`bin/memory-adapter:349-389`): solo se valida/entrega
  el último registro spoolado y un scope vacío lanza `UnboundLocalError` — bloqueador para
  telemetría multi-registro/scope vacío hasta corregir (ver D7).
- **Checkpoints/handoffs:** las páginas `checkpoints/<task_id>.md` son mutables y sin CAS;
  nunca son locks. Los handoffs son de uso explícito, nunca auto-aceptados.
- **L3:** la continuidad portable de run activo sigue bloqueada por #311 / T06-P (NO-GO).
- **GitHub:** sin protección nativa ni merge queue en `main`; los campos SHA del PR persisten
  post-merge y son utilizables para binding exacto.

## Decisiones

### D1 — Identidad, leases y claims reutilizados tal cual (#395, #403)

Se reutilizan la identidad autenticada (`normalize_agent`), los leases de managed-run, los
claims atómicos y la recuperación upstream (`/finish`, `/recover/finish`) como mecanismos de
exclusión mutua. No se construye una capa de ownership paralela. Las páginas ordinarias de
memoria (checkpoints, handoffs) nunca se tratan como locks autoritativos.

### D2 — Detección de solapamiento de scope (#394)

EXTEND sobre `resolve_scope` (IDs canónicos workspace/project) y el busy-check upstream para
detectar paths idénticos, solapamiento directorio/anidado, componentes compartidos, PRs
concurrentes y extensiones de scope. Devuelve resultados accionables (`ALLOW`,
`COORDINATE_REQUIRED`, `BLOCK_DUPLICATE_EXCLUSIVE`): bloquea reclamos exclusivos duplicados
sin bloquear tareas independientes.

### D3 — Reservas durables + fencing tokens en puntos de mutación soportados (#398)

Las reservas se aplican en los puntos de mutación realmente soportados: managed-run claims
vía HTTP autenticado (exclusión mutua de workstream) y un almacén local durable SQLite
(`BEGIN IMMEDIATE`, archivo 0600 en directorio 0700, nunca páginas de memoria) para recursos
de ingeniería en conflicto (paths, ramas, carril de integración). Cada adquisición incrementa
una generación monotónica por recurso que actúa como **fencing token**: renovaciones, liberaciones
y mutaciones con una generación anterior son rechazadas. **Cada punto de mutación soportado
(Rule 20 launcher, wrapper de worktree, chequeo pre-PR y coordinador de merge en el host WSL
que comparte la DB SQLite local) debe serializar la validación de generación con el efecto
side-effect: mantener el lock de reserva por recurso o ejecutar un compare-and-swap atómico
sobre la ref/archivo Git condicionado a la generación esperada.** Se distinguen tres niveles: **managed
enforcement** (entry points gestionados), **advisory detection** (hooks/scripts que avisan) y
**direct Git/GitHub bypass** (fuera de entry points gestionados — riesgo residual documentado,
sin claim de enforcement obligatorio repo-wide).

### D4 — Validación de worktree (#404)

NEW: wrapper `worktree-add` que codifica la secuencia de Rule 03 — `git fetch origin main`,
verificación de base SHA, rechazo de checkout sucio, registro de scope/reservas. Reutiliza
`protected_reason` para chequeos de path. Advisory hasta que exista enforcement server-side.

### D5 — Simulación pre-PR aislada + invariantes de diff semántico (#401)

NEW: fixtures T01–T20 (ver Test plan) que ejecutan merges simulados en worktrees desechables
y comparan el diff resultante contra los invariantes semánticos (contenido de `main` previo
preservado, sin reversión silenciosa). La evidencia se liga al HEAD/base exacto y se invalida
si la base se mueve.

### D6 — Integración coordinada de PR + reconciliación post-merge (#397, #402)

EXTEND sobre Rule 06: checklist pre-integración que consulta la API de GitHub (reglas
efectivas, SHAs), valida binding exacto SHA revisado ↔ SHA a integrar, y verifica post-merge
el estado `MERGED` y la presencia del SHA de integración en `origin/main`. La reconciliación
post-merge detecta si el merge introdujo reversiones semánticas no detectables por `mergeable`
(textual).

### D7 — Telemetría reutilizando `event-contracts.md` (#399)

REUSE: el sobre HMAC-SHA256 versionado (`v1.0.0-overnight`) y el spool del adapter como
journal de eventos de coordinación (claims, reservas, integraciones, reconciliaciones). No se
introduce un canal de telemetría paralelo. **Bloqueador verificado:** `drain_spool`
(`bin/memory-adapter:349-389`) tiene un defecto de indentación — el cuerpo de validación y
entrega por registro (líneas 361–389) queda fuera del bucle `for record_file in records:`
(línea 349): con múltiples registros bien formados solo se valida y entrega el último;
un primer scope vacío lanza `UnboundLocalError`, y un scope vacío posterior reutiliza
las variables locales del scope previo. No se debe depender de la reproducción del spool para
telemetría de coordinación multi-registro o de scope vacío hasta que el defecto esté
corregido y cubierto por pruebas de replay multi-registro + scope vacío (fix de
implementación acotado programado por separado; no forma parte de este PR de docs).

## Consecuencias

- La mayoría de capacidades son REUSE/EXTEND; solo #396, #401 y #404 requieren construcción nueva.
- Los entry points gestionados locales (Rule 20 launcher, wrapper de worktree, chequeo
  pre-PR, coordinador de merge en el host WSL con la DB SQLite local) hacen cumplir las
  reservas dentro de su frontera de serialización (lock por recurso o compare-and-swap
  atómico condicionado a la generación esperada); el bypass por Git/GitHub directo
  permanece documentado como riesgo residual aceptado (sin protección nativa en `main`).
- La telemetría de coordinación no puede depender de la reproducción del spool del adapter
  hasta corregir el defecto de indentación de `drain_spool` (`bin/memory-adapter:349-389`)
  y cubrirlo con pruebas multi-registro + scope vacío.
- La evidencia de verificación se liga a SHAs exactos y se invalida al mover la base — costo
  de re-verificación cuando `main` avanza.
- L3 portable continuity sigue NO-GO hasta T06-P; no se certifica por esta vía.

## Test plan (T01–T20 + S1–S6)

Fixtures semánticos independientes de conflictos textuales de merge (#401/#406):

- **T01–T05:** regresiones en clean merge sin conflicto textual (patrones #391 y #366):
  (a) candidato sustituido de #391 `2a166cf66d06060ba905408349ca6230a7ac73da` (revisado vs `3dced571`)
  eliminando −15 líneas de la sección Fase 7 añadida por #366 en `CURRENT-STATUS.md`; y (b) candidato
  sustituido de #366 `b39614dd2521562debceed1c288590a149fcdce2` (revisado vs `3dced571`) revirtiendo
  el fix de ruta `/opt/infra-agent-memory/secrets` a `/etc` de #391 en `AGENT-MEMORY-CLIENT.md`.
  Ambos fixtures deben detectar la reversión aunque Git reporte clean merge.
- **T06–T10:** dos ramas editan el mismo archivo de roadmap con adiciones adyacentes y reconciliación
  de conflictos (patrones #388 y #382 — `76574949b0c8ca08e83273253bbb6518792d0463` revisado vs
  `73e19f9c`, re-reconciliado en `6339043f`; y `2b07d3c96ea67cac7e228151e8be166d30c5af31`
  revisado vs `e675fac2`, re-reconciliado en `e888c2f8`) — el merge resuelto debe preservar ambos
  conjuntos de líneas y detectar si la resolución toma el lado obsoleto del candidato.
- **T11–T15:** eliminación silenciosa en clean merge vs eliminación intencional — el fixture
  distingue remoción accidental (requiere revisión explícita) de deletion deliberada.
- **T16–T20:** evidencia ligada a HEAD/base exacta; al mover la base, la evidencia se marca
  inválida y exige re-verificación.

Escenarios sintéticos de coordinación (S1–S6):

- **S1:** `main` avanza durante la preparación del candidato.
- **S2:** dos ramas editan el mismo archivo de roadmap.
- **S3:** clean merge con eliminación silenciosa de contenido previo.
- **S4:** evidencia obsoleta tras movimiento de base.
- **S5:** el HEAD revisado cambia antes del merge (binding exacto violado).
- **S6:** eliminación intencional vs remoción accidental sospechosa — la segunda exige
  revisión explícita antes de integrar.

## Rollout y puertas de aprobación

1. **Fase read-only/advisory** con cargas sintéticas (#406 fixtures) — sin enforcement activo.
2. **Revisión independiente Codex** del código de enforcement (obligatoria antes de cualquier
   modo que bloquee).
3. **Aprobación de rollout del Product Owner** para pasar de advisory a enforcement en
   producción; inicio solo con cargas sintéticas validadas.
4. Cada avance de fase requiere autorización específica; una aprobación anterior no autoriza
   la siguiente (consistente con la política Journal D-019/D-025).

## No-objetivos y limitaciones explícitas

- **No** se modifica la configuración de GitHub ni se hace prerequisito del merge queue.
- **No** hay claim de enforcement obligatorio a nivel de repositorio; el bypass directo por
  Git/GitHub es riesgo residual aceptado y documentado.
- **No** se implementan frontends de Agent Memory Center (#338) ni Engineering Intelligence (#344).
- **No** se certifica la continuidad portable L3 (gated por #311 / T06-P).
- Las páginas de memoria ordinarias (checkpoints, handoffs) **no** son locks; su uso como
  primitivas de concurrencia está explícitamente excluido.
- La expiración de leases es perezosa (al prepare), sin sweeper en background; un run muerto
  puede seguir "activo" hasta el próximo claim sobre el mismo workstream.
