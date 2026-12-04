BEGIN;

-- Reserve in the same database and advisory-lock namespace as final receipts.
CREATE TABLE IF NOT EXISTS webform_attribution_attempts (
    submission_id uuid PRIMARY KEY,
    source_scope text NOT NULL,
    capability_digest bytea NOT NULL UNIQUE CHECK (octet_length(capability_digest) = 32),
    expires_at timestamptz NOT NULL,
    input_digest text CHECK (input_digest ~ '^[0-9a-f]{64}$'),
    commercial_digest text CHECK (commercial_digest ~ '^[0-9a-f]{64}$'),
    payload_digest text CHECK (payload_digest ~ '^[0-9a-f]{64}$'),
    crm_fingerprint text CHECK (crm_fingerprint ~ '^[0-9a-f]{64}$'),
    claim_digest bytea CHECK (octet_length(claim_digest) = 32),
    claim_expires_at timestamptz,
    attributed boolean NOT NULL DEFAULT false,
    rejected_at timestamptz,
    CHECK ((claim_digest IS NULL) = (claim_expires_at IS NULL))
);
CREATE INDEX IF NOT EXISTS webform_attribution_attempt_expiry ON webform_attribution_attempts (expires_at);

CREATE TABLE IF NOT EXISTS webform_ads_evidence (
    submission_id uuid NOT NULL REFERENCES webform_attribution_attempts(submission_id) ON DELETE CASCADE,
    provider text NOT NULL CHECK (provider IN ('google','microsoft','meta','linkedin','tiktok')),
    purpose text NOT NULL CHECK (purpose IN ('ads_attribution','ads_user_data')),
    state text NOT NULL CHECK (state IN ('VERIFIED','SNAPSHOT_VALIDATED','NOT_VERIFIABLE','DENIED','REVOKED','EXPIRED','SUPPRESSED')),
    policy_version text NOT NULL,
    evidence_ref text NOT NULL,
    authority text NOT NULL,
    verified_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    PRIMARY KEY (submission_id, provider, purpose),
    CHECK (expires_at > verified_at)
);

CREATE TABLE IF NOT EXISTS webform_attribution (
    formulario_id uuid PRIMARY KEY REFERENCES formulario_web(id) ON DELETE CASCADE,
    submission_id uuid NOT NULL UNIQUE REFERENCES webform_attribution_attempts(submission_id),
    schema_version smallint NOT NULL DEFAULT 1 CHECK (schema_version = 1),
    snapshot jsonb NOT NULL CHECK (jsonb_typeof(snapshot) = 'object'),
    retention_days jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(retention_days) = 'object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    next_expiry_at timestamptz NOT NULL,
    redacted_at timestamptz
);
CREATE INDEX IF NOT EXISTS webform_attribution_due ON webform_attribution(next_expiry_at);

CREATE TABLE IF NOT EXISTS webform_original_identity (
    formulario_id uuid PRIMARY KEY REFERENCES webform_attribution(formulario_id) ON DELETE CASCADE,
    encrypted_email bytea NOT NULL,
    expires_at timestamptz NOT NULL
);
CREATE INDEX IF NOT EXISTS webform_original_identity_due ON webform_original_identity(expires_at);

-- No advertising values. Replay this externalized tombstone ledger before traffic after a restore.
CREATE TABLE IF NOT EXISTS webform_ads_suppression (
    submission_id uuid PRIMARY KEY,
    suppressed_at timestamptz NOT NULL
);

REVOKE ALL ON webform_attribution_attempts, webform_ads_evidence, webform_attribution,
    webform_original_identity, webform_ads_suppression FROM PUBLIC;
COMMIT;
