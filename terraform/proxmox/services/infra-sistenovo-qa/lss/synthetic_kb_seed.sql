BEGIN;
DO $$
BEGIN
    IF current_database() <> 'lss_crm_qa' OR current_user <> 'postgres' THEN
        RAISE EXCEPTION 'Synthetic KB seed is restricted to integrated LSS QA';
    END IF;
END
$$;

INSERT INTO public.linkedin_knowledge_base
    (id, category, subcategory, title, content, target_pack, priority, is_active)
VALUES
    ('00000000-0000-4000-8000-000000000001', 'SERVICES', 'SYNTHETIC_QA',
     'Synthetic GUARDIAN knowledge',
     '{"summary":"Synthetic QA entry only; no commercial claim, price, SLA or guarantee.","approved_claims":[]}'::jsonb,
     'GUARDIAN', 90, true),
    ('00000000-0000-4000-8000-000000000002', 'SERVICES', 'SYNTHETIC_QA',
     'Synthetic MOTOR knowledge',
     '{"summary":"Synthetic QA entry only; no commercial claim, price, SLA or guarantee.","approved_claims":[]}'::jsonb,
     'MOTOR', 80, true),
    ('00000000-0000-4000-8000-000000000003', 'ICP_DEFINITION', 'SYNTHETIC_QA',
     'Synthetic FORTALEZA knowledge',
     '{"summary":"Synthetic QA entry only; no commercial claim, price, SLA or guarantee.","approved_claims":[]}'::jsonb,
     'FORTALEZA', 70, true)
ON CONFLICT (id) DO NOTHING;

GRANT SELECT, INSERT, UPDATE, DELETE ON public.linkedin_knowledge_base TO lss_crm;
COMMIT;
