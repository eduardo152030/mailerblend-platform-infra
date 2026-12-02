import assert from 'node:assert/strict';
import { execFileSync, spawnSync } from 'node:child_process';
import { createHash, createHmac, randomUUID } from 'node:crypto';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const origin = process.env.QA_BROWSER_ORIGIN ?? 'https://qa-local.example.test:8443';
assert.ok(['https://qa-local.example.test:8443', 'https://qa-web.mailerblend.com'].includes(origin));
const host = new URL(origin).hostname;
const socket = process.env.QA_PG_SOCKET;
assert.match(socket, /^\/tmp\/[a-zA-Z0-9_/-]+$/);
assert.ok(!socket.split('/').includes('..'));
const { chromium } = await import(process.env.QA_PLAYWRIGHT_MODULE);
const cert = execFileSync('openssl', ['x509', '-in', process.env.QA_LOCAL_CERT, '-pubkey', '-noout']);
const publicKey = execFileSync('openssl', ['pkey', '-pubin', '-outform', 'der'], { input: cert });
const pin = createHash('sha256').update(publicKey).digest('base64');
const browser = await chromium.launch({ executablePath: process.env.QA_CHROMIUM, args: [
  '--no-proxy-server', '--disable-quic',
  `--host-resolver-rules=MAP ${host} 127.0.0.1:8443, MAP * ~NOTFOUND`,
  `--ignore-certificate-errors-spki-list=${pin}`,
] });
const gateway = 'http://127.0.0.1:' + Number(process.env.QA_GATEWAY_PORT ?? 8080);
const crm = 'http://127.0.0.1:' + Number(process.env.QA_CRM_PORT ?? 18083);
const fixture = 'sistenovo_qa_provider_fixture';
const state = 'sistenovo_attribution_v1';
const grants = (google, microsoft) => ({ google, microsoft });
const allowed = 'granted';
const denied = 'denied';
const initial = grants(allowed, allowed);
const cases = [
  { id: '09-A', start: grants(allowed, denied), query: 'gclid=TEST_QA_A', paid: 'google' },
  { id: '09-B', start: grants(denied, allowed), query: 'msclkid=TEST_QA_B', paid: 'microsoft' },
  { id: '09-C', start: grants(denied, denied), query: 'gclid=TEST_QA_C' },
  { id: '09-D', start: initial, query: 'gclid=TEST_QA_D', change: grants(denied, allowed),
    next: 'msclkid=TEST_QA_D_NEW', paid: 'microsoft', removed: 'google' },
  { id: '09-E', start: grants(denied, allowed), query: 'msclkid=TEST_QA_E', change: grants(allowed, denied),
    next: 'gclid=TEST_QA_E_NEW', paid: 'google', removed: 'microsoft' },
  { id: '09-F', start: initial, query: 'gclid=TEST_QA_F&msclkid=TEST_QA_F_ALT', ambiguous: true },
  { id: '09-G', start: initial, query: 'gclid=TEST_QA_G', noEvidence: true },
  { id: '09-H', start: initial, query: 'gclid=TEST_QA_H', locked: true,
    change: grants(denied, allowed), removed: 'google' },
  { id: '24', start: initial, query: 'gclid=TEST_QA_IDENTITY', paid: 'google', identity: true },
];

function sql(query) {
  return execFileSync(join(process.env.PG_BIN, 'psql'), ['-XAt', '-v', 'ON_ERROR_STOP=1', '-c', query], {
    env: { ...process.env, PGHOST: socket, PGPORT: process.env.QA_PG_PORT, PGDATABASE: process.env.QA_PG_DATABASE ?? 'phase3', ...(process.env.QA_PG_USER ? {PGUSER:process.env.QA_PG_USER} : {}) },
    stdio: ['ignore', 'pipe', 'ignore'],
  }).toString().trim();
}
function qaToken() {
  const part = value => Buffer.from(JSON.stringify(value)).toString('base64url');
  const body = part({alg:'HS256',typ:'JWT'}) + '.' + part({
    sub:randomUUID(),iss:'https://auth.example.test',aud:'authenticated',role:'authenticated',
    exp:Math.floor(Date.now()/1000)+90,app_metadata:{project_roles:{form_entries:'viewer'}},
  });
  return body + '.' + createHmac('sha256', process.env.QA_CRM_JWT).update(body).digest('base64url');
}

async function submitForm(page, email) {
  for (const [field, value] of Object.entries({
    nombre:'Persona sintética', email, telefono:'+34612000000', empresa:'Empresa sintética',
    mensaje:'Solicitud sintética para verificar la integración local del formulario.',
  })) await page.locator(`[name=${field}]`).fill(value);
  await page.locator('[name=numeroEmpleados]').selectOption('2-5');
  await page.locator('[name=servicio]').selectOption('Cloud y DevOps');
  await page.locator('[name=urgencia]').selectOption('Durante este mes');
  const question = await page.getByText('Verificación anti-bots:', { exact:false }).textContent();
  const [,a,b] = question.match(/(\d+)\s*\+\s*(\d+)/);
  await page.locator('#captcha').fill(String(Number(a)+Number(b)));
  await page.locator('#gdprConsent').check();
  await page.getByRole('button', { name:'Enviar mensaje' }).click();
}

try {
  assert.equal(sql('SHOW listen_addresses'), '');
  for (const test of cases) {
    const context = await browser.newContext({ serviceWorkers:'block' });
    let reference, wire, result;
    await context.addInitScript(({ fixture, start }) => {
      if (!localStorage.getItem('sistenovo_consent')) {
        localStorage.setItem('sistenovo_consent', JSON.stringify({ version:1, value:'granted', savedAt:Date.now()-1000 }));
      }
      if (!localStorage.getItem(fixture)) localStorage.setItem(fixture, JSON.stringify(start));
    }, { fixture, start:test.start });
    await context.route('**/*', async route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) return route.abort();
      if (url.pathname === '/api/leads/reconciliation/bootstrap') {
        const response = await route.fetch({ url:gateway+url.pathname, maxRedirects:0 }).catch(() => { throw new Error('Loopback gateway request failed'); });
        reference = await response.json();
        assert.equal(response.status(), 200);
        assert.match(reference.submission_id, /^[0-9a-f-]{36}$/);
        const provider = test.paid ?? (test.ambiguous ? 'google' : null);
        const purposes = test.identity ? ['ads_attribution','ads_user_data'] : ['ads_attribution'];
        if (provider) for (const purpose of purposes) sql(
          `INSERT INTO webform_ads_evidence (submission_id,provider,purpose,state,policy_version,evidence_ref,authority,verified_at,expires_at)
           VALUES ('${reference.submission_id}','${provider}','${purpose}','VERIFIED','sistenovo-consent-v1',
           'TEST_REFERENCE','synthetic',now(),now()+interval '20 minutes')`);
        return route.fulfill({ response });
      }
      if (url.pathname === '/api/leads/submit') {
        wire = route.request().postDataJSON().attribution ?? null;
        const response = await route.fetch({ url:gateway+url.pathname, maxRedirects:0 }).catch(() => { throw new Error('Loopback gateway request failed'); });
        assert.equal(response.status(), 200, test.id);
        result = await response.json();
        return route.fulfill({ response });
      }
      return route.continue();
    });
    let peer;
    if (test.locked) {
      peer = await context.newPage();
      await peer.goto(origin);
      await peer.evaluate(async state => {
        let release;
        const held = new Promise(resolve => { release = resolve; });
        window.releaseQaLock = release;
        await new Promise(resolve => { void navigator.locks.request(state, async () => { resolve(); await held; }); });
      }, state);
    }
    const page = await context.newPage();
    await page.goto(origin+'/?'+test.query);
    if (test.locked) {
      await page.waitForFunction(async state => (await navigator.locks.query()).pending.some(lock => lock.name === state), state);
      await peer.evaluate(({fixture,value})=>localStorage.setItem(fixture,JSON.stringify(value)), {fixture,value:test.change});
      await peer.evaluate(()=>window.releaseQaLock());
      await page.evaluate(state=>navigator.locks.request(state,()=>{}),state);
    } else if (test.paid || test.noEvidence || test.ambiguous) {
      await page.waitForFunction(state=>localStorage.getItem(state),state);
    }
    if (test.next) {
      await page.evaluate(({fixture,value})=>localStorage.setItem(fixture,JSON.stringify(value)), {fixture,value:test.change});
      await page.goto(origin+'/?'+test.next);
      await page.waitForFunction(({state,provider})=>JSON.parse(localStorage.getItem(state)??'null')?.last_paid_touch?.provider===provider,
        {state,provider:test.paid});
    }
    await page.locator('a[href="/contacto"]:visible').first().click();
    await page.waitForURL(origin+'/contacto');
    const originalEmail = `acceptance-${test.identity ? 'identity' : test.id.toLowerCase()}-${randomUUID()}@example.test`;
    await submitForm(page, originalEmail);
    await page.getByText('✅ Gracias, te contactaremos pronto',{exact:true}).waitFor();
    assert.ok(reference && result);
    const expectedPaid = test.noEvidence ? 'google' : test.paid;
    if (expectedPaid) assert.equal(wire?.last_paid_touch?.provider, expectedPaid);
    if (test.ambiguous) {
      assert.ok(wire?.paid_ambiguity_at);
      assert.equal(wire.last_paid_touch, null);
    }
    if (test.removed) {
      for (const field of ['first_touch','last_touch','last_paid_touch']) assert.notEqual(wire?.[field]?.provider,test.removed);
    }
    if (!expectedPaid && !test.ambiguous) {
      for (const field of ['first_touch','last_touch','last_paid_touch','paid_ambiguity_at']) {
        assert.equal(wire?.[field] ?? null, null);
      }
    }
    if (wire) {
      const permissions = test.change ?? test.start;
      assert.equal(wire.consent.provider_permissions.google, permissions.google);
      assert.equal(wire.consent.provider_permissions.microsoft, permissions.microsoft);
    }
    const key = reference.submission_id;
    const counts = sql(`SELECT count(DISTINCT r.submission_id),count(DISTINCT f.id),count(DISTINCT o.id),
      count(DISTINCT d.formulario_id),count(DISTINCT a.formulario_id),
      coalesce(max(a.snapshot->'last_paid_touch'->>'provider'),'none')
      FROM webform_intake_receipts r JOIN formulario_web f ON f.id=(r.response->>'formulario_id')::uuid
      JOIN oportunidades o ON o.formulario_id=f.id LEFT JOIN crm_notifications.form_delivery d ON d.formulario_id=f.id
      LEFT JOIN webform_attribution a ON a.submission_id=r.submission_id WHERE r.submission_id='${key}'`);
    assert.equal(counts,`1|1|1|1|${test.paid || test.ambiguous ? 1 : 0}|${test.paid ?? 'none'}`,test.id);
    assert.equal(result.triage.breakdown.click_id_present ?? 0,test.paid ? 10 : 0);
    if (test.identity) {
      const identity = fileURLToPath(new URL('./qa_identity.py',import.meta.url));
      const mutation = spawnSync(process.env.QA_PYTHON,[identity],{ input:JSON.stringify([key,originalEmail]) });
      assert.equal(mutation.status, 0, 'Private identity fixture failed');
      const response = await fetch(crm+'/v1/contacts/'+result.contact_id+'/snapshot',
        { headers:{ Authorization:'Bearer '+qaToken() }, redirect:'error' });
      assert.equal(response.status,200);
      const projection = await response.text();
      assert.ok(!projection.includes(originalEmail));
      assert.ok(!projection.includes('encrypted_email'));
    }
    console.log(`E2E-${test.id}: receipt|form|deal|outbox|snapshot|provider ${counts}`);
    await context.close();
  }
} finally {
  await browser.close();
}
