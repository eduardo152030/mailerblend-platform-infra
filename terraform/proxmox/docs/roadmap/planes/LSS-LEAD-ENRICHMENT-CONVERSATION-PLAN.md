# LSS #416 Fase 2 — Lead Enrichment & Conversation (QA)

**Estado:** QA_DEPLOYED — INACTIVE_WORKFLOW — INTERNAL_CIRCUIT_VALIDATED
**Rama / worktree:** `ops/lss-416-lead-enrichment` · `/tmp/lss416-enrichment`
**Dependencia:** PR #434 (`ops/lss-416-hybrid-discovery`) debe integrarse antes que este PR.

## Alcance

- Recuperar el workflow histórico `2. Lead Enrichment` y ampliarlo con conversación asíncrona sin crear nuevos servicios, contenedores, bases de datos ni plataformas.
- Horario Europe/Madrid L–V: 09:00–11:00 (nuevas aceptaciones, investigación y primeras conversaciones) y 15:00–18:00 (continuidad y respuestas).
- Nunca investigar ni contactar antes de una aceptación real verificada en CRM.
- Mantener revisión humana de los mensajes comerciales; no confundir borrador preparado con mensaje enviado.

## Validación en CT637 QA (15/12/2026)

- Marisa Almazor, Yago D. y Carlos Gallardo Piqué figuran con `relationship_status=NONE` y `accepted_at=NULL`; no hay aceptaciones reales todavía.
- `GET /enrichment-queue` devuelve `count=0` y `POST /conversation-check` rechaza (HTTP 409) cualquier lead sin aceptación verificada.
- El workflow `LssLeadEnrich416v1` se importó **inactivo** en n8n QA.
- 7 pruebas unitarias de reglas de conversación y del grafo (`test_conversation_rules.py`, `test_enrichment_workflow.py`).
- Acceso temporal noVNC (`x11vnc` + `websockify`) retirado en CT620 y contraseña temporal eliminada.
