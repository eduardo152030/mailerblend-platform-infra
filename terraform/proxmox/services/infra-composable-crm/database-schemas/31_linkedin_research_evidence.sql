BEGIN;

CREATE TABLE IF NOT EXISTS linkedin_research_requests (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    actor_identity varchar(160) NOT NULL,
    idempotency_key varchar(128) NOT NULL,
    request_hash varchar(64) NOT NULL,
    response jsonb NOT NULL DEFAULT '{}'::jsonb,
    status varchar(20) NOT NULL DEFAULT 'RUNNING',
    created_at timestamptz NOT NULL DEFAULT NOW(),
    completed_at timestamptz,
    UNIQUE(actor_identity, idempotency_key),
    CHECK (status IN ('RUNNING', 'COMPLETED'))
);

CREATE TABLE IF NOT EXISTS linkedin_research_evidence (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    linkedin_lead_id uuid NOT NULL REFERENCES linkedin_leads(id) ON DELETE RESTRICT,
    import_batch_id uuid REFERENCES linkedin_import_batches(id) ON DELETE RESTRICT,
    evidence_type varchar(30) NOT NULL DEFAULT 'PLACES',
    evidence_id varchar(160) NOT NULL,
    signal_hash varchar(64) NOT NULL,
    provider varchar(100),
    model varchar(100),
    prompt_version varchar(100),
    schema_version varchar(100),
    recommendation text,
    qualification_hypothesis varchar(100),
    verification_status varchar(30) NOT NULL DEFAULT 'HYPOTHESIS',
    execution_id varchar(128) NOT NULL,
    correlation_id varchar(128) NOT NULL,
    observed_at timestamptz NOT NULL,
    evidence_payload jsonb NOT NULL DEFAULT '{}'::jsonb,
    source_payload_hash varchar(64) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT NOW(),
    UNIQUE(linkedin_lead_id, evidence_id, execution_id),
    CHECK (verification_status = 'HYPOTHESIS'),
    CHECK (signal_hash ~ '^[a-f0-9]{16,64}$')
);

CREATE INDEX IF NOT EXISTS linkedin_research_evidence_lead_idx
    ON linkedin_research_evidence(linkedin_lead_id, created_at DESC);

GRANT SELECT, INSERT, UPDATE ON linkedin_research_requests TO lss_crm;
GRANT SELECT, INSERT ON linkedin_research_evidence TO lss_crm;
REVOKE UPDATE, DELETE ON linkedin_research_evidence FROM lss_crm;
REVOKE DELETE ON linkedin_research_requests FROM lss_crm;

COMMIT;
