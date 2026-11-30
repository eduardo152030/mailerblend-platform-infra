BEGIN;

CREATE TABLE public.webform_qualification (
    formulario_id uuid PRIMARY KEY REFERENCES public.formulario_web(id) ON DELETE CASCADE,
    policy_version text NOT NULL,
    score integer NOT NULL CHECK (score >= 0),
    lead_tag text NOT NULL CHECK (lead_tag IN ('Cold', 'Warm', 'Hot', 'Qualified', 'Unqualified')),
    prioridad text NOT NULL CHECK (prioridad IN ('Alta', 'Media', 'Baja')),
    next_action text NOT NULL,
    probabilidad integer NOT NULL CHECK (probabilidad BETWEEN 0 AND 100),
    breakdown jsonb NOT NULL CHECK (jsonb_typeof(breakdown) = 'object'),
    calculated_at timestamptz NOT NULL DEFAULT clock_timestamp()
);

CREATE VIEW public.latest_contact_qualification AS
SELECT DISTINCT ON (f.contacto_id)
       f.contacto_id, q.formulario_id, q.policy_version, q.score, q.lead_tag,
       q.prioridad, q.next_action, q.probabilidad, q.calculated_at
FROM public.webform_qualification q
JOIN public.formulario_web f ON f.id = q.formulario_id
WHERE f.contacto_id IS NOT NULL
ORDER BY f.contacto_id, q.calculated_at DESC, q.formulario_id DESC;

COMMIT;
