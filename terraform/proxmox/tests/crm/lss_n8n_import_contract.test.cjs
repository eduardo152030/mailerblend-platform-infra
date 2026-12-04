const assert = require('node:assert/strict');
const { createServer } = require('node:http');
const { randomUUID } = require('node:crypto');
const { test } = require('node:test');
const workflow = require('../../services/infra-sistenovo-qa/lss/workflows/commercial-discovery-crm-mock-qa.json');

const node = name => workflow.nodes.find(candidate => candidate.name === name);
const mapping = new Function('$input', node('Map CRM Lead Import').parameters.jsCode);
const receipt = new Function('$input', '$', '$execution', node('Validate CRM Import Receipt').parameters.jsCode);
const input = json => ({ first: () => ({ json }) });
const fixture = {
  fixture_version: 'lss-synthetic-v1',
  lead: {
    id: 'synthetic-guardian', pack: 'GUARDIAN', source: 'SYNTHETIC',
    verification: 'UNVERIFIED', company: 'Clinica Sintetica Uno',
  },
  analysis: { mode: 'LOCAL_INFERENCE', qualification: 'PENDING' },
};

test('synthetic mapping is stable across executions and inference variation', () => {
  const mapped = mapping(input(fixture))[0].json;
  assert.deepEqual(mapped, mapping(input({
    ...fixture, execution_id: 'changed', analysis: { ...fixture.analysis, duration_ms: 123 },
  }))[0].json);
  assert.deepEqual(mapped.request, {
    auto_classify: false,
    leads: [{
      linkedin_url: 'https://www.linkedin.com/in/lss-qa-synthetic-guardian',
      full_name: 'LSS QA Synthetic GUARDIAN',
      company: 'Clinica Sintetica Uno',
    }],
  });
  assert.throws(() => mapping(input({
    ...fixture, lead: { ...fixture.lead, source: 'EXTERNAL' },
  })), /LSS_IMPORT_INVALID_FIXTURE/);
});

test('loopback contract mock verifies IDs, replay, duplicates, conflict and auth', async t => {
  const batches = new Map();
  const leads = new Map();
  const token = randomUUID();
  const http = node('Send CRM Import');
  const endpoint = new URL(http.parameters.url);
  assert.equal(endpoint.hostname, 'crm-import-mock');
  assert.equal(http.parameters.genericAuthType, 'httpHeaderAuth');
  assert.equal(http.parameters.options.redirect.redirect.followRedirects, false);
  assert.equal(http.retryOnFail, undefined);
  const mapped = mapping(input(fixture))[0].json;

  const server = createServer(async (req, res) => {
    res.setHeader('Content-Type', 'application/json');
    const reply = (status, body) => {
      res.statusCode = status;
      res.end(JSON.stringify(body));
    };
    if (req.method !== 'POST' || req.url !== '/v1/linkedin-sourcing/leads/import/service') {
      return reply(404, {});
    }
    if (req.headers['x-linkedin-import-token'] !== token) return reply(401, {});
    const key = req.headers['idempotency-key'];
    if (!key || req.headers['content-type'] !== 'application/json') return reply(400, {});
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const payload = JSON.parse(Buffer.concat(chunks).toString());
    const encoded = JSON.stringify(payload);
    const existing = batches.get(key);
    if (existing) {
      return existing.encoded === encoded
        ? reply(200, { ...existing.body, replay: true })
        : reply(409, {});
    }
    const lead = payload.leads[0];
    const prior = leads.get(lead.linkedin_url);
    if (prior && prior.encoded !== encoded) return reply(409, {});
    const leadId = prior?.id ?? randomUUID();
    const body = {
      batch_id: randomUUID(), contract: 'ALL_OR_NOTHING', atomic: true, replay: false,
      total_imported: 1, successful: prior ? 0 : 1, duplicates: prior ? 1 : 0,
      failed: 0, errors: [], imported_ids: prior ? [] : [leadId],
      items: [{
        index: 0, lead_id: leadId, canonical_url: lead.linkedin_url,
        outcome: prior ? 'DUPLICATE' : 'IMPORTED',
      }],
    };
    leads.set(lead.linkedin_url, { id: leadId, encoded });
    batches.set(key, { encoded, body });
    return reply(200, body);
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));

  const send = async (operation, secret = token) => {
    const response = await fetch(`http://127.0.0.1:${server.address().port}${endpoint.pathname}`, {
      method: http.parameters.method,
      headers: {
        'Content-Type': 'application/json',
        'Idempotency-Key': operation.logical_key,
        'X-LinkedIn-Import-Token': secret,
      },
      body: JSON.stringify(operation.request),
      redirect: 'error',
    });
    return { statusCode: response.status, body: await response.text() };
  };
  const validate = (response, operation = mapped) =>
    receipt(input(response), () => input(operation), { id: 'local-contract-test' })[0].json;
  const first = validate(await send(mapped));
  const replay = validate(await send(mapped));
  assert.equal(first.outcome, 'IMPORTED');
  assert.equal(first.replay, false);
  assert.equal(replay.replay, true);
  assert.equal(replay.batch_id, first.batch_id);
  assert.equal(replay.lead_id, first.lead_id);

  const otherKey = { ...mapped, logical_key: 'lss-qa-other-operation' };
  const duplicate = validate(await send(otherKey), otherKey);
  assert.equal(duplicate.outcome, 'DUPLICATE');
  assert.equal(duplicate.lead_id, first.lead_id);
  assert.notEqual(duplicate.batch_id, first.batch_id);

  const changed = structuredClone(mapped);
  changed.request.leads[0].company += ' changed';
  const conflict = await send(changed);
  const unauthorized = await send(mapped, 'invalid');
  assert.throws(() => validate(conflict), /"code":"CONFLICT".*"replay_allowed":false/);
  assert.throws(() => validate(unauthorized), /"code":"AUTH_REJECTED".*"replay_allowed":false/);
  assert.throws(() => validate({ statusCode: 503 }), /"replay_allowed":true/);
  assert.throws(() => validate({ error: token }), error =>
    /TRANSIENT_OR_UNKNOWN_OUTCOME/.test(error.message) && !error.message.includes(token));
  assert.throws(() => validate({ statusCode: 200, body: JSON.stringify({ batch_id: first.batch_id }) }), /INVALID_RECEIPT/);
  assert.equal(leads.size, 1);
  assert.equal(batches.size, 2);
});
