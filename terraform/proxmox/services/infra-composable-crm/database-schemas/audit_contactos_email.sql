BEGIN READ ONLY;

WITH canonical AS (
    SELECT lower(btrim(email)) AS email_key, count(*) AS records
    FROM public.contactos
    WHERE email IS NOT NULL AND btrim(email) <> ''
    GROUP BY lower(btrim(email))
)
SELECT count(*) FILTER (WHERE records > 1) AS duplicate_groups,
       coalesce(sum(records) FILTER (WHERE records > 1), 0) AS affected_contacts
FROM canonical;

SELECT count(*) FILTER (WHERE email IS NULL OR btrim(email) = '') AS without_email,
       count(*) FILTER (WHERE email IS DISTINCT FROM lower(btrim(email))) AS noncanonical
FROM public.contactos;

ROLLBACK;
