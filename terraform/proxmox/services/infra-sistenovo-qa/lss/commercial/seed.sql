BEGIN;
DO $$ BEGIN
 IF current_database() <> 'lss_crm_qa' THEN RAISE EXCEPTION 'QA only'; END IF;
END $$;
INSERT INTO linkedin_queries_kb(pack,query,query_hash,meta,priority,is_active)
SELECT pack,q,md5(lower(q)),'{"source":"lss-synthetic-v1"}'::jsonb,90,true
FROM (VALUES ('GUARDIAN','QA GUARDIAN reputación local'),('MOTOR','QA MOTOR captación digital'),
 ('FORTALEZA','QA FORTALEZA presencia digital')) x(pack,q)
WHERE NOT EXISTS (SELECT FROM linkedin_queries_kb k WHERE k.pack=x.pack AND k.query=x.q);
INSERT INTO linkedin_invite_templates(template_name,display_name,template_type,template_text,target_pack,is_active,weight)
SELECT 'QA416_'||pack||variant,'QA '||pack||' '||variant,'INVITE',msg,pack,true,50
FROM unnest(ARRAY['GUARDIAN','MOTOR','FORTALEZA']) pack
CROSS JOIN (VALUES ('A','Hola {nombre}, ¿te gustaría intercambiar ideas sobre {tema} en {empresa}?'),
 ('B','Hola {nombre}, me interesa conocer cómo abordáis {tema} en {empresa}. ¿Conectamos?')) v(variant,msg)
ON CONFLICT(template_name) DO NOTHING;
COMMIT;
