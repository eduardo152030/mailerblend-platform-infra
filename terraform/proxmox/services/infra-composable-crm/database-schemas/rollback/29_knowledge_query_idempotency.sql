-- Isolated rehearsal only; never discard mutation evidence after activity.
BEGIN;
DO $$
BEGIN
    IF to_regclass('linkedin_query_mutation_requests') IS NOT NULL
       AND EXISTS (SELECT 1 FROM linkedin_query_mutation_requests) THEN
        RAISE EXCEPTION 'Rollback blocked after KB mutation activity; use forward recovery';
    END IF;
END $$;
DROP TABLE IF EXISTS linkedin_query_mutation_requests;
COMMIT;
