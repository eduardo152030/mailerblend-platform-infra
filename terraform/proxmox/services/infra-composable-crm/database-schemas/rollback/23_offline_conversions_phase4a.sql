-- Stop Phase 4a API first. Preserve conversions, batches, and audit evidence.
BEGIN;
ALTER TABLE oportunidades DISABLE TRIGGER offline_record_opportunity;
COMMIT;
