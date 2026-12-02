"""L2 fixture: edit one synthetic contact without changing protected attribution."""
import asyncio
import base64
import json
import os
import re
import sys
from datetime import datetime, timezone
from uuid import UUID

import asyncpg
from app.attribution.authority import original_email, suppress


async def run(submission, email):
    if not re.fullmatch(r"acceptance-identity-[a-f0-9-]{36}@example\.test", email):
        raise ValueError("Synthetic identity required")
    host = os.environ["QA_PG_SOCKET"]
    if not re.fullmatch(r"/tmp/[a-zA-Z0-9_/-]+", host) or "/../" in host:
        raise ValueError("A private temporary PostgreSQL socket is required")
    conn = await asyncpg.connect(host=host, port=int(os.environ["QA_PG_PORT"]), database=os.getenv("QA_PG_DATABASE", "phase3"), user=os.getenv("QA_PG_USER"))
    query = """
    SELECT c.id AS contact, f.id AS form, o.id AS deal, i.encrypted_email,
           i.key_version, r.fingerprint, r.response::text AS receipt
      FROM webform_intake_receipts r
      JOIN formulario_web f ON f.id=(r.response->>'formulario_id')::uuid
      JOIN contactos c ON c.id=f.contacto_id
      JOIN oportunidades o ON o.formulario_id=f.id
      JOIN webform_original_identity i ON i.formulario_id=f.id
      WHERE r.submission_id=$1
    """
    updated = f"updated-{submission}@example.test"
    try:
        assert await conn.fetchval("SHOW listen_addresses") == ""
        rows = await conn.fetch(query, submission)
        assert len(rows) == 1
        before = rows[0]
        ring = {"v1": base64.urlsafe_b64encode(bytes(range(32))),
                "v2": base64.urlsafe_b64encode(bytes(range(1, 33)))}
        now = datetime.now(timezone.utc)
        async with conn.transaction():
            assert await original_email(conn, before["form"], ring, now) == email
            assert await original_email(conn, before["form"], {"v2": ring["v2"]}, now) is None
            assert await conn.execute(
                "UPDATE contactos SET email=$1 WHERE id=$2 AND email=$3",
                updated, before["contact"], email,
            ) == "UPDATE 1"
            assert await conn.fetch(query, submission) == rows
            assert await conn.fetchval("SELECT count(*) FROM contactos WHERE email=ANY($1::text[])", [email, updated]) == 1
            assert await original_email(conn, before["form"], ring, now) == email
        if await conn.fetchval("SELECT to_regrole('crm_qa_fixture') IS NOT NULL"):
            async with conn.transaction():
                await conn.execute("SET LOCAL ROLE crm_qa_fixture")
                assert await original_email(conn, before["form"], ring, now) == email
                await suppress(conn, submission, now)
                assert await original_email(conn, before["form"], ring, now) is None
                assert await conn.fetchval("SELECT count(*) FROM webform_intake_receipts WHERE submission_id=$1", submission) == 1
        print("E2E-24: one contact mutation; form, deal, receipt and ciphertext unchanged before optional suppression")
    finally:
        await conn.close()


if __name__ == "__main__":
    submission, email = json.load(sys.stdin)
    asyncio.run(run(UUID(submission), email))
