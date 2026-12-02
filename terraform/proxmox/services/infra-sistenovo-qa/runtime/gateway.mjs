import { randomUUID } from "node:crypto";
import { createServer } from "node:http";
import { handler } from "./lead-handler.mjs";

const origin = process.env.SISTENOVO_QA_WEB_ORIGIN;
if (process.env.API_ENV !== "qa" || !origin || new URL(origin).origin !== origin ||
    !origin.startsWith("https://qa-") || process.env.CRM_API_BASE !== "http://api:8080") {
  throw new Error("Un entorno QA privado y el CRMAPI interno son obligatorios");
}

const routes = new Set(["/api/leads/submit"]);
if (process.env.CRM_ATTRIBUTION_V1_ENABLED === "true" && process.env.CRM_ATTRIBUTION_AUTHORITY_SECRET) {
  routes.add("/api/leads/reconciliation/bootstrap");
  routes.add("/api/leads/reconciliation/receipt");
}
const cors = {
  "Access-Control-Allow-Origin": origin,
  "Access-Control-Allow-Methods": "OPTIONS, POST",
  "Access-Control-Allow-Headers": "Content-Type, Idempotency-Key, X-Request-Id, X-Attribution-Capability",
  Vary: "Origin",
};
let tokens = 10;
let updatedAt = performance.now();

function send(response, status, headers, body = "") {
  response.writeHead(status, headers);
  response.end(body);
}

function throttle() {
  const now = performance.now();
  tokens = Math.min(10, tokens + (now - updatedAt) / 200);
  updatedAt = now;
  if (tokens < 1) return false;
  tokens -= 1;
  return true;
}

const server = createServer(async (request, response) => {
  const requestId = randomUUID();
  const url = new URL(request.url || "/", "http://localhost");
  const route = url.pathname;
  if (!routes.has(route) || url.search) return send(response, 404, {});
  if (request.headers.origin !== origin) return send(response, 403, { Vary: "Origin" });
  if (request.method === "OPTIONS") return send(response, 204, cors);
  if (request.method !== "POST") return send(response, 405, { ...cors, Allow: "POST, OPTIONS" });
  if (!throttle()) return send(response, 429, { ...cors, "Retry-After": "1" });
  try {
    let size = 0;
    const chunks = [];
    for await (const chunk of request) {
      size += chunk.length;
      if (size > 1024 * 1024) {
        send(response, 413, { ...cors, Connection: "close" });
        return;
      }
      chunks.push(chunk);
    }
    const query = Object.create(null);
    for (const [name, value] of url.searchParams) (query[name] ??= []).push(value);
    const event = {
      resource: route,
      path: route,
      httpMethod: request.method,
      headers: request.headers,
      multiValueHeaders: request.headersDistinct,
      queryStringParameters: Object.fromEntries([...url.searchParams]),
      multiValueQueryStringParameters: query,
      requestContext: { requestId, stage: "qa", identity: { sourceIp: request.socket.remoteAddress } },
      body: Buffer.concat(chunks).toString("utf8"),
      isBase64Encoded: false,
      pathParameters: null,
      stageVariables: null,
    };
    const result = await handler(event);
    const headers = { ...result.headers, ...result.multiValueHeaders, ...cors, "X-Request-Id": requestId };
    console.info(JSON.stringify({ event: "lead_gateway", requestId, status: result.statusCode }));
    send(response, result.statusCode, headers, result.isBase64Encoded ? Buffer.from(result.body, "base64") : result.body);
  } catch {
    console.error(JSON.stringify({ event: "lead_gateway_error", requestId }));
    send(response, 502, { ...cors, "X-Request-Id": requestId });
  }
});
server.requestTimeout = 15_000;
server.listen(8080, process.env.QA_GATEWAY_LOOPBACK === "1" ? "127.0.0.1" : "0.0.0.0");
