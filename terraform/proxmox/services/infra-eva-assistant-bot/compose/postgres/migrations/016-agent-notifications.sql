-- #314: durable agent notification outbox. Additive; no existing-table changes.
CREATE SCHEMA IF NOT EXISTS agent_notifications;

CREATE TABLE IF NOT EXISTS agent_notifications.requests (
    notification_id TEXT PRIMARY KEY,
    agent_name TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    request_hash CHAR(64) NOT NULL,
    project_name TEXT NOT NULL,
    task_id TEXT,
    event_type TEXT NOT NULL,
    occurrence_key TEXT,
    status TEXT NOT NULL DEFAULT 'QUEUED' CHECK (status IN (
        'QUEUED','PROCESSING','RETRYING','DELIVERED','FAILED','DELIVERY_UNKNOWN'
    )),
    payload JSONB NOT NULL,
    redaction_count INTEGER NOT NULL DEFAULT 0,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    failure_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    leased_until TIMESTAMPTZ,
    lease_token TEXT,
    next_chunk_index INTEGER NOT NULL DEFAULT 0,
    message_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
    document_message_id TEXT,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    delivered_at TIMESTAMPTZ,
    content_purged_at TIMESTAMPTZ,
    UNIQUE (agent_name, idempotency_key)
);

CREATE INDEX IF NOT EXISTS agent_requests_queue_idx
    ON agent_notifications.requests (status, next_attempt_at, created_at);
CREATE INDEX IF NOT EXISTS agent_requests_agent_created_idx
    ON agent_notifications.requests (agent_name, created_at DESC);

ALTER TABLE agent_notifications.requests
    ADD COLUMN IF NOT EXISTS occurrence_key TEXT;

CREATE UNIQUE INDEX IF NOT EXISTS agent_requests_occurrence_unique_idx
    ON agent_notifications.requests (project_name, occurrence_key)
    WHERE occurrence_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS agent_notifications.attempts (
    id BIGSERIAL PRIMARY KEY,
    notification_id TEXT NOT NULL REFERENCES agent_notifications.requests(notification_id) ON DELETE CASCADE,
    attempt_number INTEGER NOT NULL,
    operation TEXT NOT NULL CHECK (operation IN ('MESSAGE','DOCUMENT')),
    outcome TEXT NOT NULL CHECK (outcome IN ('SENDING','DELIVERED','RETRYABLE','PERMANENT','UNKNOWN')),
    error_type TEXT,
    error_message TEXT,
    telegram_message_id TEXT,
    retry_after_seconds INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS agent_attempts_notification_idx
    ON agent_notifications.attempts (notification_id, id DESC);

CREATE TABLE IF NOT EXISTS agent_notifications.worker_state (
    id TEXT PRIMARY KEY,
    instance_id TEXT NOT NULL,
    heartbeat_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
