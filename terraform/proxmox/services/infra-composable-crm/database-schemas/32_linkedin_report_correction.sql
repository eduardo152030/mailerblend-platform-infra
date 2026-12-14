BEGIN;

-- Allow re-reporting an attended send after a false USER_REPORTED_SENT was
-- superseded by a CORRECTION event, while still preventing concurrent duplicates.
DROP INDEX IF EXISTS linkedin_one_reported_send_per_approval;

CREATE OR REPLACE FUNCTION linkedin_enforce_single_active_report()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF NEW.event_type = 'USER_REPORTED_SENT' AND NEW.approval_id IS NOT NULL THEN
        PERFORM 1 FROM linkedin_approvals WHERE id = NEW.approval_id FOR UPDATE;
        IF EXISTS (
            SELECT 1 FROM linkedin_action_events e
            WHERE e.approval_id = NEW.approval_id
              AND e.event_type = 'USER_REPORTED_SENT'
              AND NOT EXISTS (SELECT 1 FROM linkedin_action_events c WHERE c.supersedes_event_id = e.id)
        ) THEN
            RAISE EXCEPTION 'An active USER_REPORTED_SENT already exists for approval %', NEW.approval_id
                USING ERRCODE = '23505';
        END IF;
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER IF EXISTS linkedin_single_active_report ON linkedin_action_events;
CREATE TRIGGER linkedin_single_active_report
BEFORE INSERT ON linkedin_action_events
FOR EACH ROW EXECUTE FUNCTION linkedin_enforce_single_active_report();

COMMIT;
