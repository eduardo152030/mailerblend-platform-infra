# Fase VI — Agente autónomo de conocimiento MCA (Issue #378)

## Trazabilidad

- **Issue principal:** [#378](https://github.com/eduardo152030/mailerblend-platform-infra/issues/378)
- **PR:** [#388](https://github.com/eduardo152030/mailerblend-platform-infra/pull/388)
- **Rama:** `feat/phase6-mca-knowledge-agent`
- **Worktree:** `../mailerblend-platform-infra-phase6-mca-knowledge`
- **Base inicial (`review_base`):** `d46bdff5c431301e5784ed029c7137fdd87202a2`
- **Estado:** DONE (implementación y aceptación verificadas por Kimi; PR pendiente de integración por el PO)
- **Ejecutor principal:** MCA (`mac-ai` / OpenCode 1.19.6, modelo local `qwen4-35b-a3b-ud-iq4_xs` en el Mac).
- **Supervisor:** Kimi (Cline / KIMI_MOONSHOT_AI) — planificación, delegación acotada, verificación independiente y desbloqueo técnico. Sin auto-merge.
- **Issues relacionados:** #94 (índice Home y plantilla LXC), #95 (piloto CT618), #376/#377 (MCA notificaciones), #380/#381 (sonda Blackbox CT640).

## Alcance

1. **Issue #378 — Credencial de Outline para MCA:**
   - Reutilizar el token de agente existente en `~/.local/state/knowledge-private.TJ2CeY/runtime/agent-api-token` (verificado contra `https://infra-doc.mailerblend.com`).
   - Instalar `OUTLINE_URL` y `OUTLINE_API_TOKEN` en el almacén privado WSL `~/.config/knowledge-platform/` con permisos `0700` (directorio) y `0600` (archivos), inyectados al entorno de MCA sin exponer valores en Git, logs, Telegram, AI-Memory ni prompts.
   - Verificar acceso API desde un proceso MCA real (`documents.search`, `collections.list`, `documents.info` y publicación/actualización controlada con lectura posterior).
2. **Aceptación real CT640 (AI-Memory):**
   - Reconciliar Outline y Git: no existe hoy documento canónico de AI-Memory/CT640 en Outline.
   - MCA debe localizar/verificar la inexistencia, crear o actualizar la ficha canónica `AI-Memory · Memoria persistente de agentes (CT640)` en la colección autorizada de infraestructura usando la plantilla oficial del Content Agent.
   - Contenido: propósito y arquitectura, responsabilidades de CT640, integración Kimi y MCA, herramientas MCP nativas v3.7.4, organización por proyecto, alimentación/recuperación de conocimiento, colaboración cruzada, handoffs/checkpoints, relación con GitHub y Outline, limitaciones operativas conocidas (T06-P/L3 bloqueados, Codex pendiente por cuota, observación 24h y gates de seguridad #329/#330 abiertos).
3. **Diagrama Draw.io editable (CT634):**
   - Crear mediante la integración nativa de Outline → Draw.io (`https://infra-diagrams.mailerblend.com`) en el bloque definitivo de la ficha canónica.
   - Nodos reales: Kimi, MCA, Codex (marcado como pendiente/no ejecutado en Fase VI), VS Code / CLI, cliente MCP, CT640 AI-Memory, conocimiento por proyecto, CT633 Outline, CT634 Draw.io, CT635 PlantUML, GitHub, notificaciones EVA y fronteras de confianza/autenticación.
   - Verificar guardado, recarga, reapertura, segunda edición y conservación del XML editable.
4. **Diagrama PlantUML (CT635):**
   - Fuente `.puml` versionada en `docs/runbooks/knowledge-platform/diagrams/ct640-agent-memory-lifecycle.puml`.
   - Renderizado mediante CT635 (túnel SSH estricto a `127.0.0.1:18080` → `192.168.1.64:8080`, perfil SANDBOX).
   - Publicación con `scripts/knowledge-platform/publish.py` y clave estable `ct640-agent-memory-lifecycle`, adjuntando PNG y fuente `.puml`, con verificación de hashes e idempotencia (`unchanged` en segunda ejecución).
5. **Onboarding futuro de agentes:**
   - Procedimiento independiente del proveedor para nuevos agentes autorizados (identidad, descubrimiento, credenciales 0600, Outline REST/MCP, Draw.io, PlantUML, AI-Memory, verificación y renovación/revocación) integrado en la documentación canónica y runbooks existentes.
6. **Backlog #94 / #95:**
   - Reconciliar estado real en Outline y Git; no repetir trabajo ya completado. Prioridad a #378 y aceptación CT640.
7. **Cierre:**
   - Revisión independiente de Kimi de los entregables publicados.
   - Persistencia de lecciones y referencias en CT640 AI-Memory con identidad `mca`.
   - Informe final persistido en GitHub y AI-Memory, y enviado por EVA Telegram con `--agent mac-ai` hasta recibo `DELIVERED`.

## Límites y exclusiones

- Sin cambios en infraestructura de producción (Terraform/PVE), credenciales del host PVE, servidor de inferencia del Mac, contenedores nuevos ni dashboards.
- Sin ejecución de Codex.
- Sin privilegios globales de administrador en Outline ni acceso a colecciones privadas ajenas.
- Sin modificaciones a secretos en prompts o logs.

## Criterios de aceptación verificables y pruebas

- [x] `~/.config/knowledge-platform/` en `0700` y credenciales en `0600`; proceso MCA autenticado en Outline (`documents.search` 200 y `attachments.redirect` 302).
- [x] Documento canónico único de AI-Memory/CT640 en Outline (sin duplicados): UUID `93ebe37f-bc12-4e63-ae13-817918ef77de`, rev. 21.
- [x] Diagrama Draw.io nativo guardado (`files.create` 200), reabierto (`files.get` 200, XML persistido 8.782 bytes) y editado por segunda vez en CT634.
- [x] Diagrama PlantUML de secuencia renderizado en CT635, publicado con PNG (72.899 bytes) + `.puml` (SHA256 `ad72f2d2…`) y verificado `unchanged` en segunda ejecución y por Kimi.
- [x] Onboarding multi-agente de 13 pasos documentado en la ficha canónica y custodia/renovación/revocación en `KNOWLEDGE-PLATFORM-AI-INTEGRATION.md`.
- [x] Evidencia de ejecución MCA (7 sesiones OpenCode `qwen4-35b-a3b-ud-iq4_xs`: 634.054 tokens de entrada / 85.162 de salida / 9.885.383 cache_read en `opencode.db`).
- [x] Lecciones y referencias guardadas en AI-Memory CT640 con identidad `agent-mca` (`solutions/workstreams/phase6-issue-378/deliverables.md`, `sessions/mca-phase6-task5-2026-12-11/outcome.md`).
- [x] Revisión independiente Kimi (corrección de duplicado Draw.io aplicada por MCA en rev. 21) y notificación EVA Telegram `DELIVERED`.

## Resultados verificados (2026-12-11, Europe/Madrid)

- **Ficha canónica:** https://infra-doc.mailerblend.com/doc/ai-memory-arquitectura-integracion-y-operacion-ct640-x7dLdKIQ45 (colección `Mailerblend Infrastructure & Operations`, `c87cbc11-35ab-44c3-b29b-328ba07d9df1`).
- **Draw.io:** adjunto nativo `177a6890-20e0-4c00-afd3-86586d7dc2cc` (40.067 bytes, XML editable comprimido en `content`), fuente versionada `docs/runbooks/knowledge-platform/diagrams/ct640-ai-memory-architecture.drawio`.
- **PlantUML:** adjuntos PNG `920d3945-dade-4918-8565-077dc049ee7f` y fuente `8f646a55-c04a-4b30-8ea3-23831d8ed87e`, clave estable `ct640-agent-memory-lifecycle`.
- **Clave unificada de agente:** ID `5f8af593-eedf-470c-b195-3e66e228fc76` (usuario miembro `outline-agent`, sin privilegios globales).
- **Informe completo:** [PHASE6-MCA-KNOWLEDGE-AGENT-REPORT.md](PHASE6-MCA-KNOWLEDGE-AGENT-REPORT.md).
- **Pendientes / decisiones del PO:** integrar el PR tras revisión independiente de gobernanza (regla 06); purgar por admin las 2 reservas de adjunto huérfanas sin bytes (`45343698-…`, `4b067a8d-…`) creadas durante el diagnóstico inicial; seguimiento de gates #329/#330.

## Ruta y versión del plan

- Ruta: `terraform/proxmox/docs/roadmap/planes/PHASE6-MCA-KNOWLEDGE-AGENT-PLAN.md`
- Versión: 1.1 (2026-12-11, Europe/Madrid) — cierre de ejecución y verificación.
