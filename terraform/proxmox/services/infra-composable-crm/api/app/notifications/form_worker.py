"""Claim commercial notices with an expiring lease and fence late completions."""
import asyncio
import logging
import smtplib

CLAIM = """
WITH candidate AS (
    SELECT formulario_id, event_type, recipient
    FROM crm_notifications.form_delivery
    WHERE attempts < 6
      AND ((state = 'pending' AND next_attempt_at <= now())
        OR (state = 'processing' AND lease_until <= now()))
    ORDER BY created_at
    LIMIT 1
    FOR UPDATE SKIP LOCKED
), claimed AS (
    UPDATE crm_notifications.form_delivery AS d
    SET state = 'processing', attempts = d.attempts + 1,
        lease_until = now() + interval '2 minutes'
    FROM candidate AS q
    WHERE (d.formulario_id, d.event_type, d.recipient) = (q.formulario_id, q.event_type, q.recipient)
    RETURNING d.*
)
SELECT d.formulario_id, d.event_type, d.recipient, d.attempts,
       f.contacto_id AS contact_id, f.servicio_relacionado, f.mensaje,
       c.nombre, c.email, c.telefono, c.company_name
FROM claimed d
JOIN public.formulario_web f ON f.id = d.formulario_id
JOIN public.contactos c ON c.id = f.contacto_id
"""

EXPIRE = """
UPDATE crm_notifications.form_delivery
SET state = 'failed', lease_until = NULL, last_error = 'LeaseExpired'
WHERE state = 'processing' AND attempts = 6 AND lease_until <= now()
"""

COMPLETE = """
UPDATE crm_notifications.form_delivery
SET state = CASE WHEN $5::text IS NULL THEN 'sent' WHEN attempts >= 6 THEN 'failed' ELSE 'pending' END,
    last_error = $5::text,
    lease_until = NULL,
    sent_at = CASE WHEN $5::text IS NULL THEN now() END,
    next_attempt_at = now() + $6::int * interval '1 second'
WHERE formulario_id = $1 AND event_type = $2 AND recipient = $3
  AND attempts = $4 AND state = 'processing'
"""


async def deliver_form(pool, config, send) -> bool:
    async with pool.acquire() as conn:
        expired = await conn.execute(EXPIRE)
        if expired != "UPDATE 0":
            logging.warning("crm_form_notification abandoned_final_attempt count=%s", expired.split()[-1])
        row = await conn.fetchrow(CLAIM)
    if row is None:
        return False

    error_type = None
    try:
        await asyncio.to_thread(send, config, row)
    except (OSError, smtplib.SMTPException, ValueError) as error:
        error_type = type(error).__name__

    delay = min(3600, 30 * 2 ** (row["attempts"] - 1))
    async with pool.acquire() as conn:
        completed = await conn.execute(
            COMPLETE, row["formulario_id"], row["event_type"], row["recipient"],
            row["attempts"], error_type, delay,
        )
    if error_type or completed != "UPDATE 1":
        logging.warning(
            "crm_form_notification attempt=%s error=%s persisted=%s",
            row["attempts"], error_type, completed == "UPDATE 1",
        )
    else:
        logging.info("crm_form_notification state=sent attempt=%s", row["attempts"])
    return True
