BEGIN;

LOCK TABLE public.linkedin_import_batches, public.linkedin_import_items IN ACCESS EXCLUSIVE MODE;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM linkedin_import_batches) THEN
        RAISE EXCEPTION 'linkedin atomic import is forward-only after audited batches exist';
    END IF;
END $$;

ALTER TABLE linkedin_leads DROP COLUMN created_import_batch_id;
ALTER TABLE linkedin_leads DROP COLUMN source_payload_hash;
DROP INDEX linkedin_leads_canonical_url_key;
ALTER TABLE linkedin_leads DROP COLUMN canonical_url;
DROP TABLE linkedin_import_items;
DROP TABLE linkedin_import_batches;
DROP FUNCTION IF EXISTS canonical_linkedin_identity(text);

COMMIT;
