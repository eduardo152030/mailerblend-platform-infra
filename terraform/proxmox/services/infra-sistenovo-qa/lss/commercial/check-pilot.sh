#!/bin/bash
set -eu
test "$(hostname)" = infra-sistenovo-qa
docker exec -i lss-integrated-qa-crm-api-1 python - <<'PY'
import asyncio,uuid
from types import SimpleNamespace
from commercial import *
from app.db import get_pool
from app.linkedin_integrity import require_pilot_invitation
async def check():
 pool=await get_pool()
 async with pool.acquire() as db:
  tx=db.transaction()
  await tx.start()
  try:
   a=SimpleNamespace(subject=uuid.uuid4())
   assert await db.fetchval("select current_database()")=='lss_crm_qa'
   if await db.fetchval("SELECT EXISTS(SELECT FROM linkedin_import_batches WHERE idempotency_key LIKE 'pilot416-%')"):
    raise SystemExit("Empty pilot required")
   for pack in ('GUARDIAN','MOTOR','FORTALEZA'):
    p=Professional(title='QA TEST',entrepreneur_barcelona=pack=='MOTOR',full_name='QA CONTRACT',company='TEST ONLY',linkedin_url='https://www.linkedin.com/in/qa-test-only-'+str(uuid.uuid4()),pack_candidate=pack,profile_confirmed=True)
    receipt=await add_professional(p,db,a)
    assert receipt==await add_professional(p,db,a)
    assert await db.fetchval("SELECT count(*) FROM linkedin_approvals WHERE linkedin_lead_id=$1 AND action_type='INVITE' AND action_state='PENDING_REVIEW'",receipt['id'])==1
    status=await pilot_status(pack,db)
    assert status['state']=='PENDING_REVIEW' and 'draft_message' not in status
    msg=await db.fetchval("SELECT draft_message FROM linkedin_approvals WHERE linkedin_lead_id=$1",receipt['id'])
    assert msg.startswith('Hola QA,') and 'Sistenovo' in msg and ('empresarios de Barcelona' in msg)==(pack=='MOTOR')
    try: await require_pilot_invitation(db,receipt['id'])
    except HTTPException as e: assert e.status_code==409
    else: raise AssertionError
    p.company='CONFLICT'
    try: await add_professional(p,db,a)
    except HTTPException as e: assert e.status_code==409
    else: raise AssertionError
   assert len(await professionals(db,a))==3
   print('3 drafts, replay, conflict OK')
  finally: await tx.rollback()
  assert not await professionals(db,a)
  print('rollback OK')
asyncio.run(check())
PY
