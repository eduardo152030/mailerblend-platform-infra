-- Production release only. Requires -v target_database, -v crm_writer, -v crm_auth.
BEGIN;
SELECT set_config('sistenovo.release_database', :'target_database', true);
SELECT set_config('sistenovo.release_writer', :'crm_writer', true);
SELECT set_config('sistenovo.release_auth', :'crm_auth', true);
DO $$
DECLARE
    writer_name text := current_setting('sistenovo.release_writer');
    auth_name text := current_setting('sistenovo.release_auth');
BEGIN
    IF current_database() <> current_setting('sistenovo.release_database')
       OR current_database() IN ('sistenovo_qa','sistenovo_offline_test','phase3')
       OR writer_name = auth_name
       OR writer_name IN ('crm_qa','crm_qa_fixture','crm_offline_export','crm_offline_export_production')
       OR auth_name IN ('crm_auth_qa','crm_qa_fixture','crm_offline_export','crm_offline_export_production')
       OR (SELECT count(*) FROM pg_roles WHERE rolname IN (writer_name,auth_name)
           AND NOT (rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls)) <> 2 THEN
        RAISE EXCEPTION 'Unexpected production database or CRM roles';
    END IF;
    IF to_regrole('crm_offline_export_production') IS NULL THEN
        CREATE ROLE crm_offline_export_production NOLOGIN;
    END IF;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='crm_offline_export_production'
               AND (rolcanlogin OR rolsuper OR rolcreaterole OR rolcreatedb OR rolbypassrls))
       OR pg_has_role(writer_name,'crm_offline_export_production','MEMBER')
       OR pg_has_role(auth_name,'crm_offline_export_production','MEMBER') THEN
        RAISE EXCEPTION 'Invalid export role or inherited permission';
    END IF;
END $$;

-- Keep the producer paused during the dark deploy.
ALTER TABLE oportunidades DISABLE TRIGGER offline_record_opportunity;
REVOKE ALL ON webform_attribution_attempts, webform_ads_evidence, webform_attribution,
    webform_original_identity, webform_ads_suppression, offline_conversion_eligibility,
    offline_manual_actions, offline_manual_batches FROM PUBLIC, :"crm_writer", :"crm_auth", crm_offline_export;
REVOKE ALL ON presupuestos, oportunidades, conversiones_offline FROM crm_offline_export;
REVOKE UPDATE (export_batch_id, conversion_value, currency, committed_quote_id, committed_quote_revision,
    value_confirmed_by, value_confirmed_at) ON conversiones_offline FROM crm_offline_export;
REVOKE UPDATE (ciphertext, delivered_at, blocked_at, purged_at, released_at)
    ON offline_manual_batches FROM crm_offline_export;
REVOKE SELECT (id, estado) ON oportunidades FROM crm_offline_export;

GRANT SELECT, INSERT, UPDATE ON webform_attribution_attempts TO :"crm_writer";
GRANT SELECT ON webform_ads_evidence, webform_ads_suppression TO :"crm_writer";
GRANT SELECT, INSERT ON webform_attribution TO :"crm_writer";
GRANT INSERT, DELETE ON webform_original_identity TO :"crm_writer";
GRANT SELECT (formulario_id) ON webform_original_identity TO :"crm_writer";
GRANT INSERT, DELETE ON webform_ads_evidence TO :"crm_writer";
GRANT UPDATE (snapshot, redacted_at, next_expiry_at, evidence_deadlines)
    ON webform_attribution TO :"crm_writer";
GRANT INSERT ON webform_ads_suppression TO :"crm_writer";

GRANT USAGE ON SCHEMA public TO crm_offline_export_production;
GRANT SELECT (id, estado) ON oportunidades TO crm_offline_export_production;
GRANT SELECT ON offline_conversion_eligibility, offline_manual_actions, offline_manual_batches,
    conversiones_offline, webform_attribution, webform_attribution_attempts,
    webform_original_identity, webform_ads_evidence, webform_ads_suppression, presupuestos
    TO crm_offline_export_production;
GRANT UPDATE (export_batch_id, conversion_value, currency, committed_quote_id, committed_quote_revision,
    value_confirmed_by, value_confirmed_at) ON conversiones_offline TO crm_offline_export_production;
GRANT INSERT, UPDATE (ciphertext, delivered_at, blocked_at, purged_at, released_at)
    ON offline_manual_batches TO crm_offline_export_production;

DO $$
BEGIN
    IF has_table_privilege(current_setting('sistenovo.release_writer'), 'offline_manual_batches', 'SELECT')
       OR has_table_privilege(current_setting('sistenovo.release_auth'), 'offline_manual_batches', 'SELECT')
       OR has_column_privilege(current_setting('sistenovo.release_writer'), 'webform_original_identity', 'encrypted_email', 'SELECT')
       OR has_column_privilege(current_setting('sistenovo.release_auth'), 'webform_original_identity', 'encrypted_email', 'SELECT') THEN
        RAISE EXCEPTION 'Suspicious inherited privileges; correct role topology before proceeding';
    END IF;
END $$;
COMMIT;
