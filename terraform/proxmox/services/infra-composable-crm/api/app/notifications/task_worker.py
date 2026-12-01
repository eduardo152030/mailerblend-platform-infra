"""Send scheduled CRM task reminders to the team mailbox."""
import asyncio
from email.message import EmailMessage
from hashlib import sha256
import logging
import smtplib

from pydantic import EmailStr, TypeAdapter


def reminder_recipient(env):
    address = env.get("CRM_TASK_REMINDER_RECIPIENT", "").strip()
    return TypeAdapter(EmailStr).validate_python(address) if address else None


ENQUEUE = """
INSERT INTO crm_notifications.task_reminder_delivery (task_id, scheduled_at)
SELECT p.id, p.reminder_datetime
FROM public.pendientes p
WHERE p.reminder_enabled AND p.reminder_datetime <= now()
  AND p.status IN ('TODO', 'IN_PROGRESS')
  AND NOT EXISTS (
      SELECT 1 FROM crm_notifications.task_reminder_delivery d
      WHERE d.task_id = p.id AND d.scheduled_at = p.reminder_datetime
  )
ORDER BY p.reminder_datetime, p.id
LIMIT 50
ON CONFLICT DO NOTHING
"""

CLAIM = """
SELECT d.task_id, d.scheduled_at, d.attempts, p.title
FROM crm_notifications.task_reminder_delivery d
JOIN public.pendientes p ON p.id = d.task_id
  AND p.reminder_enabled AND p.reminder_datetime = d.scheduled_at
  AND p.status IN ('TODO', 'IN_PROGRESS')
WHERE d.sent_at IS NULL AND d.attempts < 6 AND d.next_attempt_at <= now()
ORDER BY d.next_attempt_at, d.task_id
LIMIT 1
FOR UPDATE OF d SKIP LOCKED
"""

COMPLETE = """
UPDATE crm_notifications.task_reminder_delivery
SET attempts = attempts + 1,
    last_error = $3::text,
    next_attempt_at = now() + $4::int * interval '1 second',
    sent_at = CASE WHEN $3::text IS NULL THEN now() END
WHERE task_id = $1 AND scheduled_at = $2
"""


async def deliver_task(pool, config, recipient, send_message):
    async with pool.acquire() as conn:
        await conn.execute(ENQUEUE)
        async with conn.transaction():
            row = await conn.fetchrow(CLAIM)
            if row is None:
                return False
            message = EmailMessage()
            message["From"] = config.sender
            message["To"] = recipient
            message["Subject"] = "Recordatorio de pendiente en Sistenovo CRM"
            identity = sha256(f"{row['task_id']}:{row['scheduled_at'].isoformat()}".encode()).hexdigest()
            message["Message-ID"] = f"<crm-task-{identity}@{config.sender.rsplit('@', 1)[-1]}>"
            message.set_content(
                f"Tarea: {row['title']}\n"
                f"Programada: {row['scheduled_at'].isoformat()}\n\n"
                f"{config.crm_url}/pendientes\n"
            )
            error = None
            try:
                await asyncio.to_thread(send_message, config, message)
            except (OSError, smtplib.SMTPException, ValueError) as failure:
                error = type(failure).__name__
                logging.warning("CRM task reminder attempt=%s error=%s", row["attempts"] + 1, error)
            delay = min(3600, 30 * 2 ** row["attempts"])
            await conn.execute(COMPLETE, row["task_id"], row["scheduled_at"], error, delay)
            return True
