-- Isolated exercise only. Null digests from cleanup cannot be recovered.
BEGIN;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM webform_attribution_attempts WHERE capability_digest IS NULL) THEN
        RAISE EXCEPTION 'Keep additive schema after closing any capability';
    END IF;
END $$;
ALTER TABLE webform_original_identity DROP COLUMN IF EXISTS key_version;
ALTER TABLE webform_attribution DROP COLUMN IF EXISTS evidence_deadlines;
DROP INDEX IF EXISTS webform_attribution_open_capability;
ALTER TABLE webform_attribution_attempts
    DROP COLUMN IF EXISTS capability_closed_at,
    DROP COLUMN IF EXISTS commercial_fingerprint,
    ALTER COLUMN capability_digest SET NOT NULL;
COMMIT;
