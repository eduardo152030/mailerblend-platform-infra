BEGIN;

ALTER TABLE conversiones_offline
    ALTER COLUMN platform DROP NOT NULL,
    ALTER COLUMN click_id DROP NOT NULL,
    ADD COLUMN offline_project text,
    ADD COLUMN source_form_id uuid,
    ADD COLUMN export_batch_id uuid,
    ADD COLUMN committed_quote_id uuid,
    ADD COLUMN committed_quote_revision bigint,
    ADD COLUMN value_confirmed_by uuid,
    ADD COLUMN value_confirmed_at timestamptz,
    ADD CONSTRAINT offline_v1_shape CHECK (
        offline_project IS NULL OR (
            offline_project = 'sistenovo' AND source_form_id IS NOT NULL
            AND platform IS NULL AND click_id IS NULL
            AND event_name IN ('Lead_Qualified','Lead_Won')
            AND (event_name <> 'Lead_Qualified' OR conversion_value IS NULL)
            AND (conversion_value IS NULL OR (committed_quote_id IS NOT NULL AND committed_quote_revision IS NOT NULL AND value_confirmed_by IS NOT NULL
                 AND value_confirmed_at IS NOT NULL AND conversion_value >= 0))
        )
    );
CREATE UNIQUE INDEX offline_v1_event_identity
    ON conversiones_offline (offline_project, oportunidad_id, event_name)
    WHERE offline_project IS NOT NULL;
CREATE INDEX offline_v1_batch_lookup ON conversiones_offline(export_batch_id)
    WHERE export_batch_id IS NOT NULL;

CREATE TABLE offline_manual_actions (
    project text NOT NULL CHECK (project = 'sistenovo'),
    provider text NOT NULL CHECK (provider IN ('google','microsoft')),
    action text NOT NULL CHECK (action IN ('Lead_Qualified','Lead_Won')),
    destination_name text NOT NULL CHECK (destination_name ~ '^[[:alnum:]][[:alnum:] _.-]{0,99}$'),
    click_days int NOT NULL CHECK (click_days BETWEEN 1 AND 90),
    upload_days int NOT NULL CHECK (upload_days BETWEEN 1 AND 90),
    accepts_empty_value boolean NOT NULL DEFAULT false,
    PRIMARY KEY (project, provider, action)
);

CREATE TABLE offline_manual_batches (
    id uuid PRIMARY KEY,
    actor uuid NOT NULL,
    provider text NOT NULL CHECK (provider IN ('google','microsoft')),
    mapping_version text NOT NULL,
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    checksum text NOT NULL,
    row_count integer NOT NULL CHECK (row_count > 0),
    ciphertext bytea,
    delivered_at timestamptz,
    blocked_at timestamptz,
    purged_at timestamptz,
    released_at timestamptz,
    conversion_ids uuid[] NOT NULL CHECK (cardinality(conversion_ids) = row_count),
    CHECK (released_at IS NULL OR (delivered_at IS NULL AND blocked_at IS NULL AND ciphertext IS NULL))
);
CREATE INDEX offline_manual_expiry ON offline_manual_batches(expires_at, id) WHERE ciphertext IS NOT NULL;
ALTER TABLE conversiones_offline ADD FOREIGN KEY (export_batch_id) REFERENCES offline_manual_batches(id);

CREATE FUNCTION offline_lock_opportunity(opportunity uuid) RETURNS void
LANGUAGE sql SET search_path = pg_catalog, public AS $$
    SELECT pg_advisory_xact_lock(hashtextextended(opportunity::text, 404))
$$;

ALTER TABLE presupuestos ADD COLUMN offline_value_revision bigint NOT NULL DEFAULT 0;

CREATE FUNCTION offline_lock_quote_change() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        PERFORM public.offline_lock_opportunity(OLD.oportunidad_id);
        RETURN OLD;
    END IF;
    IF ROW(OLD.id, OLD.oportunidad_id, OLD.quote_value, OLD.currency, OLD.status, OLD.accepted_at,
           OLD.line_items, OLD.version, OLD.valid_until, OLD.rejected_at,
           to_jsonb(OLD)->'is_deleted', to_jsonb(OLD)->'deleted_at')
        IS DISTINCT FROM
       ROW(NEW.id, NEW.oportunidad_id, NEW.quote_value, NEW.currency, NEW.status, NEW.accepted_at,
           NEW.line_items, NEW.version, NEW.valid_until, NEW.rejected_at,
           to_jsonb(NEW)->'is_deleted', to_jsonb(NEW)->'deleted_at') THEN
        PERFORM public.offline_lock_opportunity(least(OLD.oportunidad_id, NEW.oportunidad_id));
        IF OLD.oportunidad_id <> NEW.oportunidad_id THEN
            PERFORM public.offline_lock_opportunity(greatest(OLD.oportunidad_id, NEW.oportunidad_id));
        END IF;
        NEW.offline_value_revision := OLD.offline_value_revision + 1;
    ELSE
        NEW.offline_value_revision := OLD.offline_value_revision;
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER offline_lock_quote_change
BEFORE UPDATE OR DELETE ON presupuestos
FOR EACH ROW EXECUTE FUNCTION offline_lock_quote_change();

CREATE FUNCTION offline_record_opportunity() RETURNS trigger
LANGUAGE plpgsql SET search_path = pg_catalog, public AS $$
DECLARE
    actions text[] := ARRAY[]::text[];
BEGIN
    PERFORM public.offline_lock_opportunity(NEW.id);
    IF NEW.formulario_id IS NULL THEN
        RETURN NEW;
    END IF;
    IF NEW.lead_tag = 'Qualified' THEN
        IF TG_OP = 'INSERT' OR OLD.lead_tag IS DISTINCT FROM NEW.lead_tag THEN
            actions := array_append(actions, 'Lead_Qualified');
        END IF;
    END IF;
    IF NEW.estado = 'Ganado' THEN
        IF TG_OP = 'INSERT' OR OLD.estado IS DISTINCT FROM NEW.estado THEN
            actions := array_append(actions, 'Lead_Won');
        END IF;
    END IF;
    INSERT INTO public.conversiones_offline
        (oportunidad_id, source_form_id, offline_project, event_name, conversion_time, currency)
    SELECT NEW.id, NEW.formulario_id, 'sistenovo', action, clock_timestamp(), NULL
    FROM unnest(actions) action
    ON CONFLICT (offline_project, oportunidad_id, event_name)
        WHERE offline_project IS NOT NULL DO NOTHING;
    RETURN NEW;
END $$;

CREATE TRIGGER offline_record_opportunity
AFTER INSERT OR UPDATE OF lead_tag, estado, formulario_id ON oportunidades
FOR EACH ROW EXECUTE FUNCTION offline_record_opportunity();

CREATE VIEW offline_conversion_eligibility WITH (security_barrier = true) AS
WITH candidates AS (
    SELECT c.*, o.estado, o.formulario_id AS current_form_id,
           a.submission_id AS evidence_reference, a.redacted_at,
           a.snapshot AS snapshot, a.snapshot->'last_paid_touch' AS touch,
           a.snapshot->'consent' AS consent,
           a.retention_days, a.evidence_deadlines,
           s.submission_id IS NOT NULL AS suppressed, t.source_scope
    FROM conversiones_offline c
    JOIN oportunidades o ON o.id = c.oportunidad_id
    LEFT JOIN webform_attribution a ON a.formulario_id = c.source_form_id
    LEFT JOIN webform_ads_suppression s ON s.submission_id = a.submission_id
    LEFT JOIN webform_attribution_attempts t ON t.submission_id = a.submission_id
), prepared AS (
    SELECT c.*, touch->>'provider' AS candidate_provider,
           (touch->>'captured_at')::timestamptz AS captured_at,
           CASE touch->>'provider' WHEN 'google' THEN consent->>'ad_storage'
                WHEN 'microsoft' THEN consent->>'microsoft_ad_storage' END AS storage
    FROM candidates c
), evaluated AS (
    SELECT c.*,
        CASE
        WHEN offline_project IS NULL THEN 'LEGACY'
        WHEN current_form_id IS DISTINCT FROM source_form_id THEN 'INVALID_COMMERCIAL_EVENT'
        WHEN suppressed OR redacted_at IS NOT NULL THEN 'CONSENT_REVOKED'
        WHEN evidence_reference IS NULL THEN 'NO_PAID_TOUCH'
        WHEN snapshot->>'paid_ambiguity_at' IS NOT NULL THEN 'AMBIGUOUS_PLATFORM'
        WHEN candidate_provider IS NULL THEN 'NO_PAID_TOUCH'
        WHEN candidate_provider NOT IN ('google','microsoft') THEN 'UNSUPPORTED_PLATFORM'
        WHEN storage = 'denied' OR consent->'provider_permissions'->>candidate_provider = 'denied'
          OR (candidate_provider = 'google' AND consent->>'ad_user_data' = 'denied') THEN 'CONSENT_DENIED'
        WHEN storage IS DISTINCT FROM 'granted'
          OR consent->'provider_permissions'->>candidate_provider IS DISTINCT FROM 'granted'
          OR (candidate_provider = 'google' AND consent->>'ad_user_data' IS DISTINCT FROM 'granted')
          THEN 'CONSENT_UNKNOWN'
        WHEN e.revoked_at IS NOT NULL OR e.state IN ('REVOKED','SUPPRESSED','DENIED')
          OR (candidate_provider = 'google' AND (u.revoked_at IS NOT NULL OR u.state IN ('REVOKED','SUPPRESSED','DENIED')))
          THEN 'CONSENT_REVOKED'
        WHEN e.state = 'EXPIRED' OR e.expires_at <= statement_timestamp()
          OR (consent->>'updated_at')::timestamptz + interval '6 months' <= statement_timestamp()
          OR (evidence_deadlines->>candidate_provider)::timestamptz <= statement_timestamp()
          OR (candidate_provider = 'google' AND (u.state = 'EXPIRED' OR u.expires_at <= statement_timestamp()))
          THEN 'CONSENT_EXPIRED'
        WHEN NOT coalesce((source_scope='sistenovo-qa' AND e.state='VERIFIED' AND e.authority<>'browser-snapshot:v1')
            OR (source_scope='sistenovo-production' AND e.state='SNAPSHOT_VALIDATED' AND e.authority='browser-snapshot:v1'), false) OR e.policy_version IS DISTINCT FROM 'sistenovo-consent-v1'
          OR e.verified_at > statement_timestamp() OR evidence_deadlines->>candidate_provider IS NULL
          OR consent->>'updated_at' IS NULL
          OR (candidate_provider = 'google' AND (NOT coalesce((source_scope='sistenovo-qa' AND u.state='VERIFIED' AND u.authority<>'browser-snapshot:v1')
              OR (source_scope='sistenovo-production' AND u.state='SNAPSHOT_VALIDATED' AND u.authority='browser-snapshot:v1'), false)
              OR u.policy_version IS DISTINCT FROM 'sistenovo-consent-v1' OR u.verified_at > statement_timestamp()))
          THEN 'CONSENT_NOT_VERIFIABLE'
        WHEN captured_at + make_interval(days => COALESCE((retention_days->>candidate_provider)::int, 90)) <= statement_timestamp()
          THEN 'EXPIRED_ATTRIBUTION'
        WHEN estado = 'Perdido' OR (event_name = 'Lead_Won' AND estado <> 'Ganado') THEN 'INVALID_COMMERCIAL_EVENT'
        WHEN captured_at IS NULL OR conversion_time <= captured_at OR conversion_time > statement_timestamp()
          THEN 'INVALID_CONVERSION_TIMESTAMP'
        WHEN conversion_time > captured_at + make_interval(days => m.click_days) THEN 'OUTSIDE_CONVERSION_WINDOW'
        WHEN conversion_time + make_interval(days => m.upload_days) <= statement_timestamp()
          OR (candidate_provider = 'microsoft' AND captured_at + interval '90 days' <= statement_timestamp())
          THEN 'OUTSIDE_UPLOAD_WINDOW'
        WHEN candidate_provider = 'microsoft' AND COALESCE(touch->>'msclkid','') !~ '^[A-Fa-f0-9]{32}$'
          THEN 'MISSING_REQUIRED_IDENTIFIER'
        WHEN candidate_provider = 'google' AND NOT EXISTS (
          SELECT 1 FROM webform_original_identity i
          WHERE i.formulario_id=c.source_form_id AND i.expires_at > statement_timestamp()
        ) THEN 'MISSING_REQUIRED_IDENTIFIER'
        WHEN event_name = 'Lead_Won' AND (
          conversion_value IS NULL OR currency !~ '^[A-Z]{3}$' OR currency IS NULL OR NOT EXISTS (
            SELECT 1 FROM presupuestos q WHERE q.id=c.committed_quote_id AND q.oportunidad_id=c.oportunidad_id
                AND q.status='Accepted' AND q.accepted_at IS NOT NULL
                AND q.quote_value=c.conversion_value AND q.currency=c.currency
                AND q.offline_value_revision=c.committed_quote_revision
                AND to_jsonb(q)->>'is_deleted' IS DISTINCT FROM 'true'
                AND to_jsonb(q)->>'deleted_at' IS NULL)
        )
          THEN 'MISSING_COMMITTED_NET_VALUE'
        WHEN m.action IS NULL THEN 'ACTION_NOT_CONFIGURED'
        WHEN conversion_value IS NULL AND NOT m.accepts_empty_value THEN 'VALUE_MAPPING_UNSUPPORTED'
        WHEN export_batch_id IS NOT NULL THEN 'ALREADY_EXPORTED'
        END AS reason
    FROM prepared c
    LEFT JOIN webform_ads_evidence e ON e.submission_id=c.evidence_reference
        AND e.provider=c.candidate_provider AND e.purpose='ads_attribution'
    LEFT JOIN webform_ads_evidence u ON u.submission_id=c.evidence_reference
        AND u.provider=c.candidate_provider AND u.purpose='ads_user_data'
    LEFT JOIN offline_manual_actions m ON m.project=c.offline_project AND m.provider=c.candidate_provider
        AND m.action=c.event_name
)
SELECT id, offline_project AS project, oportunidad_id, source_form_id, event_name, conversion_time,
       candidate_provider AS provider, conversion_value, currency,
       CASE WHEN export_batch_id IS NOT NULL THEN 'exported'
            WHEN reason IS NOT NULL THEN 'excluded' ELSE 'pending' END AS status,
       reason, evidence_reference
FROM evaluated;

DO $$
BEGIN
    IF to_regrole('crm_offline_export') IS NULL THEN
        CREATE ROLE crm_offline_export NOLOGIN;
    END IF;
END $$;
GRANT USAGE ON SCHEMA public TO crm_offline_export;
GRANT SELECT (id, estado) ON oportunidades TO crm_offline_export;
GRANT SELECT ON offline_conversion_eligibility, offline_manual_actions, offline_manual_batches,
    conversiones_offline, webform_attribution, webform_attribution_attempts,
    webform_original_identity, webform_ads_evidence, webform_ads_suppression, presupuestos
    TO crm_offline_export;
GRANT UPDATE (export_batch_id, conversion_value, currency, committed_quote_id, committed_quote_revision, value_confirmed_by, value_confirmed_at)
    ON conversiones_offline TO crm_offline_export;
GRANT INSERT, UPDATE (ciphertext, delivered_at, blocked_at, purged_at, released_at) ON offline_manual_batches TO crm_offline_export;
REVOKE ALL ON offline_conversion_eligibility, offline_manual_actions, offline_manual_batches FROM PUBLIC;
COMMIT;
