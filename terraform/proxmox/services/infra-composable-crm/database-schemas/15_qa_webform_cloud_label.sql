BEGIN;

DO $$
BEGIN
    IF current_database() <> 'sistenovo_qa' THEN
        RAISE EXCEPTION 'This migration is restricted to sistenovo_qa';
    END IF;
END;
$$;

ALTER TABLE public.formulario_web
    DROP CONSTRAINT IF EXISTS formulario_web_servicio_relacionado_check;

UPDATE public.formulario_web
SET servicio_relacionado = 'Cloud y DevOps'
WHERE servicio_relacionado = 'Cloud & DevOps';

ALTER TABLE public.formulario_web
    ADD CONSTRAINT formulario_web_servicio_relacionado_check CHECK (
        servicio_relacionado IN (
            'No lo tengo claro',
            'Desarrollo web y software a medida',
            'Cloud y DevOps',
            'SRE / Observabilidad',
            'Infraestructura gestionada',
            'Integraciones / Automatización',
            'Outsourcing IT / CAU'
        )
    );

COMMIT;
