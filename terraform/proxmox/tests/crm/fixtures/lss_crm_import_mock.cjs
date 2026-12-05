const { createServer } = require('node:http');
const { randomUUID } = require('node:crypto');

function createImportMock(token) {
  if (!token) throw new Error('A disposable mock token is required');
  const batches = new Map();
  const leads = new Map();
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
    let size = 0;
    for await (const chunk of req) {
      size += chunk.length;
      if (size <= 65536) chunks.push(chunk);
    }
    if (size > 65536) return reply(413, {});
    let payload;
    try {
      payload = JSON.parse(Buffer.concat(chunks).toString());
    } catch {
      return reply(400, {});
    }
    const candidate = payload?.leads?.[0];
    const syntheticUrl = /^https:\/\/www\.linkedin\.com\/in\/lss-qa-synthetic-(guardian|motor|fortaleza)$/;
    if (payload?.auto_classify !== false || !Array.isArray(payload.leads) ||
        payload.leads.length !== 1 || typeof candidate?.linkedin_url !== 'string' ||
        !syntheticUrl.test(candidate.linkedin_url) || typeof candidate.full_name !== 'string' ||
        typeof candidate.company !== 'string') {
      return reply(400, {});
    }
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
  return { server, leads, batches };
}

module.exports = { createImportMock };

if (require.main === module) {
  const { server } = createImportMock(process.env.LSS_CRM_IMPORT_MOCK_TOKEN);
  server.listen(8080, '127.0.0.1', () => {
    process.stdout.write('LSS CRM mock listening on 127.0.0.1:8080\n');
  });
}
