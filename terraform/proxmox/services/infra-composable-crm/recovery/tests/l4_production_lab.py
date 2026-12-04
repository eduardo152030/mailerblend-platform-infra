"""Production consent integration with synthetic inputs and loopback transport only."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import subprocess
from tempfile import TemporaryDirectory

import qa_pitr as lab


def verify(args, root):
    db = lab.Cluster(root, "l4", lab.free_port())
    api = lab.free_port()
    gateway = lab.free_port()
    authority = secrets.token_urlsafe(32)
    ingest = secrets.token_urlsafe(32)
    common = {"CRM_ATTRIBUTION_AUTHORITY_SECRET": authority, "CRM_INGEST_SECRET": ingest}
    shutil.copyfile(args.lambda_bundle, root / "lead-handler.mjs")
    transport = root / "transport.mjs"
    transport.write_text(f"""
import {{ createServer }} from 'node:http';
const requestLocal = globalThis.fetch;
globalThis.fetch = (input, options) => {{
  const url = new URL(input);
  if (url.origin !== 'https://infra-svc01.mailerblend.com' || !url.pathname.startsWith('/_svc/v1/intake/')) {{
    throw Error('Egress blocked');
  }}
  return requestLocal(new URL(url.pathname.slice(5),'http://127.0.0.1:{api}'), options);
}};
const {{ handler }} = await import('./lead-handler.mjs');
createServer(async (req, res) => {{
  if (req.method !== 'POST' || !/^\\/api\\/leads\\/(submit|reconciliation\\/(bootstrap|receipt|withdraw))$/.test(req.url)) {{
    res.writeHead(404).end();
    return;
  }}
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  const answer = await handler({{ path: req.url, httpMethod: req.method, headers: req.headers,
    body: Buffer.concat(chunks).toString(), requestContext: {{ identity: {{ sourceIp: '127.0.0.1' }} }} }});
  res.writeHead(answer.statusCode, answer.headers).end(answer.body);
}}).listen({gateway}, '127.0.0.1');
""")
    try:
        lab.initialize(db)
        schemas = lab.CRM / "database-schemas"
        for name in ("23_offline_conversions_phase4a.sql", "27_l4_consent_compatibility.sql"):
            lab.require([lab.PG / "psql", *db.params(), "-d", lab.DB, "-v", "ON_ERROR_STOP=1",
                         "-f", schemas / name])
        api_env = common | {
            "PYTHONPATH": str(lab.CRM / "api"), "CRM_ATTRIBUTION_PROFILE": "production",
            "CRM_ATTRIBUTION_SCOPE": "sistenovo-production", "CRM_ATTRIBUTION_V1_ENABLED": "1",
            "CRM_ATTRIBUTION_IDENTITY_KEY": lab.KEY, "CRM_FORM_NOTIFICATIONS_ENABLED": "0",
            "CRM_DB_DSN": f"postgresql://{lab.USER}@/{lab.DB}?host={db.socket}&port={db.port}",
        }
        gateway_env = common | {
            "API_ENV": "prod", "CRM_API_BASE": "https://infra-svc01.mailerblend.com/_svc",
            "SISTENOVO_PRODUCTION_CONSENT_V1": "true", "LEADS_ALLOWED_ORIGINS": "https://www.sistenovo.es",
            "EMAIL_NOTIFICATIONS_ENABLED": "false",
        }
        with lab.process([os.sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1",
                          "--port", str(api), "--no-access-log"], api_env, api):
            with lab.process(["node", str(transport)], gateway_env, gateway):
                browser = Path(__file__).with_name("l4_consent_browser.mjs")
                env = lab.SAFE_ENV | {"L4_LOOPBACK_GATEWAY": f"http://127.0.0.1:{gateway}",
                                      "QA_PLAYWRIGHT_MODULE": args.playwright.resolve().as_uri(),
                                      "QA_CHROMIUM": str(args.chromium.resolve())}
                subprocess.run(["node", browser, args.web_dist.resolve()], env=env, check=True, timeout=160)
        assert db.psql("""
            SELECT (SELECT count(*) FROM webform_intake_receipts),
                   (SELECT count(*) FROM webform_ads_suppression),
                   (SELECT count(*) FROM webform_original_identity),
                   (SELECT count(*) FROM webform_ads_evidence),
                   (SELECT count(*) FROM webform_attribution WHERE redacted_at IS NOT NULL),
                   (SELECT count(*) FROM oportunidades)
        """) == "3|2|0|0|2|3"
        print("Chromium → production Lambda → CRM → PostgreSQL: receipts preserved and two withdrawals applied")
    finally:
        db.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("pg-bin", "lambda-bundle", "web-dist", "playwright", "chromium"):
        parser.add_argument("--" + option, type=Path, required=True)
    parsed = parser.parse_args()
    lab.PG = parsed.pg_bin.resolve(strict=True)
    with TemporaryDirectory(prefix="sistenovo-l4-production-lab-") as directory:
        verify(parsed, Path(directory))
