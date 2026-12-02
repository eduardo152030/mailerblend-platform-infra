import assert from 'node:assert/strict';
import { execFileSync, spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import { once } from 'node:events';
import { mkdtemp, rm } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const [ct637, production, noFlag, local] = process.argv.slice(2);
const { chromium } = await import(process.env.QA_PLAYWRIGHT_MODULE);
const temp = await mkdtemp('/tmp/sistenovo-profile-');
const cert = join(temp, 'cert.pem'), key = join(temp, 'key.pem');
execFileSync('openssl', ['req','-x509','-newkey','rsa:2048','-nodes','-days','1',
  '-subj','/CN=qa-web.mailerblend.com','-keyout',key,'-out',cert], {stdio:'ignore'});
const pem = execFileSync('openssl', ['x509','-in',cert,'-pubkey','-noout']);
const der = execFileSync('openssl', ['pkey','-pubin','-outform','der'], {input:pem});
const pin = createHash('sha256').update(der).digest('base64');
const ctOrigin = 'https://qa-web.mailerblend.com';
const browser = await chromium.launch({executablePath:process.env.QA_CHROMIUM,args:[
  '--disable-quic','--no-proxy-server',
  '--host-resolver-rules=MAP qa-web.mailerblend.com 127.0.0.1:8443, MAP qa-local.example.test 127.0.0.1:8443, MAP www.sistenovo.es 127.0.0.1:8443, MAP unknown.example.test 127.0.0.1:8443, MAP * ~NOTFOUND',
  `--ignore-certificate-errors-spki-list=${pin}`,
]});
const cases = [
  ['A local approved with provider fixture',local,'https://qa-local.example.test:8443',true,false],
  ['B CT637 approved with provider fixture',ct637,ctOrigin,true,false],
  ['C/G production build and synthetic storage at CT637',production,ctOrigin,false,false],
  ['D production hostname with QA artifact',ct637,'https://www.sistenovo.es',false,false],
  ['E unknown hostname',ct637,'https://unknown.example.test',false,false],
  ['F fixture flag absent: synthetic denial does not override global grant',noFlag,ctOrigin,true,true],
  ['K origin mismatch: local artifact at CT637',local,ctOrigin,false,false],
];
async function assertCapture(context, origin, provider, expected) {
  const page = await context.newPage();
  const field = provider === 'google' ? 'gclid' : 'msclkid';
  await page.goto(origin+'/?'+field+'=TEST_QA_PROFILE');
  await page.locator('h1').first().waitFor();
  await page.evaluate(() => navigator.locks.request('sistenovo_attribution_v1', () => {}));
  assert.equal(await page.evaluate(() => !!JSON.parse(localStorage.getItem('sistenovo_attribution_v1') ?? 'null')?.last_paid_touch),
    expected);
  await page.close();
}
try {
  for (const [title,dist,origin,google,microsoft] of cases) {
    const preview = spawn('node',[fileURLToPath(new URL('./qa_preview.mjs',import.meta.url)),dist,cert,key],{stdio:'ignore'});
    try {
      await new Promise(resolve=>setTimeout(resolve,300));
      for (const [provider,expected] of [['google',google],['microsoft',microsoft]]) {
        const context=await browser.newContext({serviceWorkers:'block'});
        await context.addInitScript(()=>{
          localStorage.setItem('sistenovo_consent',JSON.stringify({version:1,value:'granted',savedAt:Date.now()-1000}));
          localStorage.setItem('sistenovo_qa_provider_fixture',JSON.stringify({google:'granted',microsoft:'denied'}));
        });
        await context.route('**/*',route=>new URL(route.request().url()).origin===origin ? route.continue() : route.abort());
        await assertCapture(context,origin,provider,expected);
        await context.close();
      }
      console.log(title + ': PASS');
    } finally { preview.kill(); await once(preview,'exit'); }
  }
} finally {
  await browser.close();
  await rm(temp,{recursive:true});
}
