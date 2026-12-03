-- Rollback for an isolated Wave 1 migration rehearsal.
BEGIN;

-- Full rollback is safe only before any new application activity. After writes,
-- use forward recovery; never discard legitimate ledger/lifecycle history.
DO $$
BEGIN
    IF (to_regclass('linkedin_action_events') IS NOT NULL
        AND EXISTS (SELECT 1 FROM linkedin_action_events))
       OR (to_regclass('linkedin_lead_lifecycle') IS NOT NULL
        AND EXISTS (SELECT 1 FROM linkedin_lead_lifecycle WHERE version > 1
                    OR manual_action_status <> 'NOT_READY'
                    OR relationship_status <> 'NONE'
                    OR qualification_status <> 'UNQUALIFIED'
                    OR meeting_status <> 'NONE'
                    OR opportunity_status <> 'NONE')) THEN
        RAISE EXCEPTION 'Rollback blocked after post-migration activity; use forward recovery';
    END IF;
END $$;

UPDATE linkedin_attempts a
SET attempt_type = r.original_attempt_type,
    result = r.original_result,
    metadata = r.original_metadata,
    attempted_at = r.original_attempted_at
FROM linkedin_import_attempt_reconciliations r
WHERE a.id = r.attempt_id;

DROP TABLE IF EXISTS linkedin_action_events;
DROP FUNCTION IF EXISTS prevent_linkedin_action_event_mutation();
DROP TABLE IF EXISTS linkedin_lead_lifecycle;
DROP TABLE IF EXISTS linkedin_import_attempt_reconciliations;
DROP FUNCTION IF EXISTS prevent_linkedin_reconciliation_mutation();

ALTER TABLE linkedin_approvals DROP COLUMN IF EXISTS approved_by_uuid;
ALTER TABLE linkedin_approvals DROP COLUMN IF EXISTS final_digest;
ALTER TABLE linkedin_approvals DROP COLUMN IF EXISTS draft_digest;
ALTER TABLE linkedin_approvals DROP COLUMN IF EXISTS draft_version;
ALTER TABLE linkedin_approvals DROP COLUMN IF EXISTS action_state;
ALTER TABLE linkedin_approvals DROP COLUMN IF EXISTS action_type;

COMMIT;
