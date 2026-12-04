BEGIN;
ALTER TABLE webform_attribution_attempts
    ALTER COLUMN capability_digest DROP NOT NULL,
    ADD COLUMN IF NOT EXISTS capability_closed_at timestamptz,
    ADD COLUMN IF NOT EXISTS commercial_fingerprint text;
CREATE INDEX IF NOT EXISTS webform_attribution_open_capability
    ON webform_attribution_attempts(expires_at) WHERE capability_digest IS NOT NULL;
ALTER TABLE webform_attribution
    ADD COLUMN IF NOT EXISTS evidence_deadlines jsonb NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(evidence_deadlines) = 'object');
ALTER TABLE webform_original_identity
    ADD COLUMN IF NOT EXISTS key_version text NOT NULL DEFAULT 'v1';
COMMIT;
