-- Applies after 21–23 on both existing labs and fresh installations.
-- Keep relation identity, ownership, permissions and existing data.
BEGIN;
SET LOCAL lock_timeout = '5s';

ALTER TABLE webform_ads_evidence
    DROP CONSTRAINT webform_ads_evidence_state_check,
    ADD CONSTRAINT webform_ads_evidence_state_check
        CHECK (state IN ('VERIFIED','SNAPSHOT_VALIDATED','NOT_VERIFIABLE','DENIED','REVOKED','EXPIRED','SUPPRESSED'));

CREATE OR REPLACE VIEW offline_conversion_eligibility WITH (security_barrier = true) AS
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

COMMIT;
