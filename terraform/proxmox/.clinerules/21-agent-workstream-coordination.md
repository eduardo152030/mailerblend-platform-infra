# 21 — Coordinación de workstreams de agentes y gobernanza de merges

**Estado:** `APPROVED` — regla canónica de coordinación. El enforcement activo
requiere revisión independiente Codex y aprobación explícita del Product Owner
(ver puertas de rollout al final). Por defecto opera en modo read-only/advisory.

## Alcance

Registra, coordina y gobierna la integración de workstreams paralelos de agentes
(Kimi, MCA, Codex, Cline) sobre el mismo repositorio. No implementa lógica de
coordinación Python (#395/#394/#398/#401); define las reglas de gobernanza que
dichas implementaciones deben respetar.

## Registro obligatorio de workstream

Todo agente debe registrar su workstream antes de iniciar cambios en el
repositorio, declarando:

- **Identidad autenticada** vía claims de managed-run CT640 (`normalize_agent` +
  `authorize_run_owner`). La atribución es señal de workflow, no frontera de
  seguridad.
- **Scope declarado:** paths exactos o patrones que el workstream modificará.
- **Tipo de exclusión:** compartido (coordination) o exclusivo (exclusive).

Las páginas ordinarias de memoria (checkpoints, handoffs) **nunca** son locks
autoritativos ni primitivas de concurrencia.

## Detección de solapamiento y resultados

El sistema evalúa el scope declarado contra workstreams activos y devuelve uno:

- **`ALLOW`:** sin solapamiento; el agente procede.
- **`COORDINATE_REQUIRED`:** cualquier solapamiento que no cumpla la condición de
  exclusividad duplicada — path idéntico o anidado con ambos scopes compartidos, o
  uno compartido y otro exclusivo, componente compartido, PR concurrente o
  solapamiento parcial/adyacente; los agentes deben coordinar antes de mutar.
- **`BLOCK_DUPLICATE_EXCLUSIVE`:** dos workstreams reclaman exclusividad sobre el
  mismo recurso; se rechaza el segundo. Tareas independientes **nunca** se bloquean.

## Reservas durables y fencing tokens

Las reservas se aplican en los puntos de mutación soportados: managed-run claims
vía HTTP autenticado, worktree wrapper, pre-PR check y coordinated merge wrapper.
Cada adquisición incrementa una **generación monotónica** por recurso que actúa
como fencing token. Renovaciones, liberaciones y mutaciones con generación
anterior son rechazadas. El almacén es SQLite local durable (`BEGIN IMMEDIATE`,
archivo 0600 en directorio 0700), nunca páginas de memoria.

## Validación de worktree (pre-creación)

Antes de crear un worktree, verificar:

1. Identidad del repositorio remoto (`origin` URL).
2. Ownership del worktree y rama (sin colisión con workstreams activos).
3. Base SHA exacta (`git fetch origin main` + verificación).
4. Estado limpio (sin dirty/untracked files que interfieran).
5. Scope declarado compatible con reservas activas.

## Simulación pre-PR e invariantes de diff semántico

Antes de abrir un PR, ejecutar merge simulado en worktree desechable y comparar
el diff contra los invariantes:

- Contenido previo de `main` preservado (sin reversión silenciosa).
- Eliminaciones intencionales distinguibles de remociones accidentales; las
  segundas requieren revisión independiente explícita.
- La evidencia se liga al HEAD/base exacto y **se invalida** si la base o el HEAD
  revisado se mueve antes del merge.

## Integración coordinada y reconciliación post-merge

La integración sigue un orden dependiente-aware en un único carril de merges
gestionados. Cada merge requiere:

- HEAD revisado exacto + SHA actual de `origin/main`.
- Revisión independiente (mecanismo A o B de Rule 06).
- Verificación post-merge del estado `MERGED` y presencia del SHA en `origin/main`.

La reconciliación post-merge detecta reversiones semánticas no visibles por el
check textual `mergeable`. **Nunca** se modifica automáticamente la rama activa
de otro agente.

## Telemetría de coordinación

Los eventos de coordinación (claims, reservas, integraciones, reconciliaciones)
se publican reutilizando el sobre HMAC-SHA256 versionado (`v1.0.0-overnight`) y
el spool del adapter según `event-contracts.md`. No se introduce un canal
paralelo. El estado `UNKNOWN` permanece como `UNKNOWN`; nunca se infiere éxito.

## Recuperación de ownership interrumpido

Si un run se interrumpe, la recuperación rechaza generaciones obsoletas y
requiere re-registro del workstream. La continuidad portable L3 sigue bloqueada
por #311 / T06-P (NO-GO); no se certifica por esta vía.

## Limitación explícita: sin protección nativa en `main`

GitHub `main` **no** tiene protección nativa de rama ni merge queue (aceptado
explícitamente por el Product Owner el 2026-12-12). Las operaciones Git/GitHub
directas fuera de los entry points gestionados pueden bypassear los controles.
**Nunca** se claim enforcement obligatorio a nivel de repositorio; el bypass es
riesgo residual documentado.

## Puertas de rollout

1. **Fase read-only/advisory** con cargas sintéticas — sin enforcement activo.
2. **Revisión independiente Codex** del código de enforcement (obligatoria antes
   de cualquier modo que bloquee).
3. **Aprobación de rollout del Product Owner** para pasar de advisory a
   enforcement en producción; inicio solo con cargas sintéticas validadas.
4. Cada avance de fase requiere autorización específica; una aprobación anterior
   no autoriza la siguiente.

## Preservación de reglas existentes

Esta regla complementa y **no sustituye** ninguna regla existente (01–20). Las
reglas previas permanecen vigentes e íntegras.