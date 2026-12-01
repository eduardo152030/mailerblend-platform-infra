BEGIN;
ALTER TABLE public.oportunidades
    ADD COLUMN conversion_attribution jsonb,
    ADD CONSTRAINT oportunidades_conversion_attribution_check
    CHECK (
        conversion_attribution IS NULL OR (
            jsonb_typeof(conversion_attribution) = 'object'
            AND conversion_attribution ?& ARRAY['utm_id', 'platform', 'click_id']
            AND conversion_attribution->>'platform' IN ('GOOGLE', 'BING', 'LINKEDIN', 'FACEBOOK')
            AND length(btrim(conversion_attribution->>'click_id')) BETWEEN 1 AND 255
        ) IS TRUE
    );
COMMIT;
