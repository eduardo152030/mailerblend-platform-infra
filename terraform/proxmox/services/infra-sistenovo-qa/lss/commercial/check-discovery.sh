#!/bin/bash
set -euo pipefail
test "$(hostname)" = infra-sistenovo-qa
docker exec -i lss-integrated-qa-crm-api-1 python - <<'PY'
import asyncio
from uuid import uuid4
from commercial import discover, context, HTTPException
from app.db import get_pool

async def run():
    pool = await get_pool()
    async with pool.acquire() as db:
        tx = db.transaction()
        await tx.start()
        try:
            assert await db.fetchval("SELECT current_database()") == "lss_crm_qa"
            if await db.fetchval("SELECT EXISTS(SELECT FROM linkedin_import_batches WHERE idempotency_key='pilot416-GUARDIAN')"):
                raise SystemExit("Requires an empty GUARDIAN slot")
            await db.execute("CREATE TEMP TABLE contactos (LIKE public.contactos INCLUDING DEFAULTS) ON COMMIT DROP")
            await db.execute("DELETE FROM lss416_fixture")
            await db.execute("DELETE FROM lss416_reference")
            pack = "GUARDIAN"
            query = (await context(pack, db))["query"]
            assert (await discover(pack, query, db))["state"] == "WAITING_FOR_PROFILE"
            try:
                await discover(pack, "stale", db)
            except HTTPException as error:
                assert error.status_code == 409
            else:
                raise AssertionError
            slug = "qa-test-" + str(uuid4())
            await db.execute("""INSERT INTO contactos(nombre,company_name,cargo,industry,company_size,
                ciudad,linkedin_url,estado,gdpr_consent,marketing_consent,origen)
                VALUES('QA TEST','CONTRACT TEST','Fundador','Clínica','7','Barcelona',$1,
                    'ACTIVO',true,true,'IMPORTACION')""", 'https://www.linkedin.com/in/'+slug)
            for alias in ('linkedin.com/in/'+slug, 'https://www.linkedin.com/in/'+slug+'/?x=1',
                          'https://es.linkedin.com/in/'+slug+'#about'):
                await db.execute("INSERT INTO contactos(nombre,linkedin_url,estado) VALUES('BLOCKED',$1,'BLOQUEADO')", alias)
                assert (await discover(pack, query, db))['state']=='WAITING_FOR_PROFILE'
                await db.execute("DELETE FROM contactos WHERE estado='BLOQUEADO'")
            result = await discover(pack, query, db)
            assert result['state'] == 'PENDING_REVIEW' and result == await discover(pack, query, db)
            assert await db.fetchval("""SELECT count(*) FROM linkedin_approvals a JOIN linkedin_leads l
                ON l.id=a.linkedin_lead_id WHERE l.company='CONTRACT TEST' AND l.segment='S416_C'
                AND a.draft_message LIKE '%empresarios de Barcelona%'""") == 1
        finally:
            await tx.rollback()
        print("Consent CRM C, empty result, stale query, replay and rollback OK")
asyncio.run(run())
PY
