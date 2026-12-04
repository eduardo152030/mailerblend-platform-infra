import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { resolve } from "node:path";
import { randomUUID } from "node:crypto";

const { chromium } = await import(process.env.QA_PLAYWRIGHT_MODULE);
const root = resolve(process.argv[2]);
const origin = "https://www.sistenovo.es";
const api = "https://exnixipxv8.execute-api.eu-west-1.amazonaws.com";
const prefix = "/prod/api/leads/";
const gateway = process.env.L4_LOOPBACK_GATEWAY;
if (gateway && !/^http:\/\/127\.0\.0\.1:\d+$/.test(gateway)) throw new Error("Laboratory gateway must be loopback");
const browser = await chromium.launch({ executablePath: process.env.QA_CHROMIUM, args: ["--no-proxy-server"] });

async function visit(seed) {
  const calls = [];
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, serviceWorkers: "block" });
  if (seed) {
    await context.addInitScript(record => {
      if (!sessionStorage.getItem("test-seeded")) {
        localStorage.setItem("sistenovo_consent", JSON.stringify(record));
        sessionStorage.setItem("test-seeded", "1");
      }
    }, seed);
  }
  await context.route("**/*", async route => {
    const req = route.request();
    const url = new URL(req.url());
    if (url.origin === api && url.pathname.startsWith(prefix)) {
      if (req.method() === "OPTIONS") {
        return route.fulfill({ status: 204, headers: {
          "access-control-allow-origin": origin, "access-control-allow-methods": "POST",
          "access-control-allow-headers": "content-type,idempotency-key,x-attribution-capability",
        } });
      }
      const operation = url.pathname.slice(prefix.length);
      calls.push({ operation, payload: req.postDataJSON() });
      if (gateway) {
        const headers = await req.allHeaders();
        const forwarded = { Origin: origin, "Content-Type": "application/json" };
        for (const name of ["idempotency-key", "x-attribution-capability"]) {
          if (headers[name]) forwarded[name] = headers[name];
        }
        const response = await fetch(gateway + "/api/leads/" + operation, {
          method: "POST", headers: forwarded, body: req.postData(), redirect: "error",
        });
        return route.fulfill({ status: response.status, body: await response.text(),
          headers: { "content-type": "application/json", "access-control-allow-origin": origin } });
      }
      const json = operation.endsWith("/bootstrap") ? {
        submission_id: randomUUID(), capability: "a".repeat(43), expires_at: new Date(Date.now() + 300000).toISOString(),
      } : operation.endsWith("/withdraw") ? { kind: "SUPPRESSED" } : { ok: true };
      return route.fulfill({ json, headers: { "access-control-allow-origin": origin } });
    }
    if (url.origin !== origin) return route.abort();
    const target = url.pathname.startsWith("/assets/") ? resolve(root, "." + url.pathname) : resolve(root, "index.html");
    if (!target.startsWith(root + "/")) return route.abort();
    const contentType = target.endsWith(".js") ? "application/javascript" :
      target.endsWith(".css") ? "text/css" : "text/html";
    try {
      return await route.fulfill({ body: await readFile(target), contentType });
    } catch {
      return route.abort();
    }
  });
  const page = await context.newPage();
  await page.goto(origin);
  return { context, page, calls };
}

async function submit(page) {
  await page.goto(origin + "/contacto");
  for (const [field, value] of Object.entries({
    nombre: "Persona sintética", email: "l4-browser@example.test", telefono: "+34612000000",
    empresa: "Empresa sintética", mensaje: "Validación sintética local del consentimiento del formulario.",
  })) await page.locator(`[name=${field}]`).fill(value);
  await page.locator("[name=numeroEmpleados]").selectOption("2-5");
  await page.locator("[name=servicio]").selectOption("Cloud y DevOps");
  await page.locator("[name=urgencia]").selectOption("Durante este mes");
  const question = await page.getByText("Verificación anti-bots:", { exact: false }).textContent();
  const [, a, b] = question.match(/(\d+)\s*\+\s*(\d+)/);
  await page.locator("#captcha").fill(String(Number(a) + Number(b)));
  await page.locator("#gdprConsent").check();
  await page.getByRole("button", { name: "Enviar mensaje" }).click();
  await page.getByText("✅ Gracias, te contactaremos pronto", { exact: true }).waitFor();
}

try {
  const first = await visit();
  assert.equal(await first.page.evaluate(() => window.sistenovoConsent.read()), null);
  const defaults = await first.page.evaluate(() => Array.from(window.dataLayer.find(item => item[0] === "consent" && item[1] === "default"))[2]);
  assert.equal(defaults.ad_storage, "denied");
  await first.page.getByRole("button", { name: "Configurar", exact: true }).click();
  await first.page.getByRole("checkbox", { name: "Analítica del sitio" }).check();
  await first.page.getByRole("button", { name: "Guardar selección" }).click();
  await first.page.reload();
  assert.equal(await first.page.evaluate(() => window.sistenovoConsent.read()), "denied");
  assert.equal(await first.page.evaluate(() => window.sistenovoConsent.readRecord().analytics), "granted");
  await submit(first.page);
  assert.deepEqual(first.calls.map(item => item.operation), ["submit"]);
  assert.ok(!first.calls[0].payload.attribution);
  await first.context.close();
  console.log("Default denied, analytics-only survives reload, commercial submission without advertising consent");

  for (const record of [{ version: 1, value: "granted", savedAt: Date.now() }, { version: 2, value: "granted", analytics: "granted", savedAt: 1 }, { version: 999, value: "granted", savedAt: Date.now() }]) {
    const invalid = await visit(record);
    assert.equal(await invalid.page.evaluate(() => window.sistenovoConsent.readRecord()), null);
    await invalid.page.getByRole("button", { name: "Cerrar", exact: true }).click();
    assert.equal(await invalid.page.evaluate(() => window.sistenovoConsent.read()), "denied");
    await invalid.context.close();
  }
  console.log("Expired and invalid records reopen the banner; close means denied");

  for (const [provider, query] of [["google", "gclid=UnmarkedBrowserFixture"], ["microsoft", "msclkid=abcde0123456789fabcde0123456789f"]]) {
    const test = await visit();
    await test.page.getByRole("button", { name: "Aceptar", exact: true }).click();
    await test.page.reload();
    assert.equal(await test.page.evaluate(() => window.sistenovoConsent.read()), "granted");
    await test.page.evaluate(() => localStorage.setItem("sistenovo_qa_provider_fixture", JSON.stringify({ google: "denied", microsoft: "denied" })));
    await test.page.goto(origin + "/?" + query);
    await test.page.waitForFunction(provider => JSON.parse(localStorage.getItem("sistenovo_attribution_v1") ?? "null")?.last_paid_touch?.provider === provider, provider);
    await submit(test.page);
    const consent = test.calls.find(item => item.operation === "submit").payload.attribution.consent;
    const record = await test.page.evaluate(() => window.sistenovoConsent.readRecord());
    assert.equal(consent.updated_at, new Date(record.savedAt).toISOString());
    assert.equal(consent.policy_version, "sistenovo-consent-v2");
    assert.deepEqual(consent.provider_permissions, { google: "granted", microsoft: "granted", meta: "unknown", linkedin: "unknown", tiktok: "unknown" });
    for (const key of ["ad_storage", "analytics_storage", "ad_user_data", "microsoft_ad_storage"]) {
      assert.equal(consent[key], "granted");
    }
    assert.equal(consent.ad_personalization, "denied");
    await test.page.evaluate(() => sessionStorage.setItem("sistenovo_reconciliation_v1", "expired"));
    const withdrawal = test.page.waitForResponse(response => response.url().endsWith("/reconciliation/withdraw"));
    await test.page.getByRole("button", { name: "Configurar cookies", exact: true }).click();
    await test.page.getByRole("checkbox", { name: "Medición publicitaria y conversiones offline" }).uncheck();
    await test.page.getByRole("button", { name: "Guardar selección" }).click();
    await test.page.waitForFunction(() => window.sistenovoConsent.read() === "denied" && !localStorage.getItem("sistenovo_attribution_v1"));
    assert.equal((await withdrawal).status(), 200);
    assert.equal(await test.page.evaluate(() => window.sistenovoConsent.readRecord().analytics), "granted");
    assert.deepEqual(test.calls.map(item => item.operation), ["reconciliation/bootstrap", "submit", "reconciliation/withdraw"]);
    await test.context.close();
    console.log(provider + ": accept, reload, shared snapshot, synthetic fixture isolation, configured withdrawal");
  }
} finally {
  await browser.close();
}
