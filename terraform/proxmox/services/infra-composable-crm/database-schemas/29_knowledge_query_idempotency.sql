-- LSS Wave 3 #202: authenticated KB generation/reservation replay evidence.
BEGIN;
CREATE TABLE IF NOT EXISTS linkedin_query_mutation_requests (
    actor_id uuid NOT NULL,
    idempotency_key text NOT NULL CHECK (char_length(idempotency_key) BETWEEN 8 AND 128),
    operation text NOT NULL CHECK (operation IN ('reserve', 'generate')),
    request_digest text NOT NULL CHECK (request_digest ~ '^[0-9a-f]{64}$'),
    response jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT NOW(),
    PRIMARY KEY (actor_id, idempotency_key)
);
COMMIT;
