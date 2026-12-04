# LSS-ADR-005 — Isolated QA and Controlled Production Release

- **Status:** APPROVED strategy; environment qualification and release pending.
- **Decision date:** 2026-12-03.
- **Product Owner approval:** PO-DECISION-05, issue #234.

## Context

Production readiness requires isolated QA, synthetic E2E, independent review,
PO acceptance and separately authorized deployment. CT637 already runs Sistenovo
QA with PostgreSQL, GoTrue, CRMAPI/UI, workers, Mailpit and private ingress.
Live inspection: unprivileged, 3 CPU, 3072 MiB, 15G disk, 8.9G free. This makes it
a candidate, not automatic LSS approval.

## Decision

Use isolated QA or an equivalent isolated environment only after validating LSS
project boundaries, capacity, network/egress denial, separate credentials and
rebuildability. CT637 reuse is conditional. No production customer data unless
separately authorized/protected; default to synthetic leads, mocked external
integrations and no real LinkedIn invitations/messages.

Release requires versioned reproducible application/workflow artifacts, passing
acceptance matrix, demonstrated backup RPO/RTO, rollback, independent technical
review, explicit PO acceptance, separate deployment authorization and post-deploy
verification. This decision does not deploy or provision anything.

## Alternatives considered

- **Test against production:** rejected due mutation, privacy and external-action risk.
- **Assume CT637 is ready:** rejected until LSS isolation/capacity/project validation.
- **Provision a new CT immediately:** rejected as premature and outside authorization.

## Consequences

Existing CT637 fixtures, synthetic users, private TLS and Mailpit can be reused
after a gap assessment. Additional LSS workloads may exceed current capacity;
measure before reuse. QA must fail closed on production DNS/API destinations and
unexpected egress. PO merge approval remains separate from deployment approval.

## Security and privacy implications

Use separate synthetic secrets and identities, no production session/cookies,
least-privilege network policy and artifact provenance. Logs/artifacts exclude
lead content and secrets. Mock Cal.com/LinkedIn/provider calls strictly; manual
outreach remains outside automated tests.

## Affected GitHub issues

  #193, #213, #223, #228, #229, #232, #234, #235 and **#240** (CT637/alternative
qualification). Existing Sistenovo QA plans #109/#121/#130 are references, not proof of LSS acceptance.

## Implementation requirements

- Assess CT637 service isolation, resource headroom, secrets, network policy and fixture rebuild.
- Add versioned LSS fixtures/mocks and deny production endpoints/egress by default.
- Make test setup, execution and artifacts reproducible from exact revisions.
- Map acceptance gates to current-run evidence and independent review.
- Rehearse restore/rollback and define post-deployment verification/halt conditions.

## Acceptance criteria

- [ ] QA cannot reach production APIs/providers or use production credentials.
- [ ] Synthetic three-pack/manual-outreach/Cal.com/opportunity journeys pass reproducibly.
- [ ] CT637 capacity/isolation is evidenced or an alternative is separately approved.
- [ ] Backup RPO 24h/RTO 4h and rollback are demonstrated.
- [ ] Independent review and explicit PO acceptance precede deployment authorization.
- [ ] Post-deployment checks and rollback/halt criteria are documented and executed after any authorized release.
