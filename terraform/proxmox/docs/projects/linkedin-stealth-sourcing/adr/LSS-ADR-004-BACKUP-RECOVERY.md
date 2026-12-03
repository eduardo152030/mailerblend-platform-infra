# LSS-ADR-004 — Backup, Recovery and Retention

- **Status:** APPROVED objectives; storage/schedule implementation pending.
- **Decision date:** 2026-12-03.
- **Product Owner approval:** PO-DECISION-04, issue #193.

## Context

No scheduled PVE jobs cover CT618/619/620. CRM has partial recovery material;
n8n and worker recovery are not accepted. A backup without protected secrets,
consistency and timed restoration cannot prove recoverability.

## Decision

RPO is 24 hours, RTO 4 hours, retention 30 days, with at least daily protected
backups for required persistent state. Acceptance requires monitored backup
success/failure, off-host protected copies and a timed isolated restoration that
meets both RPO and RTO. Production schedules are not configured by this ADR.

| Scope | Required treatment | Responsible component |
|---|---|---|
| CT618 PostgreSQL | Consistent logical/physical backup, verification and isolated restore | Versioned PostgreSQL backup runner |
| CRM application configuration | Versioned non-secret config plus protected secret references | CT618 release/backup runner |
| CT619 workflow DB/definitions | Consistent DB backup and sanitized Git definitions for review | CT619 backup runner |
| n8n credentials/encryption key | Recover credentials only with protected encryption-key recovery; separate secret mechanism, never Git | Approved secret store + CT619 recovery |
| Persistent application volumes | Include required durable volumes; exclude caches/rebuildable artifacts | Per-service inventory/runner |
| CT620 worker configuration | Enrichment config/IaC; protected API credentials via secret mechanism | CT620 release/backup runner |
| Browser sessions/temp evidence | Exclude by default; minimize/delete under privacy policy, no unnecessary retention | CT620 privacy lifecycle |
| IaC and operational docs | Git plus protected independent repository copy; release-to-commit mapping | Repository/release process |

Storage must be an approved access-controlled encrypted off-host location; the
concrete existing destination remains an implementation selection. Encryption
keys and n8n secrets require separate protected recovery and access tests.

## Alternatives considered

- **PVE snapshot only:** insufficient alone for application consistency and granular validation.
- **Git-only recovery:** insufficient for databases/secrets and prohibited for credentials.
- **Include browser sessions in every backup:** rejected as unnecessary sensitive retention.

## Consequences

Backup jobs, monitoring, capacity measurement and restoration runbooks must be
coordinated across three CTs. Raw allocated rootfs totals 70G; a deliberately
conservative uncompressed 30-full-copy ceiling is 2.1TB, **not a measured forecast**.
Implementation must measure actual DB/volume change rates and size full/incremental,
WAL, encryption overhead and 30 restore points before selecting capacity.

## Security and privacy implications

Encrypt in transit/at rest, least-privilege access, immutable/retention-protected
copies where supported, redacted logs and audited restores. Secret recovery is
tested without revealing values. Restores must not resurrect deleted/suppressed data.

## Affected GitHub issues

  #193, #194, #215, #233 and #234; QA validation also uses #232.

## Implementation requirements

- Inventory data/volume/config owners and measure actual capacity/change rates.
- Build consistent daily jobs with 30-day retention and protected off-host copies.
- Monitor age, success, integrity and capacity; alert before RPO breach.
- Document dependency-ordered restore, secret recovery, consistency and rollback.
- Run timed isolated restore including application health and synthetic business checks.

## Acceptance criteria

- [ ] Restore point age is ≤24h and restore-to-validated-service time is ≤4h in evidence.
- [ ] Thirty-day retention and failure/age/capacity alerts are tested.
- [ ] CRM, n8n definitions/credentials and enrichment config recover without exposed secrets.
- [ ] Sessions/temp evidence are not unnecessarily retained.
- [ ] Capacity estimate uses measured data and supports 30 restore points.
- [ ] Production scheduling requires separate authorization; this ADR alone changes nothing live.
