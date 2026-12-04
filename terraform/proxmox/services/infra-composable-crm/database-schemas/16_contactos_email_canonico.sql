-- Stop safely if existing data or a competing writer would violate uniqueness.
-- Run the aggregate audit before scheduling this transaction.
BEGIN;

SET LOCAL lock_timeout = '5s';

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM public.contactos
        WHERE email IS NOT NULL AND btrim(email) <> ''
        GROUP BY lower(btrim(email))
        HAVING count(*) > 1
    ) THEN
        RAISE EXCEPTION 'Duplicate canonical contact emails exist. Review affected records before migrating.';
    END IF;
END
$$;

CREATE UNIQUE INDEX contactos_email_canonico_uidx
    ON public.contactos ((lower(btrim(email))))
    WHERE email IS NOT NULL AND btrim(email) <> '';

COMMIT;
