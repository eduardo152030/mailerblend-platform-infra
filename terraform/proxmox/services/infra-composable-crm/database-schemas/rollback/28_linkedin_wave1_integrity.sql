-- Rollback for an isolated Wave 1 migration rehearsal.
BEGIN;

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
