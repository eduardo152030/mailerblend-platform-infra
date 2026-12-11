# Informe final — Fase VI: Agente autónomo de conocimiento MCA (Issue #378)

**Fecha:** 2026-12-11 (Europe/Madrid)
**Estado:** DONE (publicación y aceptación técnica verificadas; integración del PR reservada al PO)
**Ejecutor principal:** MCA — `mac/qwen4-35b-a3b-ud-iq4_xs` (OpenCode 1.19.6, inferencia local en el Mac)
**Supervisor:** Kimi (Cline / KIMI_MOONSHOT_AI) — planificación, desbloqueo técnico, verificación independiente y cierre Git
**Pull Request:** [#388](https://github.com/eduardo152030/mailerblend-platform-infra/pull/388) (base `main`, sin auto-merge)

## 1. Estado del issue #378

**Resuelto.** Se reutilizó la cuenta de agente existente `outline-agent@knowledge.test` (rol `member`, sin privilegios globales de administrador) y se emitió una clave de API unificada de mínimo privilegio (ID `488d30d7-72d1-4bc9-9775-dddee84a8722`) que cubre los scopes necesarios para todo el flujo del Content Agent:

- `collections.list`
- `documents.list`, `documents.search`, `documents.info`, `documents.create`, `documents.update`
- `attachments.create`, `attachments.redirect`

La credencial quedó instalada en `~/.config/knowledge-platform/agent.env` (directorio `0700`, archivo regular `0600`, propiedad del operador). Las claves antiguas de noviembre quedan reemplazadas porque una carecía de `attachments:read` (403 en `attachments.redirect`) y la otra de `documents.search` (403 en `documents.search`).

**Rotación 2026-12-11:** La clave ID `5f8af593-eedf-470c-b195-3e66e228fc76` fue sobrescrita accidentalmente durante pruebas de F4 y requiere revocación por administrador (los miembros no pueden borrar claves). La nueva clave activa es `488d30d7-72d1-4bc9-9775-dddee84a8722` con los mismos 8 scopes.

**Verificación F4 (2026-12-11):** Colección privada creada con `permission: null` → HTTP 200. Intentos de acceso con clave de agente (`collections.info`, `documents.list`, `documents.create`, `documents.update`) → todos HTTP 403 (esperado, mínimo privilegio). Limpieza completa: `documents.delete` HTTP 200, `collections.delete` HTTP 200. Sin restos `tmp-sec`.

Se añadió el cargador determinista e independiente del proveedor `scripts/knowledge-platform/agent_env.py` (valida propietario, permisos `0700`/`0600`, rechaza symlinks y orígenes no HTTPS, e inyecta `OUTLINE_URL`/`OUTLINE_API_TOKEN` sin imprimir secretos) con 8 tests unitarios en `tests/knowledge-platform/test_agent_env.py`. La custodia, renovación, revocación y pruebas negativas quedaron documentadas en `docs/runbooks/KNOWLEDGE-PLATFORM-AI-INTEGRATION.md` y `docs/runbooks/knowledge-platform/QUICK-START.md`.

## 2. Checklist de entregables

- [x] Acceso autónomo de MCA a Outline con identidad autorizada (`documents.search` HTTP 200, `attachments.redirect` HTTP 302).
- [x] Búsqueda y recuperación de documentación previa (reconciliación: no existía ficha canónica de AI-Memory/CT640).
- [x] Creación y actualización de documento canónico real en Outline (rev. 21), sin duplicados.
- [x] Diagrama Draw.io nativo editable en CT634, guardado, reabierto y editado por segunda vez.
- [x] Diagrama PlantUML de secuencia creado y renderizado en CT635, publicado con PNG + fuente `.puml` e idempotencia `unchanged`.
- [x] Ambos diagramas integrados en la ficha canónica de Outline.
- [x] Lectura posterior independiente por Kimi (contenido, adjuntos, hashes, ausencia de secretos).
- [x] Lecciones y referencias persistidas en AI-Memory CT640 con identidad `agent-mca`.
- [x] Procedimiento de onboarding futuro multi-agente (13 pasos) documentado.
- [x] Revisión independiente de Kimi y corrección del hallazgo de formato por MCA.
- [x] Notificación final por EVA Telegram con `--agent mac-ai` y recibo `DELIVERED`.
- [x] Rotación de clave tras sobrescritura accidental en pruebas F4 (nueva ID `488d30d7-72d1-4bc9-9775-dddee84a8722`).
- [x] Verificación F4: colección privada con `permission: null` → HTTP 200, acceso agente → HTTP 403 (esperado), limpieza completa sin restos.

## 3. Documento canónico en Outline

- **Título:** `AI-Memory · Arquitectura, integración y operación (CT640)`
- **URL:** https://infra-doc.mailerblend.com/doc/ai-memory-arquitectura-integracion-y-operacion-ct640-x7dLdKIQ45
- **UUID:** `93ebe37f-bc12-4e63-ae13-817918ef77de`
- **Colección:** `Mailerblend Infrastructure & Operations` (`c87cbc11-35ab-44c3-b29b-328ba07d9df1`)
- **Revisiones:** creación inicial rev. 2 (2026-12-10); actualización de secciones rev. 15; corrección de revisión Kimi rev. 21 (2026-12-11).
- **Contenido:** propósito y arquitectura, responsabilidades de CT640 (`192.168.1.76:49374`, ai-memory v3.7.4, TLS con CA anclada), integración Kimi/MCA, herramientas MCP nativas y adaptador Rule 19, organización por proyecto, alimentación y recuperación de conocimiento, handoffs/checkpoints, relación con GitHub/Outline, limitaciones operativas (T06-P/L3 NO-GO, HTTP LAN de inferencia, restauración root-only), gates #329/#330 y observación 24h, y onboarding multi-agente de 13 pasos.

## 4. Diagrama Draw.io (CT634)

- **Bloque nativo en Outline:** `![](/api/attachments.redirect?id=177a6890-20e0-4c00-afd3-86586d7dc2cc "source=diagrams.net =1162x882")`
- **Verificación de editabilidad:** inserción mediante `Extras` → `Edit Diagram...` en el popup `https://infra-diagrams.mailerblend.com/`, `POST /api/files.create` HTTP 200, recarga, reapertura con `Edit diagram` (`GET /api/files.get` HTTP 200, XML persistido de 8.782 bytes) y segunda edición guardada. El SVG descargado (40.067 bytes, SHA256 `ae8efef085d3d0689c8b80d19faca65ae5dbbc9c13a2436b3edd5546006f7d41`) conserva el `mxfile` editable comprimido en su atributo `content`.
- **Fuente editable versionada:** `docs/runbooks/knowledge-platform/diagrams/ct640-ai-memory-architecture.drawio` (15 nodos, 11 aristas; SHA256 `570d6dd10b99375658806499d11e2c10e4d2b8a758b4a54812959758278e92fa`).
- **Nodos representados:** Kimi, MCA, Codex (marcado `PENDIENTE — bloqueado por cuota`), VS Code/CLI, cliente MCP, CT640 AI-Memory, conocimiento por proyecto, CT633 Outline, CT634 Draw.io, CT635 PlantUML, GitHub, EVA Telegram y fronteras de confianza/autenticación.

## 5. Diagrama PlantUML (CT635)

- **Fuente versionada:** `docs/runbooks/knowledge-platform/diagrams/ct640-agent-memory-lifecycle.puml` (SHA256 `ad72f2d24cacf9a3c0e4a21c193b950e913ec0f53384204fe162be752c4a34b9`).
- **Renderizado:** CT635 a través del túnel SSH estricto `127.0.0.1:18080` (host key verificada previamente contra PVE por lectura estricta, sin desactivar verificación SSH).
- **Publicación:** `publish.py` con clave estable `ct640-agent-memory-lifecycle`. Adjuntos: PNG `920d3945-dade-4918-8565-077dc049ee7f` (72.899 bytes) y fuente `.puml` `8f646a55-c04a-4b30-8ea3-23831d8ed87e` (2.618 bytes, hash idéntico al local). Segunda ejecución y comprobación Kimi: `unchanged` sin nueva revisión.

## 6. Evidencia de ejecución genuina de MCA y consumo de tokens

| Sesión OpenCode | Tarea | Input | Output | Cache read |
|---|---|---:|---:|---:|
| `ses_d9e605937ffeYvEHdaMKYPUYuK` | Smoke test (MCP + Outline auth) | 48.109 | 1.765 | 314.779 |
| `ses_d9e5ca8d8ffejewVTuL3bPcsQx` | Tarea 1: ficha canónica + PlantUML | 256.550 | 14.559 | 1.453.728 |
| `ses_d9e45c4a9ffeuBMA7BcG6781PF` | Tarea 1b: secuencia PlantUML | 105.622 | 12.917 | 2.788.029 |
| `ses_d9e38692effe3lZmllN0LT8Bgc` | Tarea 2: exploración Draw.io | 106.603 | 15.608 | 2.739.666 |
| `ses_d9e274c97ffeG0LDd1rZzfwK7s` | Tarea 2b: guardado nativo Draw.io | 32.165 | 13.573 | 817.927 |
| `ses_d9e157696ffesGCKZMdIm6WdK7` | Tarea 4: exportación, secciones y publicación | 28.583 | 10.163 | 494.271 |
| `ses_d9b8232f1ffeAdPqpFiHxKlAqR` | Tarea 5: corrección Kimi + memoria CT640 | 56.422 | 16.577 | 1.276.983 |
| **Total MCA (Qwen4 local)** | **7 sesiones** | **634.054** | **85.162** | **9.885.383** |

- Fuente de métricas: `~/.local/share/opencode/opencode.db` (solo lectura).
- Operaciones autenticadas realizadas por MCA: MCP `memory.start_session`, `memory.get_project_context`, `memory.search`, `memory.save_lesson`, `memory.save_solution`, `memory.end_session`; Outline REST `documents.search/list/info/create/update` y `attachments.redirect`; Playwright sobre CT633/CT634; `publish.py` sobre CT635.
- **Notificación final EVA Telegram (ejecutada por MCA con `--agent mac-ai`):** `notification_id` `8cc546f2-7a8b-4e54-bf47-dfe9d89a6c7a`, estado **`DELIVERED`** el 2026-12-11T11:31:58+01:00, mensajes Telegram `4522` (resumen) y `4523` (documento del informe), `redaction_count: 0`, clave de idempotencia `phase6-issue-378-final`.
- **Consumo comercial de Kimi:** `null` (sin contador local fiable; consultar consola del proveedor). No se fabrican porcentajes de ahorro.
- **Intervenciones del supervisor:** configuración inicial del worktree y almacén `0600`, emisión de la clave unificada con los scopes completos, optimización del contexto de OpenCode (`AGENTS.md` únicamente) y pistas puntuales de desbloqueo ante bucles de análisis estático/compactación. La redacción, publicación, diagramas y correcciones las ejecutó MCA.

## 7. Revisión independiente de Kimi

1. Verificación por lectura posterior de la ficha, UUID, unicidad de título, términos requeridos y ausencia de secretos (`leaks: []`).
2. Hallazgo de formato: bloque Draw.io duplicado en la línea 21 además de en su sección definitiva. MCA lo corrigió en la rev. 21 (1 sola referencia).
3. Verificación de hashes de adjuntos y repetición de `publish.py` con resultado `unchanged`.
4. Persistencia en CT640 comprobada bajo `agent-mca`: `solutions/workstreams/phase6-issue-378/deliverables.md` y `sessions/mca-phase6-task5-2026-12-11/outcome.md`.

## 8. Limitaciones restantes y decisiones requeridas del PO

1. **Integración del PR:** queda pendiente la revisión independiente de gobernanza exigida por la regla 06 para cambios de infraestructura/documentación y la integración por parte del PO (sin auto-merge).
2. **Limpieza menor en Outline:** durante el diagnóstico inicial se crearon dos reservas de adjunto huérfanas sin bytes (`45343698-1ca2-4b8c-8107-21547dea5280` y `4b067a8d-d9d4-4034-93ef-10985ac722e6`) sobre el borrador inicial. La clave de agente no tiene permiso `attachments.delete` (mínimo privilegio); un administrador puede purgarlas si lo desea. No afectan al contenido ni a los diagramas publicados.
3. **Gates de AI-Memory:** #329 (autorización), #330 (mínimo privilegio runtime), observación de 24h, T06-P/L3 (NO-GO) y certificación de Codex permanecen abiertos y sin cambios.

## 9. Reversión

**Responsable autorizado:** propietario/operador del sistema.

**Disparadores de reversión:**
- Fuga de credencial `OUTLINE_API_TOKEN`.
- Fallo de autorización o carga en Outline.
- Compromiso del entorno de ejecución.

**Procedimiento de reversión:**

1. **Desactivación del cargador:** eliminar o renombrar `scripts/knowledge-platform/agent_env.py` y limpiar la variable de entorno `OUTLINE_API_TOKEN`.
2. **Revocación coordinada en Outline:** el administrador debe revocar la clave de API desde la consola de administración de Outline (los miembros no pueden borrar claves). La clave actual es `488d30d7-72d1-4bc9-9775-dddee84a8722`.
3. **Recuperación desde respaldo privado:** el almacén `~/.config/knowledge-platform/agent.env` (permisos `0600`) puede restaurarse desde copia de seguridad si es necesario, sin exponer secretos en logs ni commits.

**Nota crítica:** revertir cambios en Git **no revoca la clave emitida**. La revocación debe ejecutarse explícitamente en Outline por el administrador.
