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
