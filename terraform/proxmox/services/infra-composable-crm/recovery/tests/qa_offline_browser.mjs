import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { createServer } from "node:http";
import fs from "node:fs/promises";
import { resolve } from "node:path";

const { chromium } = await import(process.env.QA_PLAYWRIGHT_MODULE);
const root = resolve(process.argv[2]);
const chunks = [];
for await (const chunk of process.stdin) chunks.push(chunk);
const fixture = JSON.parse(Buffer.concat(chunks).toString());
assert.match(fixture.api, /^http:\/\/127\.0\.0\.1:[0-9]+$/);
const mime = { js: "application/javascript", css: "text/css", html: "text/html" };
const server = createServer(async (req, res) => {
  const { pathname } = new URL(req.url, "http://127.0.0.1");
  const file = pathname.startsWith("/assets/") ? resolve(root, "." + pathname) : resolve(root, "index.html");
  if (!file.startsWith(root + "/")) {
    res.writeHead(404).end();
    return;
  }
  try {
    res.setHeader("Content-Type", mime[file.split(".").at(-1)] ?? "application/octet-stream");
    res.end(await fs.readFile(file));
  } catch {
    res.writeHead(404).end();
  }
}).listen(0, "127.0.0.1");
await new Promise(ready => server.once("listening", ready));
const origin = "http://127.0.0.1:" + server.address().port;
const browser = await chromium.launch({ executablePath: process.env.QA_CHROMIUM, args: ["--no-proxy-server"] });
try {
  const context = await browser.newContext({ acceptDownloads: true, serviceWorkers: "block" });
  await context.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.origin !== origin) return route.abort();
    if (!url.pathname.startsWith("/_svc/")) return route.continue();
    const response = await route.fetch({
      url: fixture.api + url.pathname.slice("/_svc".length) + url.search,
      headers: { authorization: "Bearer " + fixture.token },
      maxRedirects: 0,
    });
    return route.fulfill({ response });
  });
  const page = await context.newPage();
  await page.goto(origin + "/conversiones");
  await page.getByRole("tab", { name: "Exportación manual" }).click();
  await page.getByText("ALREADY_EXPORTED").first().waitFor();
  await page.getByLabel("Proveedor").selectOption("microsoft");
  await page.locator("tbody").getByText("microsoft", { exact: true }).waitFor();
  const item = page.getByRole("listitem").filter({ hasText: /google · 2/ });
  const incoming = page.waitForEvent("download");
  await item.getByRole("button", { name: "Descargar lote" }).click();
  const download = await incoming;
  assert.equal(download.suggestedFilename(), "sistenovo-" + fixture.batch + ".csv");
  const bytes = await fs.readFile(await download.path());
  assert.equal(createHash("sha256").update(bytes).digest("hex"), fixture.checksum);
  console.log("Chromium: CRM UI, authenticated real API, PostgreSQL, provider filter and identical CSV download PASS");
} finally {
  await browser.close();
  server.close();
}
