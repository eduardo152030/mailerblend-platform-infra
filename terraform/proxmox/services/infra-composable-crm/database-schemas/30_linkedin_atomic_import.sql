BEGIN;

CREATE TABLE IF NOT EXISTS linkedin_import_batches (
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

CREATE TABLE IF NOT EXISTS linkedin_import_items (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_id uuid NOT NULL REFERENCES linkedin_import_batches(id) ON DELETE RESTRICT,
    item_index integer NOT NULL,
    source_identity varchar(500) NOT NULL,
    payload_hash varchar(64) NOT NULL,
    linkedin_lead_id uuid REFERENCES linkedin_leads(id) ON DELETE RESTRICT,
    outcome varchar(20) NOT NULL,
    created_at timestamptz NOT NULL DEFAULT NOW(),
    UNIQUE(batch_id, item_index),
    CHECK (outcome IN ('IMPORTED', 'DUPLICATE'))
);

ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS canonical_url varchar(500);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS source_payload_hash varchar(64);
ALTER TABLE linkedin_leads ADD COLUMN IF NOT EXISTS created_import_batch_id uuid REFERENCES linkedin_import_batches(id) ON DELETE RESTRICT;

CREATE OR REPLACE FUNCTION canonical_linkedin_identity(value text)
RETURNS text LANGUAGE plpgsql IMMUTABLE AS $canonical$
DECLARE
    normalized text;
    scheme text;
    remainder text;
    host_part text;
    path_part text;
    port_part text;
BEGIN
    IF value IS NULL OR value COLLATE "C" ~ '[^!-~]' THEN
        RAISE EXCEPTION 'LinkedIn identity must contain only visible ASCII characters';
    END IF;
    normalized := lower(value COLLATE "C");
    IF normalized IS NULL OR normalized = '' OR length(normalized) > 500 THEN
        RAISE EXCEPTION 'Invalid LinkedIn identity length';
    END IF;
    normalized := split_part(normalized, '?', 1);
    normalized := split_part(normalized, '#', 1);
    IF normalized !~ '^https?://' THEN
        normalized := 'https://' || normalized;
    END IF;
    scheme := substring(normalized from '^(https?://)');
    IF scheme IS NULL THEN
        RAISE EXCEPTION 'LinkedIn identity must use HTTP(S)';
    END IF;
    remainder := substring(normalized from char_length(scheme) + 1);
    remainder := regexp_replace(remainder, '/{2,}', '/', 'g');
    remainder := regexp_replace(remainder, '/+$', '');
    host_part := split_part(remainder, '/', 1);
    path_part := substring(remainder from position('/' in remainder));
    BEGIN
        IF host_part LIKE '%@%' THEN
            RAISE EXCEPTION 'LinkedIn identity must not contain userinfo';
        END IF;
        port_part := substring(host_part from ':([0-9]+)$');
        IF port_part IS NOT NULL THEN
            IF length(port_part) > 5 OR port_part::integer < 1 OR port_part::integer > 65535 THEN
                RAISE EXCEPTION 'Invalid LinkedIn port: %', port_part;
            END IF;
            host_part := regexp_replace(host_part, ':[0-9]+$', '');
        END IF;
        host_part := regexp_replace(host_part, '\.+$', '');
        IF host_part !~ '^[a-z0-9.-]+$' OR (host_part <> 'linkedin.com' AND host_part !~ '(^|\.)linkedin\.com$') THEN
            RAISE EXCEPTION 'Invalid LinkedIn host: %', host_part;
        END IF;
        IF path_part !~ '^/in/[a-z0-9._~-]+$' THEN
            RAISE EXCEPTION 'Invalid LinkedIn public profile path: %', value;
        END IF;
    END;
    IF char_length('https://www.linkedin.com' || path_part) > 500 THEN
        RAISE EXCEPTION 'Canonical LinkedIn identity exceeds the 500-character storage limit';
    END IF;
    RETURN 'https://www.linkedin.com' || path_part;
END
$canonical$;

UPDATE linkedin_leads
SET canonical_url = canonical_linkedin_identity(linkedin_url)
WHERE canonical_url IS NULL;

ALTER TABLE linkedin_leads ALTER COLUMN canonical_url SET NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS linkedin_leads_canonical_url_key ON linkedin_leads(canonical_url);
CREATE INDEX IF NOT EXISTS linkedin_import_items_lead_idx ON linkedin_import_items(linkedin_lead_id);
CREATE INDEX IF NOT EXISTS linkedin_import_items_identity_idx ON linkedin_import_items(source_identity);

COMMIT;
