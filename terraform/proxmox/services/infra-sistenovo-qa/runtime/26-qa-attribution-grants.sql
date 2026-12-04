BEGIN;
DO $$
BEGIN
  IF current_database() <> 'sistenovo_qa' OR current_user <> 'postgres' THEN
    RAISE EXCEPTION 'Attribution grants require the QA database owner';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crm_qa_fixture') THEN
    CREATE ROLE crm_qa_fixture NOLOGIN;
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'crm_qa_fixture' AND
                 (rolcanlogin OR rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb)) OR
     pg_has_role('crm_qa', 'crm_qa_fixture', 'MEMBER') OR
     pg_has_role('crm_auth', 'crm_qa_fixture', 'MEMBER') THEN
    RAISE EXCEPTION 'Invalid QA fixture role';
  END IF;
END $$;

REVOKE ALL ON webform_attribution_attempts, webform_ads_evidence,
  webform_attribution, webform_original_identity, webform_ads_suppression
  FROM PUBLIC, crm_qa, crm_auth, crm_qa_fixture;

GRANT SELECT, INSERT, UPDATE ON webform_attribution_attempts TO crm_qa;
GRANT SELECT ON webform_ads_evidence, webform_ads_suppression TO crm_qa;
GRANT SELECT, INSERT ON webform_attribution TO crm_qa;
GRANT INSERT ON webform_original_identity TO crm_qa;

GRANT SELECT, UPDATE ON webform_attribution_attempts TO crm_qa_fixture;
GRANT SELECT, INSERT, UPDATE, DELETE ON webform_ads_evidence TO crm_qa_fixture;
GRANT SELECT, UPDATE ON webform_attribution TO crm_qa_fixture;
GRANT SELECT, DELETE ON webform_original_identity TO crm_qa_fixture;
GRANT SELECT, INSERT ON webform_ads_suppression TO crm_qa_fixture;
GRANT SELECT ON webform_intake_receipts TO crm_qa_fixture;
COMMIT;
