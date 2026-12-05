# LSS-ADR-002 — Commercial Packs and Explainable Qualification

- **Status:** APPROVED at principle level; detailed offering/weights require evidence and PO completion.
- **Decision date:** 2026-12-03.
- **Product Owner approval:** PO-DECISION-02, issue #225.

## Context

GUARDIAN, MOTOR and FORTALEZA are retained. Their only detailed repository source
is `11_linkedin_populate_knowledge_base.sql`, explicitly historical Nucleotecnológico.
It includes service scope, ICP thresholds, pains, prices and claims; those details
are not automatically current Sistenovo offerings. Existing fixed scores 50/60/70
and review-count classification are verified placeholders.

## Decision

Retain the three stable pack codes under Sistenovo configuration. Qualification
must be deterministic for a given evidence/configuration version, explainable,
configurable and based on actual authorized evidence. Missing evidence is unknown,
not fabricated and not silently negative. Historical prices, SLAs, guarantees,
service inclusions and ICP thresholds remain unapproved until explicitly ratified.

Research is persisted before classification: normalize/import first, then enrich
through recoverable jobs, then classify and score with evidence references and
configuration versions. Ambiguous cases require review rather than defaulting to
GUARDIAN. Human overrides record actor, reason and timestamp.

## Alternatives considered

- **Keep fixed pack base scores:** rejected; no meaningful qualification.
- **Infer pack from review count:** rejected; insufficient evidence and false defaults.
- **Delete/rename packs:** rejected by PO-DECISION-02.
- **Treat all historical details as current:** rejected; unsupported commercial claims.

## Consequences

Current pack propositions can guide research hypotheses but not unreviewed claims.
Classification and scoring become versioned backend services with golden tests.
Existing scores require a dry-run report and reclassification review, not an
automatic destructive rewrite. Detailed current commercial requirements are
consolidated in `PRODUCT-REQUIREMENTS.md`.

## Reconciliación por pack — #225

Referencia obligatoria:
[`sistenovo-identity-inventory-v1`](../SISTENOVO-IDENTITY-INVENTORY.md) y la frontera
histórica de [PRODUCT-REQUIREMENTS.md](../PRODUCT-REQUIREMENTS.md). El estado de los
tres perfiles es `NEEDS_PO`; no existe una versión comercial efectiva y el valor
técnico es `configuration_version=UNASSIGNED`. Las proposiciones siguientes guían
investigación autorizada, no mensajes comerciales aprobados.

| Pack | Hipótesis de research y roles | Señales / disqualifiers para revisar | Research y mensaje permitidos | Conversión |
|---|---|---|---|---|
| **GUARDIAN** | Operación IT proactiva, onboarding y continuidad para pequeñas organizaciones sin IT interno; owner/CEO/director | Disrupciones, onboarding caótico, updates/assets inciertos; soporte puntual, compra solo por precio o ausencia de owner | Proponer BASIC→MEDIUM solo con fit; pregunta de continuidad/onboarding sin SLA/precio/resultado prometido | Research → hipótesis revisada → contacto manual → reply reportado → discovery → reunión → oportunidad acotada |
| **MOTOR** | Integración de herramientas, procesos repetitivos y crecimiento sin liderazgo técnico; founder/CEO/COO/process owner | Datos copiados, información fragmentada, CRM lento, herramientas desconectadas; scripting puntual, sin process owner o scope incompatible | Proponer MEDIUM; DEEP solo con evidencia proporcional; pregunta sobre fricción verificada sin asumir acceso al stack | Research → hipótesis de proceso → contacto manual → reply reportado → cualificación de proceso → reunión → oportunidad de integración |
| **FORTALEZA** | Continuidad, seguridad, escalabilidad y liderazgo para operaciones IT críticas; CEO/COO/director/CTO accountable | Coste de interrupción, riesgo de continuidad/seguridad, escala y key-person dependency; sin criticality/ownership o expectativas incompatibles | Proponer DEEP solo si autorizado/proporcional; nunca probing; pregunta de riesgo sin miedo, garantías, SLA o incidentes inferidos | Research → hipótesis de riesgo → contacto manual → reply reportado → impacto de negocio → reunión → oportunidad de riesgo |

### Servicios, pesos y parámetros pendientes

Para **cada** pack, los servicios incluidos/excluidos, ICP/industrias/geografías,
umbrales de tamaño/revenue, roles definitivos, señales, fuentes, disqualifiers,
research depth, pesos, claims y etapas comerciales requieren aceptación PO. Los
pesos históricos de `PRODUCT-REQUIREMENTS.md` son propuestas no activas. Precios,
SLAs, garantías y compromisos siguen no aprobados. #197/#198 no pueden activar
scoring/clasificación hasta que #239 versione la configuración y esos campos se
resuelvan o queden explícitamente deshabilitados.

### Trazabilidad de consumidores

- #197/#198: deben citar ADR-002, su commit revisado y la versión efectiva #239.
- #219: conserva pack, query, evidencia y versión; no recupera identidad histórica.
- #226: templates usan solo claims aprobados y contenido revisable por humanos.
- #227: usa el journey manual; aprobar un draft no implica contacto ni entrega.

Rollback de una futura configuración: conservar el seed histórico, desactivar la
nueva versión y volver a la versión efectiva anterior. No se reescriben scores,
clasificaciones ni registros históricos durante esta reconciliación documental.

## Security and privacy implications

Only authorized evidence sources are permitted. Store evidence provenance/freshness,
not unnecessary profile/page content. Configuration mutations are audited. No
LinkedIn browser collection is implied by a scoring input.

## Affected GitHub issues

  #190, #197, #198, #199, #202, #209, #219, #225, #226, #227 and #239.

## Implementation requirements

- Version pack proposition, ICP, signals, disqualifiers, weights and messages.
- Record evidence source, observed timestamp, confidence and missing/unknown fields.
- Use per-pack configurable weights and explicit disqualification/review rules.
- Recalculate deterministically; preserve score/classification history.
- Prohibit client-supplied authoritative scores and arbitrary pack changes.
- Obtain PO approval before exposing historical claims as current messaging.

## Acceptance criteria

- [ ] Every score/classification shows evidence, weights and configuration version.
- [ ] Same inputs/version produce the same result; different evidence can differentiate scores.
- [ ] Missing reviews never imply GUARDIAN; ambiguous profiles enter review.
- [ ] Historical prices/guarantees/SLAs are not emitted as approved current content.
- [ ] Golden tests cover all packs, missing/stale evidence and overrides.
- [ ] Unresolved current requirements are presented to the PO rather than invented.

## Seguimiento específico #225

- [x] Proposiciones, ICP, roles, pains, señales y disqualifiers reconciliados por pack.
- [x] Research depth, evidencia, propuesta de pesos, mensaje y journey tienen disposición explícita.
- [x] Gaps actuales consolidados para PO sin convertir historia en oferta Sistenovo.
- [x] Precios, garantías, SLAs y thresholds históricos permanecen no aprobados.
- [ ] Revisión PO/técnica del commit exacto.
- [ ] #197/#198/#219/#226 referencian una versión aprobada de #239 al implementarse.
