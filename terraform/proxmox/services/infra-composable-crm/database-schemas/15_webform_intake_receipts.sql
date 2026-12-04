BEGIN;

CREATE TABLE IF NOT EXISTS webform_intake_receipts (
    submission_id uuid PRIMARY KEY,
    fingerprint text NOT NULL CHECK (length(fingerprint) = 64),
    response jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

COMMIT;
