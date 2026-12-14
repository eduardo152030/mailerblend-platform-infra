BEGIN;
DO $$ BEGIN
 IF current_database() <> 'lss_crm_qa' THEN RAISE EXCEPTION 'QA only'; END IF;
END $$;

UPDATE linkedin_knowledge_base SET is_active=false WHERE subcategory='SYNTHETIC_QA' AND is_active
 AND title IN ('Synthetic GUARDIAN knowledge','Synthetic MOTOR knowledge','Synthetic FORTALEZA knowledge');
-- Decisión PO 2026-12-14 (ADR-003): máximo interno de 10 solicitudes/día en total
-- compartido entre GUARDIAN, MOTOR y FORTALEZA. No es un límite oficial de LinkedIn.
INSERT INTO linkedin_rate_limits(limit_type,limit_value,description,is_active)
VALUES ('DAILY_INVITES_GLOBAL',10,'Máximo interno diario de solicitudes compartido entre GUARDIAN, MOTOR y FORTALEZA (no es un límite oficial de LinkedIn)',true)
ON CONFLICT (limit_type) DO UPDATE SET limit_value=excluded.limit_value,description=excluded.description,is_active=true,updated_at=now()
WHERE (linkedin_rate_limits.limit_value,linkedin_rate_limits.description,linkedin_rate_limits.is_active)
IS DISTINCT FROM (excluded.limit_value,excluded.description,true);
CREATE TEMP TABLE strategy(pack text,category text,title text,content jsonb) ON COMMIT DROP;
INSERT INTO strategy VALUES ('GUARDIAN','SERVICES','El Guardián · Soporte operativo y continuidad','{"tagline": "Pyme sin IT interno", "pricing": "500–800 €/mes", "what_includes": ["Mantenimiento preventivo y revisión de hasta cinco equipos al mes", "Continuidad del software de terceros e incidencias críticas", "Altas técnicas e inventario"], "what_NOT_includes": ["Reparaciones físicas", "Formación funcional", "Visitas ilimitadas"]}'),
('GUARDIAN','ICP_DEFINITION','GUARDIAN · Pyme sin IT interno','{"company_profile": {"size": "1–10 empleados, 5–15 equipos", "revenue": "150.000–600.000 €/año"}, "decision_maker": {"title": "Gerencia o propietario"}, "trigger_symptoms": ["Altas de empleados", "Interrupciones de herramientas de trabajo"]}'),
('GUARDIAN','VALUE_PROPS','GUARDIAN · Tras la aceptación','{"requiere": "incorporación reciente de especialistas", "ejemplo": "Hola {nombre}, ¡gracias por aceptar la invitación!\n\nHe estado viendo un poco vuestra clínica y he visto que habéis incorporado nuevos especialistas últimamente. ¡Enhorabuena por el crecimiento!\n\nEn Sistenovo acompañamos a empresas que van creciendo y necesitan que toda la parte tecnológica funcione sin tener que estar pendientes de ella constantemente.\n\nPor curiosidad, ¿cómo gestionáis vosotros la informática de la clínica? ¿Tenéis a alguien de confianza que se encargue de todo?", "instruccion": "Solo tras aceptación vigente. Separa hechos con fuente, hipótesis y datos desconocidos. Usa el ejemplo solo si se verifica la señal. Una pregunta sobre operación y ninguna oferta o petición de reunión."}'),
('MOTOR','SERVICES','El Motor · Integración y automatización','{"tagline": "Agencias y servicios con varias herramientas SaaS y sin CTO", "pricing": "1.100–1.600 €/mes", "what_includes": ["Integrar CRM, facturación y almacenamiento", "Automatizar procesos y optimizar sistemas", "Acompañamiento mensual"], "what_NOT_includes": ["Marketing y generación de leads", "Licencias y limpieza manual", "Aplicaciones desde cero"]}'),
('MOTOR','ICP_DEFINITION','MOTOR · Agencias y servicios con varias herramientas SaaS y sin CTO','{"company_profile": {"size": "8–25 empleados", "revenue": "500.000–2 M €/año"}, "decision_maker": {"title": "Dirección de operaciones o gerencia"}, "trigger_symptoms": ["Duplicación de tareas", "Traspasos manuales de información"]}'),
('MOTOR','VALUE_PROPS','MOTOR · Tras la aceptación','{"requiere": "citas por web, teléfono y WhatsApp", "ejemplo": "Hola {nombre}, ¡gracias por conectar!\n\nHe estado echando un vistazo a vuestra clínica y he visto que gestionáis solicitudes de citas tanto desde la web como por teléfono y WhatsApp.\n\nEn Sistenovo trabajamos mucho con empresas que quieren reducir el tiempo que dedican a gestionar información entre diferentes herramientas.\n\nMe ha surgido una curiosidad, ¿tenéis todos esos canales integrados con vuestro programa de gestión o recepción tiene que ir centralizando las solicitudes?", "instruccion": "Solo tras aceptación vigente. Separa hechos con fuente, hipótesis y datos desconocidos. Usa el ejemplo solo si se verifica la señal. Una pregunta sobre operación y ninguna oferta o petición de reunión."}'),
('FORTALEZA','SERVICES','La Fortaleza · CTO e infraestructura crítica','{"tagline": "Industria, logística o eCommerce sin suficiente dirección técnica", "pricing": "1.700–2.500 €/mes", "what_includes": ["Observabilidad y SRE", "Arquitectura cloud y continuidad", "Seguridad, copias, recuperación y acompañamiento CTO"], "what_NOT_includes": ["Consumo cloud", "Hardware", "Desarrollo a medida"]}'),
('FORTALEZA','ICP_DEFINITION','FORTALEZA · Industria, logística o eCommerce sin suficiente dirección técnica','{"company_profile": {"size": "Más de 20 empleados", "revenue": "Más de 1 M €/año"}, "decision_maker": {"title": "Dirección general, operaciones o IT"}, "trigger_symptoms": ["Dependencia de infraestructura crítica", "Expansión a varias sedes"]}'),
('FORTALEZA','VALUE_PROPS','FORTALEZA · Tras la aceptación','{"requiere": "expansión confirmada con varios centros en Barcelona", "ejemplo": "Hola {nombre}, ¡gracias por aceptar la invitación!\n\nHe visto que estáis ampliando vuestra presencia en Barcelona y que ya contáis con varios centros. ¡Enhorabuena!\n\nEn Sistenovo acompañamos a empresas que necesitan mantener sus sistemas disponibles y coordinados entre diferentes ubicaciones.\n\nPor curiosidad, ¿tenéis centralizada la gestión tecnológica de todas las clínicas o cada centro funciona de manera independiente?", "instruccion": "Solo tras aceptación vigente. Separa hechos con fuente, hipótesis y datos desconocidos. Usa el ejemplo solo si se verifica la señal. Una pregunta sobre operación y ninguna oferta o petición de reunión."}');
UPDATE linkedin_knowledge_base k SET title=s.title,content=s.content,is_active=true,updated_at=now()
FROM strategy s WHERE k.target_pack=s.pack AND k.category=s.category AND k.subcategory='SISTENOVO_416'
AND (k.title,k.content,k.is_active) IS DISTINCT FROM (s.title,s.content,true);
INSERT INTO linkedin_knowledge_base(target_pack,category,subcategory,title,content,is_active,priority)
SELECT pack,category,'SISTENOVO_416',title,content,true,95 FROM strategy s WHERE NOT EXISTS
(SELECT FROM linkedin_knowledge_base k WHERE k.target_pack=s.pack AND k.category=s.category AND k.subcategory='SISTENOVO_416');
UPDATE linkedin_queries_kb SET is_active=false WHERE meta->>'source'='lss-synthetic-v1' AND is_active;
UPDATE linkedin_queries_kb SET is_active=false WHERE meta->>'source'='sistenovo-416' AND is_active
AND query NOT IN ('(gerente OR fundador OR fundadora OR socio OR socia OR directora) AND (clínica OR despacho OR abogados OR pyme) AND Barcelona',
'(CEO OR COO OR fundador OR fundadora OR "director de operaciones") AND (agencia OR servicios OR marketing) AND Barcelona',
'(CEO OR gerente OR director OR "director IT" OR "director de operaciones") AND (logística OR industria OR ecommerce) AND Barcelona');
INSERT INTO linkedin_queries_kb(pack,query,query_hash,meta,priority,is_active)
SELECT pack,q,md5(lower(q)),'{"source":"sistenovo-416"}'::jsonb,95,true
FROM (VALUES ('GUARDIAN','(gerente OR fundador OR fundadora OR socio OR socia OR directora) AND (clínica OR despacho OR abogados OR pyme) AND Barcelona'),
('MOTOR','(CEO OR COO OR fundador OR fundadora OR "director de operaciones") AND (agencia OR servicios OR marketing) AND Barcelona'),
('FORTALEZA','(CEO OR gerente OR director OR "director IT" OR "director de operaciones") AND (logística OR industria OR ecommerce) AND Barcelona')) x(pack,q)
WHERE NOT EXISTS (SELECT FROM linkedin_queries_kb k WHERE k.pack=x.pack AND k.query=x.q);
UPDATE linkedin_invite_templates SET is_active=false WHERE template_name ~ '^QA416_(GUARDIAN|MOTOR|FORTALEZA)[AB]$' AND is_active;
INSERT INTO linkedin_invite_templates(template_name,display_name,template_type,template_text,target_pack,is_active,weight,required_variables)
SELECT 'S416_'||pack||'_'||variant,'Sistenovo · '||pack||' · '||variant,'INVITE',msg,pack,true,50,'["nombre"]'::jsonb
FROM unnest(ARRAY['GUARDIAN','MOTOR','FORTALEZA']) pack
CROSS JOIN (VALUES ('B','Hola {nombre}, encantado de saludarte.

Soy Eduardo, de Sistenovo. Me gustaría que estuviéramos en contacto por aquí y tuviéramos la oportunidad de conocernos profesionalmente.

¡Un saludo!'),
('C','Hola {nombre}, ¿cómo estás?

Soy Eduardo, de Sistenovo. Siempre es un placer conectar con otros empresarios de Barcelona y conocer proyectos de diferentes sectores.

¡Encantado de coincidir por aquí!')) v(variant,msg)
ON CONFLICT(template_name) DO UPDATE SET template_text=excluded.template_text,is_active=true
WHERE linkedin_invite_templates.template_text IS DISTINCT FROM excluded.template_text OR NOT linkedin_invite_templates.is_active;
CREATE TABLE IF NOT EXISTS lss416_reference (pack text PRIMARY KEY CHECK(pack IN ('GUARDIAN','MOTOR','FORTALEZA')), query text NOT NULL, data jsonb NOT NULL, expires_at timestamptz NOT NULL);
CREATE TABLE IF NOT EXISTS lss416_fixture (pack text PRIMARY KEY CHECK(pack IN ('GUARDIAN','MOTOR','FORTALEZA')), accepted_at timestamptz, expires_at timestamptz NOT NULL);
COMMIT;
