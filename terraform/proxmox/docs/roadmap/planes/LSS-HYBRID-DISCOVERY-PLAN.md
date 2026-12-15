# LSS #433 — Descubrimiento híbrido automático (Google Places + Brave Search)

**Estado:** QA_DEPLOYED — READY_FOR_OWNER_TESTING
**Fase:** 7 · [Issue #433](https://github.com/eduardo152030/mailerblend-platform-infra/issues/433) · Part of #416
**PR:** [#434](https://github.com/eduardo152030/mailerblend-platform-infra/pull/434)
**Rama / worktree:** `ops/lss-416-hybrid-discovery` · `/tmp/lss416-discovery`
**Base SHA:** `cefb836da89175e197963f7b07c0bd9b592e1e14`

## Alcance

- Automatizar el descubrimiento de profesionales reales para GUARDIAN, MOTOR y FORTALEZA combinando Google Places, Brave Search API y fuentes corporativas públicas.
- Mantener el workflow canónico `Lss3Packs416v1` (nodo `Hybrid Discovery` en la rama del piloto) y el importador transaccional existente (`run_import` + `save_proposal`).
- Almacenar la credencial de Brave exclusivamente en `/opt/lss-qa/brave.env` (0600) en CT637; copia temporal de WSL verificada y eliminada.
- Excluye: cambios en producción (CT618/619/620/630), envío de nuevas invitaciones durante la validación nocturna, y scraping o evasión de restricciones de LinkedIn.

## Arquitectura aplicada

1. **Refresco en host CT637** (`hybrid_discovery.py --refresh`, systemd timer `lss-hybrid-discovery.timer` cada 6 h): los contenedores Docker de QA están aislados de Internet por diseño, por lo que la llamada saliente se realiza desde el host (igual que el refresco histórico de Wikidata).
2. **Consultas dinámicas de Knowledge Base** (`linkedin_queries_kb`): amplían roles (`socio`, `socia`, `fundadora`, `director`) y sectores (`abogados`, `marketing`) para reflejar los ICP reales.
3. **Google Places + Brave Search**: Places aporta empresas locales operativas de Barcelona y sus dominios oficiales; Brave localiza perfiles públicos `/in/` y confirma nombre, cargo y empresa en fuentes corporativas públicas.
4. **CRM QA (`POST /service/hybrid-discover/{pack}`)**: el workflow `Lss3Packs416v1` consume la caché validada, aplica exclusiones GDPR y deduplicación por `canonical_url`, importa con `service:hybrid416` y crea la plantilla A/B/C preaprobada (`AWAITING_MANUAL_ACTION`).

## Controles de coste y cuota

- Brave Search Free: 2.000 consultas/mes incluidas; tope local conservador de 12 consultas/día y caché de 24 h.
- Google Places: 1 llamada por pack por refresco (máx. 3/día, caché de 24 h en QA; Place IDs reutilizables).
- Tope de 3 profesionales nuevos/día en QA y límite global comercial intacto (10 invitaciones/día, 50/semana L–V Europe/Madrid).
- Coste marginal observado en el piloto: **0,00 €** (dentro de la capa gratuita de Brave y del crédito/cuota gratuita de Google Places).
- Proyección para 50 profesionales/semana (~200–220/mes): ~125–250 consultas Brave/semana (~540–1.080/mes) y ~60 llamadas Places/mes → **0,00 €/mes** dentro de la capa gratuita de Brave (en caso hipotético de exceder la capa gratuita, tarifa estándar de $5/1.000 consultas ≈ 2,70 €/mes). Coste por profesional cualificado: **0,00 € marginal**.

## Piloto real en CT637 QA (15/12/2026 Europe/Madrid)

- **GUARDIAN:** Elisa Giménez Olavarriaga — Rumbo180 — `https://www.linkedin.com/in/elisagimenez` — plantilla C preaprobada.
- **MOTOR:** Joan Miquel — `https://www.linkedin.com/in/marqueting` — plantilla B preaprobada.
- **FORTALEZA:** Xavier Ramoneda Lacambra — Director en BARCELONA LOGISTICS OFICIAL — `https://www.linkedin.com/in/xavier-ramoneda-lacambra-7266ba5a` — plantilla B preaprobada.
- Los 3 leads están en `AWAITING_MANUAL_ACTION` con score preliminar 80, sin investigación post-aceptación ni envíos. Marisa Almazor, Yago D. y Carlos Gallardo Piqué permanecen intactos (3/10 diario, 3/50 semanal).

## Criterios de aceptación y pruebas

- [x] Brave configurada de forma segura en CT637 QA y copia temporal eliminada.
- [x] 3 nuevos profesionales reales (1 por pack) importados desde caché Brave/Places vía el contrato del workflow.
- [x] Deduplicación y tope diario verificados (`DAILY_DISCOVERY_CAP` al reintentar).
- [x] 14 pruebas unitarias locales (`test_hybrid_discovery.py`, `test_workflow.py`, `test_attended_send.py`).
- [x] Revisión independiente Codex ronda inicial (`2043a653`): CHANGES_REQUESTED con 3 HIGH y 5 MEDIUM.
- [x] Correcciones `review-01`: método POST explícito, bloqueo `pg_advisory_xact_lock` para el tope diario, verificación estricta de identidad en 2ª consulta, validación de caché (48 h, pack y query) con escritura atómica, nodo condicional `Pilot Slot Occupied?`, rollback del timer, `flock` en ledger y rechazo de redirecciones/URLs no estrictas.
- [x] Consultas dinámicas Brave + Places derivadas de Knowledge Base (roles, sectores e ICP) con rotación e historial `query-history.json`.
- [x] Reserva automática de candidatos cualificados: objetivo 100, reposición <50 y expansión a ubicaciones autorizadas de Cataluña <20, respetando el tope diario configurable (`LSS_HYBRID_DAILY_DISCOVERY_CAP`) y separado de los límites de conexión (10/día, 50/semana).
- [x] Scoring comercial existente (`_calculate_lead_score`, mínimo 50) sin puntuación fija 80; descubrimiento independiente de invitaciones pendientes o cupo agotado.
- [ ] Veredicto final Codex y fusión autorizada.
