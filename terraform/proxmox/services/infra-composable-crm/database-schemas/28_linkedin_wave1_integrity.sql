-- LSS Wave 1 (#195/#196/#200/#201/#203)
-- Isolated migration only; production requires separate authorization and backup.
BEGIN;

CREATE TABLE IF NOT EXISTS linkedin_import_attempt_reconciliations (
    attempt_id uuid PRIMARY KEY REFERENCES linkedin_attempts(id) ON DELETE RESTRICT,
    linkedin_lead_id uuid NOT NULL REFERENCES linkedin_leads(id) ON DELETE RESTRICT,
    original_attempt_type varchar(50) NOT NULL,
    original_result varchar(50) NOT NULL,
    original_metadata jsonb NOT NULL,
    original_attempted_at timestamptz NOT NULL,
    reason text NOT NULL,
    reconciled_at timestamptz NOT NULL DEFAULT NOW()
);

-- Only the legacy import signature is eligible. A lead or generic INVITE is not evidence.
WITH candidates AS (
    SELECT a.id, a.linkedin_lead_id, a.attempt_type, a.result, a.metadata, a.attempted_at
    FROM linkedin_attempts a
    JOIN linkedin_leads l ON l.id = a.linkedin_lead_id
    WHERE a.attempt_type = 'INVITE' AND a.result = 'COMPLETED'
      AND l.status = 'NEW' AND l.invite_sent_at IS NULL
      AND jsonb_typeof(a.metadata) = 'object'
      AND a.metadata ? 'initial_score' AND a.metadata ? 'auto_classified'
      AND COALESCE(a.metadata->>'imported_by', 'api') = 'api'
      AND NOT EXISTS (
          SELECT 1 FROM jsonb_object_keys(a.metadata) AS key
          WHERE key NOT IN ('imported_by', 'auto_classified', 'initial_score')
      )
      AND COALESCE(a.metadata->>'legacy_import_reconciled', 'false') <> 'true'
      AND NOT EXISTS (SELECT 1 FROM linkedin_import_attempt_reconciliations r WHERE r.attempt_id = a.id)
), preserved AS (
    INSERT INTO linkedin_import_attempt_reconciliations (
        attempt_id, linkedin_lead_id, original_attempt_type, original_result,
        original_metadata, original_attempted_at, reason
    )
    SELECT id, linkedin_lead_id, attempt_type, result, metadata, attempted_at,
           'Legacy import signature only; no timestamp/provider proof; historical outreach remains UNVERIFIED'
    FROM candidates ON CONFLICT (attempt_id) DO NOTHING RETURNING attempt_id
)
UPDATE linkedin_attempts a
SET attempt_type = 'RESEARCH', result = 'COMPLETED',
    metadata = a.metadata || jsonb_build_object(
        'legacy_import_reconciled', true,
        'reclassified_from', 'INVITE/COMPLETED',
        'evidence_source', 'SYSTEM_MIGRATION',
        'verification_status', 'UNVERIFIED',
        'reconciliation_confidence', 'LEGACY_IMPORT_SIGNATURE_ONLY')
FROM preserved p WHERE a.id = p.attempt_id;

ALTER TABLE linkedin_approvals ADD COLUMN IF NOT EXISTS action_type varchar(20) NOT NULL DEFAULT 'INVITE';
ALTER TABLE linkedin_approvals ADD COLUMN IF NOT EXISTS action_state varchar(40) NOT NULL DEFAULT 'PENDING_REVIEW';
ALTER TABLE linkedin_approvals ADD COLUMN IF NOT EXISTS draft_version integer NOT NULL DEFAULT 1;
ALTER TABLE linkedin_approvals ADD COLUMN IF NOT EXISTS draft_digest text;
ALTER TABLE linkedin_approvals ADD COLUMN IF NOT EXISTS final_digest text;
ALTER TABLE linkedin_approvals ADD COLUMN IF NOT EXISTS approved_by_uuid uuid;

UPDATE linkedin_approvals
SET draft_digest = encode(sha256(convert_to(draft_message, 'UTF8')), 'hex'),
    final_digest = CASE WHEN final_message IS NULL THEN final_digest
                        ELSE encode(sha256(convert_to(final_message, 'UTF8')), 'hex') END,
    action_state = CASE WHEN approved IS TRUE THEN 'AWAITING_MANUAL_ACTION'
                        WHEN approved IS FALSE THEN 'REJECTED' ELSE 'PENDING_REVIEW' END
WHERE draft_digest IS NULL OR final_digest IS NULL AND final_message IS NOT NULL;
ALTER TABLE linkedin_approvals ALTER COLUMN draft_digest SET NOT NULL;

CREATE OR REPLACE FUNCTION prevent_linkedin_reconciliation_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'import reconciliation evidence is append-only';
END $$;
DROP TRIGGER IF EXISTS linkedin_reconciliation_append_only ON linkedin_import_attempt_reconciliations;
CREATE TRIGGER linkedin_reconciliation_append_only
BEFORE UPDATE OR DELETE ON linkedin_import_attempt_reconciliations
FOR EACH ROW EXECUTE FUNCTION prevent_linkedin_reconciliation_mutation();

CREATE TABLE IF NOT EXISTS linkedin_lead_lifecycle (
    linkedin_lead_id uuid PRIMARY KEY REFERENCES linkedin_leads(id) ON DELETE CASCADE,
    research_status varchar(30) NOT NULL DEFAULT 'RESEARCH_REQUIRED',
    manual_action_status varchar(40) NOT NULL DEFAULT 'NOT_READY',
    relationship_status varchar(30) NOT NULL DEFAULT 'NONE',
    qualification_status varchar(30) NOT NULL DEFAULT 'UNQUALIFIED',
    meeting_status varchar(30) NOT NULL DEFAULT 'NONE',
    opportunity_status varchar(30) NOT NULL DEFAULT 'NONE',
    version integer NOT NULL DEFAULT 1,
    updated_at timestamptz NOT NULL DEFAULT NOW()
);

INSERT INTO linkedin_lead_lifecycle (linkedin_lead_id, research_status, relationship_status, qualification_status, opportunity_status)
SELECT id, CASE WHEN status = 'NEW' THEN 'RESEARCH_REQUIRED' ELSE 'RESEARCHED' END,
       CASE WHEN status IN ('ACCEPTED', 'CONVERTED') THEN 'ACCEPTED' ELSE 'NONE' END,
       CASE WHEN status = 'CONVERTED' THEN 'QUALIFIED' ELSE 'UNQUALIFIED' END,
       CASE WHEN status = 'CONVERTED' THEN 'CONVERTED' ELSE 'NONE' END
FROM linkedin_leads ON CONFLICT (linkedin_lead_id) DO NOTHING;

CREATE TABLE IF NOT EXISTS linkedin_action_events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    linkedin_lead_id uuid NOT NULL REFERENCES linkedin_leads(id) ON DELETE RESTRICT,
    approval_id uuid REFERENCES linkedin_approvals(id) ON DELETE RESTRICT,
    actor_id uuid NOT NULL,
    event_type varchar(40) NOT NULL,
    occurred_at timestamptz NOT NULL,
    recorded_at timestamptz NOT NULL DEFAULT NOW(),
    source varchar(30) NOT NULL,
    verification_status varchar(20) NOT NULL,
    correlation_id text NOT NULL,
    idempotency_key text NOT NULL,
    payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    supersedes_event_id uuid REFERENCES linkedin_action_events(id) ON DELETE RESTRICT,
    UNIQUE (actor_id, idempotency_key),
    CHECK (occurred_at <= recorded_at + INTERVAL '5 minutes'),
    CHECK ((source = 'AUTHORIZED_PROVIDER' AND verification_status = 'VERIFIED')
        OR (source <> 'AUTHORIZED_PROVIDER' AND verification_status <> 'VERIFIED'))
);
CREATE UNIQUE INDEX IF NOT EXISTS linkedin_one_reported_send_per_approval
ON linkedin_action_events (approval_id, event_type)
WHERE event_type = 'USER_REPORTED_SENT' AND approval_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS linkedin_action_events_lead_time
ON linkedin_action_events (linkedin_lead_id, occurred_at, id);

CREATE OR REPLACE FUNCTION prevent_linkedin_action_event_mutation()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'linkedin_action_events is append-only; insert a CORRECTION event';
END $$;
DROP TRIGGER IF EXISTS linkedin_action_events_append_only ON linkedin_action_events;
CREATE TRIGGER linkedin_action_events_append_only
BEFORE UPDATE OR DELETE ON linkedin_action_events
FOR EACH ROW EXECUTE FUNCTION prevent_linkedin_action_event_mutation();

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'linkedin_approvals_action_type_check') THEN
        ALTER TABLE linkedin_approvals ADD CONSTRAINT linkedin_approvals_action_type_check
        CHECK (action_type IN ('INVITE', 'MESSAGE'));
        ALTER TABLE linkedin_approvals ADD CONSTRAINT linkedin_approvals_action_state_check
        CHECK (action_state IN ('PENDING_REVIEW', 'AWAITING_MANUAL_ACTION', 'REJECTED', 'SUPERSEDED'));
        ALTER TABLE linkedin_lead_lifecycle ADD CONSTRAINT linkedin_lifecycle_research_check
        CHECK (research_status IN ('RESEARCH_REQUIRED', 'RESEARCHING', 'RESEARCHED', 'RESEARCH_FAILED'));
        ALTER TABLE linkedin_lead_lifecycle ADD CONSTRAINT linkedin_lifecycle_manual_check
        CHECK (manual_action_status IN ('NOT_READY', 'AWAITING_MANUAL_ACTION', 'USER_REPORTED_SENT', 'EXTERNALLY_VERIFIED_SENT'));
        ALTER TABLE linkedin_lead_lifecycle ADD CONSTRAINT linkedin_lifecycle_relationship_check
        CHECK (relationship_status IN ('NONE', 'ACCEPTED', 'REPLIED'));
        ALTER TABLE linkedin_lead_lifecycle ADD CONSTRAINT linkedin_lifecycle_qualification_check
        CHECK (qualification_status IN ('UNQUALIFIED', 'QUALIFIED', 'DISQUALIFIED'));
        ALTER TABLE linkedin_lead_lifecycle ADD CONSTRAINT linkedin_lifecycle_meeting_check
        CHECK (meeting_status IN ('NONE', 'BOOKED', 'CANCELLED'));
        ALTER TABLE linkedin_lead_lifecycle ADD CONSTRAINT linkedin_lifecycle_opportunity_check
        CHECK (opportunity_status IN ('NONE', 'CONVERTED', 'CLOSED'));
        ALTER TABLE linkedin_action_events ADD CONSTRAINT linkedin_action_event_type_check
        CHECK (event_type IN ('PROPOSED', 'APPROVED', 'REJECTED', 'AWAITING_MANUAL_ACTION',
            'USER_REPORTED_SENT', 'EXTERNALLY_VERIFIED_SENT', 'ACCEPTED', 'REPLIED',
            'QUALIFIED', 'DISQUALIFIED', 'MEETING_BOOKED', 'CONVERTED', 'CLOSED', 'CORRECTION'));
        ALTER TABLE linkedin_action_events ADD CONSTRAINT linkedin_action_event_source_check
        CHECK (source IN ('AI', 'HUMAN', 'USER_REPORTED', 'AUTHORIZED_PROVIDER', 'SYSTEM_MIGRATION'));
        ALTER TABLE linkedin_action_events ADD CONSTRAINT linkedin_action_event_verification_check
        CHECK (verification_status IN ('UNVERIFIED', 'VERIFIED', 'NOT_APPLICABLE'));
    END IF;
END $$;

COMMIT;
