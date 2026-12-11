# Fase VI — Agente autónomo de conocimiento MCA (Issue #378)

## Trazabilidad

- **Issue principal:** [#378](https://github.com/eduardo152030/mailerblend-platform-infra/issues/378)
- **Rama:** `feat/phase6-mca-knowledge-agent`
- **Worktree:** `../mailerblend-platform-infra-phase6-mca-knowledge`
- **Base inicial (`review_base`):** `d46bdff5c431301e5784ed029c7137fdd87202a2`
- **Estado:** IN PROGRESS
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

- [ ] `~/.config/knowledge-platform/` en `0700` y credenciales en `0600`; proceso MCA autenticado en Outline.
- [ ] Documento canónico único de AI-Memory/CT640 en Outline (sin duplicados), con URL, UUID y revisiones registradas.
- [ ] Diagrama Draw.io nativo guardado, reabierto y editado por segunda vez en CT634.
- [ ] Diagrama PlantUML renderizado en CT635, publicado con PNG + `.puml` y verificado por hash e idempotencia.
- [ ] Onboarding de futuros agentes documentado y enlazado.
- [ ] Evidencia de ejecución MCA (sesiones OpenCode, tokens locales en `opencode.db`, operaciones API autenticadas).
- [ ] Lecciones y referencias guardadas en AI-Memory CT640 (`--agent mca`).
- [ ] Revisión independiente Kimi y notificación EVA Telegram `DELIVERED`.

## Ruta y versión del plan

- Ruta: `terraform/proxmox/docs/roadmap/planes/PHASE6-MCA-KNOWLEDGE-AGENT-PLAN.md`
- Versión: 1.0 (2026-12-10, Europe/Madrid)
