import asyncio
import os
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
from fastapi import HTTPException

from test_linkedin_wave1 import cluster, conn, connect, editor  # noqa: F401
from app.linkedin_import import canonical_linkedin_url
from app.routers.v1.linkedin_leads import LinkedInImport, import_leads

PROXMOX = Path(__file__).resolve().parents[4]
MIGRATION = PROXMOX / "services/infra-composable-crm/database-schemas/30_linkedin_atomic_import.sql"
ROLLBACK = PROXMOX / "services/infra-composable-crm/database-schemas/rollback/30_linkedin_atomic_import.sql"


async def prepare(conn):
    base = PROXMOX / "services/infra-composable-crm/api/tests/fixtures/linkedin_wave1_base.sql"
    wave1 = PROXMOX / "services/infra-composable-crm/database-schemas/28_linkedin_wave1_integrity.sql"
    await conn.execute(base.read_text())
    await conn.execute(wave1.read_text())
    await conn.execute(MIGRATION.read_text())


def payload(slug, name="Synthetic Person"):
    return LinkedInImport(auto_classify=False, leads=[{
        "linkedin_url": slug, "full_name": name, "company": "Synthetic Company",
        "pack_candidate": "GUARDIAN",
    }])


def key(prefix):
    return f"{prefix}-{uuid4().hex}"


def test_canonical_linkedin_identity_variants():
    expected = "https://www.linkedin.com/in/synthetic-person"
    for value in (
        "https://www.linkedin.com/in/Synthetic-Person",
        "http://linkedin.com/in/synthetic-person/",
        "es.linkedin.com/in/SYNTHETIC-PERSON/?utm_source=synthetic#about",
    ):
        assert canonical_linkedin_url(value) == expected
    assert canonical_linkedin_url("https://www.linkedin.com/in/A_Z-09.~") == "https://www.linkedin.com/in/a_z-09.~"
    assert canonical_linkedin_url("https://www.linkedin.com/in/A_Z-09.~?x=@") == "https://www.linkedin.com/in/a_z-09.~"
    assert len(canonical_linkedin_url("linkedin.com/in/" + "a" * 472)) == 500
    for slug_length in (473, 484):
        with pytest.raises(ValueError):
            canonical_linkedin_url("linkedin.com/in/" + "a" * slug_length)
    for value in ("https://example.test/in/person", "https://linkedin.com/company/person",
                  "https://user@linkedin.com/in/person", "https://linkedin.com/in/",
                  " https://linkedin.com/in/person", "https://linkedin.com/in/person ",
                  "https://linkedin.com/in/lss-syn\tthetic", "https://linkedin.com/in/lss-syn\nthetic",
                  "https://linkedin.com/in/person\u00a0", "https://linkedin.com/in/person\u2007",
                  "https://linkedin.com/in/person\u202f", "https://linkedin.com/in/josé",
                  "https://linkedin.com/in/jos%C3%A9", "https://@linkedin.com/in/parity-person",
                  "https://linkedin.com:abc/in/parity-person", "https://linkedin.com:0/in/parity-person",
                  "https://linkedin.com:65536/in/parity-person", "https://linkedin.com/in/parity-person?x=\u00a0",
                  "https://linkedin.com:/in/parity-person", "https://linkedin.com:000443/in/parity-person"):
        with pytest.raises(ValueError):
            canonical_linkedin_url(value)


@pytest.mark.asyncio
async def test_sql_canonical_matches_python_and_rejects_collisions(conn):
    await prepare(conn)
    expected = "https://www.linkedin.com/in/historical-person"
    for value in (
        "linkedin.com/in/Historical-Person",
        "HTTPS://es.linkedin.com//in//Historical-Person/?utm_source=synthetic#about",
        "https://es.deep.linkedin.com:443/in/Historical-Person",
        "https://www.linkedin.com./in/Historical-Person",
        "http://www.linkedin.com/in/Historical-Person/",
    ):
        assert await conn.fetchval("SELECT canonical_linkedin_identity($1)", value) == expected
    assert await conn.fetchval("SELECT canonical_linkedin_identity($1)", "https://www.linkedin.com/in/A_Z-09.~?x=@") == \
        "https://www.linkedin.com/in/a_z-09.~"
    assert await conn.fetchval("SELECT char_length(canonical_linkedin_identity($1))", "linkedin.com/in/" + "a" * 472) == 500
    for slug_length in (473, 484):
        with pytest.raises(Exception):
            await conn.fetchval("SELECT canonical_linkedin_identity($1)", "linkedin.com/in/" + "a" * slug_length)
    if await conn.fetchval("SELECT count(*) FROM pg_collation WHERE collname='tr-x-icu'"):
        assert await conn.fetchval("SELECT canonical_linkedin_identity('HTTPS://LINKEDIN.COM/IN/PROFILE' COLLATE \"tr-x-icu\")") == \
            "https://www.linkedin.com/in/profile"
    for value in ("https://example.test/in/person", "https://user@linkedin.com/in/person",
                  "https://linkedin.com/company/person", "https://linkedin.com/in/lss-syn\tthetic",
                  "https://linkedin.com/in/person\u00a0", "https://linkedin.com/in/person\u2007",
                  "https://linkedin.com/in/person\u202f", "https://linkedin.com/in/josé",
                  "https://linkedin.com/in/jos%C3%A9", "https://@linkedin.com/in/parity-person",
                  "https://linkedin.com:abc/in/parity-person", "https://linkedin.com:0/in/parity-person",
                  "https://linkedin.com:65536/in/parity-person", "https://linkedin.com/in/parity-person?x=\u00a0",
                  "https://linkedin.com:/in/parity-person", "https://linkedin.com:000443/in/parity-person"):
        with pytest.raises(Exception):
            await conn.fetchval("SELECT canonical_linkedin_identity($1)", value)
    await conn.execute("INSERT INTO linkedin_leads(linkedin_url,full_name,canonical_url) VALUES($1::text,$2,canonical_linkedin_identity($1::text))",
                       "linkedin.com/in/Historical-Person", "First")
    with pytest.raises(Exception):
        await conn.execute("INSERT INTO linkedin_leads(linkedin_url,full_name,canonical_url) VALUES($1::text,$2,canonical_linkedin_identity($1::text))",
                           "https://www.linkedin.com//in//Historical-Person/", "Second")
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads WHERE canonical_url IS NOT NULL") == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads") == 1


@pytest.mark.asyncio
async def test_pre30_backfill_and_subsequent_import_share_identity(conn):
    base = PROXMOX / "services/infra-composable-crm/api/tests/fixtures/linkedin_wave1_base.sql"
    wave1 = PROXMOX / "services/infra-composable-crm/database-schemas/28_linkedin_wave1_integrity.sql"
    await conn.execute(base.read_text())
    await conn.execute(wave1.read_text())
    lead_id = await conn.fetchval("INSERT INTO linkedin_leads(linkedin_url,full_name) VALUES($1,$2) RETURNING id",
                                  "linkedin.com/in/Pre30-Parity/", "Historical")
    await conn.execute(MIGRATION.read_text())
    assert await conn.fetchval("SELECT canonical_url FROM linkedin_leads WHERE id=$1", lead_id) == \
        "https://www.linkedin.com/in/pre30-parity"
    result = await import_leads(payload("https://es.deep.linkedin.com:443/in/Pre30-Parity"), conn,
                                editor(), "pre30-parity-import")
    assert result["successful"] == 0
    assert result["duplicates"] == 1
    assert result["items"][0]["lead_id"] == str(lead_id)
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads") == 1


@pytest.mark.asyncio
async def test_exact_replay_canonical_duplicate_conflict_and_provenance(conn):
    await prepare(conn)
    access = editor()
    original = payload("https://linkedin.com/in/Synthetic-Person/")
    first = await import_leads(original, conn, access, key("import-original"))
    replay = await import_leads(original, conn, access, first["batch_id"] + "-replay-key")
    # A different key is a new audited batch, while an exact key replays its stored batch.
    exact = await import_leads(original, conn, access, "import-original-exact")
    exact_replay = await import_leads(original, conn, access, "import-original-exact")
    assert exact_replay["replay"] is True
    assert exact_replay["batch_id"] == exact["batch_id"]
    assert exact_replay["imported_ids"] == exact["imported_ids"]
    assert replay["duplicates"] == 1
    lead_id = first["imported_ids"][0]
    assert replay["items"][0]["lead_id"] == lead_id
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads") == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_attempts") == 0
    assert await conn.fetchval("SELECT count(*) FROM linkedin_action_events") == 0
    row = await conn.fetchrow("""SELECT i.source_identity,i.payload_hash,b.actor_identity,
        jsonb_typeof(b.response) AS response_type FROM linkedin_import_items i
        JOIN linkedin_import_batches b ON b.id=i.batch_id WHERE i.linkedin_lead_id=$1
        ORDER BY i.created_at LIMIT 1""", lead_id)
    assert row["source_identity"] == "https://www.linkedin.com/in/synthetic-person"
    assert row["response_type"] == "object"
    assert row["actor_identity"] == f"human:{access.subject}"
    with pytest.raises(HTTPException) as conflict:
        await import_leads(payload("https://www.linkedin.com/in/synthetic-person", "Conflicting Name"),
                           conn, access, key("import-conflict"))
    assert conflict.value.status_code == 409
    with pytest.raises(HTTPException) as key_conflict:
        await import_leads(payload("https://www.linkedin.com/in/another-person"), conn, access,
                           "import-original-exact")
    assert key_conflict.value.status_code == 409
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads") == 1


@pytest.mark.asyncio
async def test_concurrent_same_key_and_canonical_identity(conn, cluster):
    await prepare(conn)
    access = editor()
    second = await connect(cluster)
    try:
        same = payload("https://linkedin.com/in/Concurrent-Same")
        results = await asyncio.gather(
            import_leads(same, conn, access, "import-concurrent-same"),
            import_leads(same, second, access, "import-concurrent-same"),
        )
        assert len({result["batch_id"] for result in results}) == 1
        assert len({result["imported_ids"][0] for result in results}) == 1
        assert sorted(result["replay"] for result in results) == [False, True]
        first = payload("https://linkedin.com/in/Concurrent-Different")
        alternate = payload("https://www.linkedin.com/in/concurrent-different/")
        results = await asyncio.gather(
            import_leads(first, conn, access, "import-concurrent-a"),
            import_leads(alternate, second, access, "import-concurrent-b"),
        )
        assert len({result["items"][0]["lead_id"] for result in results}) == 1
        assert sorted(result["successful"] for result in results) == [0, 1]
        assert await conn.fetchval("SELECT count(*) FROM linkedin_leads") == 2
        assert await conn.fetchval("SELECT count(*) FROM linkedin_import_batches") == 3
    finally:
        await second.close()


@pytest.mark.asyncio
async def test_invalid_item_and_mid_transaction_failure_are_all_or_nothing(conn):
    await prepare(conn)
    access = editor()
    invalid = LinkedInImport(auto_classify=False, leads=[
        {"linkedin_url": "https://linkedin.com/in/valid-synthetic", "full_name": "Valid"},
        {"linkedin_url": "https://linkedin.com/in/invalid-synthetic", "full_name": "  "},
    ])
    with pytest.raises(HTTPException) as rejected:
        await import_leads(invalid, conn, access, "import-invalid-batch")
    assert rejected.value.status_code == 400
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads") == 0
    assert await conn.fetchval("SELECT count(*) FROM linkedin_import_batches") == 0

    await conn.execute("DROP TABLE linkedin_lead_lifecycle")
    with pytest.raises(Exception):
        await import_leads(payload("https://linkedin.com/in/atomic-failure"), conn, access,
                           "import-atomic-failure")
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads") == 0
    assert await conn.fetchval("SELECT count(*) FROM linkedin_import_batches") == 0


@pytest.mark.asyncio
async def test_migration_30_repeat_and_audited_rollback_guard(conn):
    await prepare(conn)
    await conn.execute(MIGRATION.read_text())
    assert await conn.fetchval("SELECT count(*) FROM linkedin_import_batches") == 0
    await conn.execute(ROLLBACK.read_text())
    assert await conn.fetchval("SELECT to_regclass('linkedin_import_batches')") is None
    await conn.execute(MIGRATION.read_text())
    await import_leads(payload("https://linkedin.com/in/rollback-guard"), conn, editor(),
                       "import-rollback-guard")
    with pytest.raises(Exception):
        await conn.execute(ROLLBACK.read_text())
    await conn.execute("ROLLBACK")
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads") == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_import_items") == 1


@pytest.mark.asyncio
async def test_rollback_waits_for_writer_and_preserves_confirmed_audit(conn, cluster):
    await prepare(conn)
    writer = await connect(cluster)
    rollback_conn = await connect(cluster)
    try:
        transaction = writer.transaction()
        await transaction.start()
        await writer.execute("""INSERT INTO linkedin_import_batches(actor_identity,idempotency_key,request_hash)
            VALUES($1,$2,$3)""", "service:linkedin-import", "rollback-race-key", "a" * 64)
        rollback_task = asyncio.create_task(rollback_conn.execute(ROLLBACK.read_text()))
        await asyncio.sleep(0.1)
        assert not rollback_task.done(), "Rollback did not wait for the active writer"
        await transaction.commit()
        with pytest.raises(Exception):
            await rollback_task
        assert await conn.fetchval("SELECT count(*) FROM linkedin_import_batches") == 1
        assert await conn.fetchval("SELECT to_regclass('public.linkedin_import_batches')") is not None
    finally:
        await writer.close()
        await rollback_conn.close()


@pytest.mark.asyncio
async def test_delete_audited_lead_returns_409_and_preserves_history(conn):
    from app.routers.v1.linkedin_leads import delete_lead
    await prepare(conn)
    imported = await import_leads(payload("https://linkedin.com/in/delete-audited"), conn,
                                  editor(), "delete-audited-key")
    lead_id = imported["imported_ids"][0]
    with pytest.raises(HTTPException) as conflict:
        await delete_lead(lead_id, conn)
    assert conflict.value.status_code == 409
    assert await conn.fetchval("SELECT count(*) FROM linkedin_leads WHERE id=$1", lead_id) == 1
    assert await conn.fetchval("SELECT count(*) FROM linkedin_import_items") == 1
    untracked = await import_leads(payload("https://linkedin.com/in/delete-untracked"), conn,
                                   editor(), "delete-untracked-key")
    # The batch itself is audit history; removing it first is not a supported bypass.
    assert untracked["successful"] == 1


@pytest.mark.asyncio
async def test_import_openapi_requires_identity_and_idempotency():
    from app.main import app
    for path, dependency_name in (
        ("/v1/linkedin-sourcing/leads/import", "require_linkedin_editor"),
        ("/v1/linkedin-sourcing/leads/import/service", "require_linkedin_import_token"),
    ):
        route = next(r for r in app.routes if getattr(r, "path", None) == path and "POST" in r.methods)
        assert any(dep.call.__name__ == dependency_name for dep in route.dependant.dependencies)
        parameter = next(p for p in app.openapi()["paths"][path]["post"]["parameters"]
                         if p["name"] == "Idempotency-Key")
        assert parameter["required"] is True


def test_dedicated_import_credential_rejects_generic_and_missing_tokens():
    from app.routers.v1.linkedin_leads import require_linkedin_import_token
    from app.routers.v1.intake import get_ingest_secret
    with patch.dict(os.environ, {"CRM_LINKEDIN_IMPORT_TOKEN": "dedicated-lss-token",
                                 "CRM_INGEST_SECRET": "generic-intake-token"}, clear=False):
        assert require_linkedin_import_token("dedicated-lss-token") is None
        with pytest.raises(HTTPException) as cross_service:
            require_linkedin_import_token("generic-intake-token")
        assert cross_service.value.status_code == 401
        with pytest.raises(HTTPException) as missing:
            require_linkedin_import_token(None)
        assert missing.value.status_code == 401
        assert get_ingest_secret("generic-intake-token") is True
        with pytest.raises(HTTPException) as cross_generic:
            get_ingest_secret("dedicated-lss-token")
        assert cross_generic.value.status_code == 401
