# LSS Wave 1 migration and reconciliation contract

**Migration:** `28_linkedin_wave1_integrity.sql`.
**Rollback:** `rollback/28_linkedin_wave1_integrity.sql`.
No production migration has been run. Historical production counts are not assumed current.

## Eligibility and evidence preservation

Only attempts matching all of these are legacy import artifacts:

- `INVITE/COMPLETED`, lead still NEW and no `invite_sent_at`;
- metadata contains both `initial_score` and `auto_classified` from ordinary import;
- not already reconciled and no previous preservation row.

The migration first inserts original type/result/metadata/timestamp into
`linkedin_import_attempt_reconciliations`, then reclassifies the visible attempt as
RESEARCH/COMPLETED with migration provenance. A lead alone never qualifies. Legitimate
invites with timestamps and unrelated attempts without the import signature remain intact.

## Forward, repeat, failure and rollback

The entire migration is one transaction. Any failure rolls back all changes. A second run
preserves no additional rows and leaves 67 synthetic reclassifications stable in the fixture.
Rollback restores original values from the preservation table before dropping Wave 1 objects;
reapplying after rollback produces the same 67 reconciliations. Production use requires a
fresh backup, current aggregate report, maintenance/consumer review and separate authorization.

## Isolated rehearsal command

```bash
cd services/infra-composable-crm/api
LSS_TEST_PG_BIN=/tmp/sistenovo-pg16/usr/lib/postgresql/16/bin \
PYTHONPATH=app /tmp/lss-wave1-venv/bin/python -m pytest -q tests/test_linkedin_wave1.py
```

The harness creates a random temporary directory, no TCP listener, a private socket and
synthetic data only; it terminates PostgreSQL afterward. Current-run pre/post evidence is
written to `/tmp/lss-wave1-test-artifacts/migration-reconciliation.json`.

Expected fixture evidence: before=67 candidates; after=67 preserved/reclassified;
legitimate=1, unrelated=1, ambiguous=1 and already-corrected=1 unchanged;
repeat=67; rollback restored=67; reapply=67.

## Independent review restrictions

Eligibility now requires an exact legacy metadata object shape: only `imported_by`
(optional/api), `auto_classified` and `initial_score`. Extra evidence keys, unknown
sources, non-object metadata and already-corrected rows remain untouched. Reclassified
history is explicitly UNVERIFIED/LEGACY_IMPORT_SIGNATURE_ONLY, not proof that outreach
never occurred.

Full rollback is allowed only before new application activity. Any ledger event or
non-default/versioned lifecycle row blocks rollback; use forward recovery thereafter.
The guard was tested with new approvals and preserves all activity. Injected failure
before COMMIT and unexpected missing schema both roll back without partial reclassification.
