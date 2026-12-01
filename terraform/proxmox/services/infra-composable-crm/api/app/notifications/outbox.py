"""Record delivery work in the same transaction as contact creation."""
import logging
import os
import re
from uuid import UUID

from asyncpg import Connection


async def enqueue_contact(conn: Connection, contact_id: UUID) -> None:
    await conn.execute(
        """
        INSERT INTO crm_notifications.contact_delivery(contact_id, recipient)
        SELECT $1, unnest(recipients)
        FROM crm_notifications.preferences
        WHERE id AND enabled
        ON CONFLICT DO NOTHING
        """,
        contact_id,
    )


def commercial_recipients() -> list[str]:
    """Keep commercial notices independent from new-contact preferences."""
    raw = os.environ.get("CRM_FORM_NOTIFICATION_RECIPIENTS", "")
    recipients = {}
    for value in raw.split(","):
        address = value.strip()
        if not address:
            continue
        if not re.fullmatch(r"[^\s@,]+@[^\s@,]+\.[^\s@,]+", address):
            logging.error("crm_form_notification invalid commercial recipient configuration")
            return []
        recipients.setdefault(address.casefold(), address)
    if len(recipients) > 25:
        logging.error("crm_form_notification too many commercial recipients")
        return []
    return list(recipients.values())


async def enqueue_form(conn: Connection, formulario_id: UUID) -> bool:
    """Persist one commercial event per form and eligible recipient."""
    recipients = commercial_recipients()
    if not recipients:
        return False
    rows = await conn.fetch(
        """
        INSERT INTO crm_notifications.form_delivery (formulario_id, event_type, recipient)
        SELECT $1, 'form.submitted', unnest($2::text[])
        ON CONFLICT DO NOTHING
        RETURNING recipient
        """,
        formulario_id,
        recipients,
    )
    return bool(rows)
