"""Canonical identity for transactional CRM contact writers."""


def normalize_contact_email(email: str) -> str:
    return email.strip(" ").lower()


async def lock_contact_email(conn, email: str):
    """Serialize both API writers before selecting or inserting a contact."""
    await conn.execute(
        "SELECT pg_advisory_xact_lock(hashtextextended('crm:webform:' || $1::text, 0))",
        email,
    )
    return await conn.fetchrow(
        """
        SELECT id FROM contactos
        WHERE lower(btrim(email)) = $1 AND btrim(email) <> ''
        ORDER BY (email = $1) DESC, id
        LIMIT 1
        """,
        email,
    )
