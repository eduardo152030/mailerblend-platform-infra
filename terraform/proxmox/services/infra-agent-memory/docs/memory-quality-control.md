# Control de calidad de la memoria — infra-agent-memory

**Versión:** `v1.0.0-overnight`

No todo lo que aprende un agente es necesariamente correcto. Esta guía define
las herramientas de gobierno del conocimiento y su relación con los contratos
MCP, eventos y capacidades nativas de `ai-memory` v3.7.4.

## Funcionalidades de gobierno

| Funcionalidad | Propósito | Capacidad nativa / contrato MCP | Estado |
|---|---|---|---|
| Memory Inspector | Examinar una memoria individual | `memory_read_page`, `memory_read_session_observations` | Disponible |
| Provenance | Conocer origen y evidencia | Frontmatter (`last_modified_by`, `updated_at`, `page_id`) + `memory_query` | Disponible |
| Memory Correction | Corregir información incorrecta | `memory_patch_page`, `memory_write_page`, `memory_feedback` (`signal: wrong` / `stale`) | Disponible |
| Conflict Detection | Detectar memorias contradictorias | `memory_lint` + `memory_query` por título/tag + revisión cruzada | Parcial (requiere heurística) |
| Stale Memory | Identificar conocimiento obsoleto | `memory_lint`, `memory_forget_sweep`, `memory_feedback` (`signal: stale`) | Disponible |
| Usage Tracking | Saber si una memoria resulta útil | `memory_feedback` (`signal: helpful` / `not_helpful`) + evento `memory.reused` | Disponible con instrumentación |
| Deduplication | Evitar conocimiento repetido | `memory_resolve_write_target`, `memory_query` pre-escritura, `memory_forget_sweep` | Parcial |
| Access Control | Separar proyectos y usuarios | Autenticación por token de agente + `workspace`/`project` | Disponible |
| Memory Lifecycle | Gestionar retención y caducidad | `memory_forget_sweep`, TTL en frontmatter, eventos de retención | Disponible |
| Human Approval | Aprobar aprendizajes críticos | `memory_auto_improve` con `require_approval=true`, PRs, páginas `_pending/` | Disponible vía flujos existentes |

## Contratos MCP aplicables

- `memory.search` y `memory.read` implementan **Memory Inspector**.
- `memory.get_rules` devuelve **provenance** obligatoriamente.
- `memory.save_lesson`, `memory.save_solution`, `memory.report_failure` escriben páginas con metadatos de origen.
- `memory.feedback` soporta **Memory Correction**, **Stale Memory** y **Usage Tracking**.
- `memory.checkpoint` y `memory.resume` (modo `page`) preservan estado con lifecycle controlado.
- `memory.end_session` cierra el ciclo de una sesión y registra outcome.

## Proceso de calidad recomendado

1. **Antes de escribir:** buscar con `memory.search` para detectar duplicados (`Deduplication`).
2. **Al escribir:** incluir `evidence_reference` y tags para `Provenance` y clasificación.
3. **Después de recuperar:** el agente debe valorar utilidad con `memory.feedback` (`Usage Tracking`).
4. **Periódicamente:** ejecutar `memory_lint` para detectar conflictos, duplicados y páginas stale.
5. **Retención:** `memory_forget_sweep` aplica TTL y políticas de lifecycle.
6. **Crítico:** decisiones de alto impacto pasan por PR o aprobación humana antes de convertirse en `_rules/`.

## Eventos relacionados

- `memory.created` — nuevo conocimiento.
- `memory.updated` — corrección o evolución.
- `memory.corrected` — marcado como `wrong`/`stale`.
- `memory.retrieved` — recuperado (no implica utilidad).
- `memory.reused` — confirmación de uso posterior.

## Límites y trabajo pendiente

- `Conflict Detection` no es nativo: requiere heurística de similitud y revisión cruzada.
- `Deduplication` automático total no está garantizado; se recomienda búsqueda previa.
- `Human Approval` para `_rules/` debe seguir el flujo de PR independiente de la plataforma de memoria.
