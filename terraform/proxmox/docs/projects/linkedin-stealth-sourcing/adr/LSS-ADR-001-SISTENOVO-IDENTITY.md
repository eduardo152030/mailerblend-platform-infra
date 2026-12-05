# LSS-ADR-001 — Sistenovo Commercial Identity and Historical Provenance

- **Status:** APPROVED at principle level; implementation pending.
- **Decision date:** 2026-12-03.
- **Product Owner approval:** PO-DECISION-01, issue #190.
- **Supersedes:** assumptions that historical Nucleotecnológico content is the active offering.

## Context

The active CRM is Sistenovo-branded, while the LinkedIn KB seed explicitly says
“Núcleo Tecnológico” and CRM constants retain `Nucleo_tecnologico`. Historical
leads, activities, templates and domains must remain attributable. The audit did
not find an approved current Sistenovo commercial catalog.

## Decision

Sistenovo is the only active commercial identity for new sourcing activity.
Historical Nucleotecnológico information is immutable provenance, not content to
be silently rewritten. New configuration must carry `commercial_identity`,
`configuration_version`, `valid_from`, source and approval metadata. Runtime
configuration is preferred over new hardcoded identities.

Every legacy domain, constant, template, KB item, business reference and data
migration must be inventoried and classified as active, historical, reusable
after review, or requiring migration. Existing customer/lead/activity identities
remain unchanged unless a separately reviewed migration explicitly applies.

## Alternatives considered

- **Global rename/migration:** rejected; destroys provenance and may misstate history.
- **Continue implicit mixed identities:** rejected; creates unapproved messaging.
- **Hardcode Sistenovo everywhere:** rejected; prevents governed versioning and reuse.

## Consequences

A versioned commercial configuration and migration inventory are required before
activating new templates or classification. Historical reports must be able to
show the identity/version in force at the event time. Current Sistenovo pack
claims remain unresolved until supplied and approved.

## Security and privacy implications

Configuration changes require authenticated editor/admin roles and audit events.
Secrets and private customer data never enter identity configuration exports.
Backups and QA must preserve provenance without copying production personal data.

## Affected GitHub issues

  #190, #192, #209, #225, #226, #227, #233 and **#239** (versioned commercial
configuration). Historical cleanup #31 remains independent.

## Implementation requirements

The source-reference disposition inventory is
[SISTENOVO-IDENTITY-INVENTORY.md](../SISTENOVO-IDENTITY-INVENTORY.md), document
`sistenovo-identity-inventory-v1`. Downstream #225/#239 implementations must cite
that document and its reviewed commit.

- Inventory active/historical domains, constants, templates, KB and data references.
- Add versioned validated configuration with Sistenovo defaults only for new activity.
- Preserve identity/version on imported leads, drafts and action/outcome events.
- Produce a dry-run migration report and explicit rollback for every proposed change.
- Keep historical reads compatible; no production migration is approved here.

## Acceptance criteria

- [ ] New synthetic activity resolves the approved Sistenovo configuration/version.
- [ ] Historical fixtures retain original identity and provenance after reads/restarts.
- [ ] No global search/replace or implicit customer/lead/activity rewrite occurs.
- [ ] Unauthorized callers cannot mutate commercial configuration.
- [ ] Migration/config changes are enumerated, reviewed and reversible.
- [ ] Missing current commercial details remain explicitly unresolved, not fabricated.
