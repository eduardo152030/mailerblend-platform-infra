BEGIN;
LOCK TABLE public.linkedin_research_evidence, public.linkedin_research_requests IN ACCESS EXCLUSIVE MODE;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM linkedin_research_evidence) OR EXISTS (SELECT 1 FROM linkedin_research_requests) THEN
        RAISE EXCEPTION 'LinkedIn research migration is forward-only after evidence exists';
    END IF;
END $$;
DROP TABLE linkedin_research_evidence;
DROP TABLE linkedin_research_requests;
COMMIT;
