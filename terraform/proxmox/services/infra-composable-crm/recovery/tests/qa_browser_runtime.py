"""Start the synthetic browser acceptance lab from source artifacts, without existing data."""
import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import tempfile
from urllib.error import HTTPError
from urllib.request import Request

import qa_pitr as lab


def route_status(port, path, headers=None, body=None):
    request = Request(f"http://127.0.0.1:{port}{path}", data=body, headers=headers or {})
    try:
        with lab.HTTP.open(request, timeout=5) as response:
            return response.status
    except HTTPError as error:
        return error.code


def check_proxy(root, nginx, gateway, api, secret, origin):
    proxy_port, preview_port = lab.free_port(), lab.free_port()
    browser = (lab.CRM / "compose/sistenovo-qa/proxy.conf").read_text()
    browser = browser.replace("listen 8080;", f"listen 127.0.0.1:{proxy_port};")
    for remote in ("api:8080", "ui:8080", "auth:9999"):
        browser = browser.replace(remote, f"127.0.0.1:{api}")
    preview = (lab.QA / "preview.conf").read_text().replace("listen 8080;", f"listen 127.0.0.1:{preview_port};")
    preview = preview.replace("lead-gateway:8080", f"127.0.0.1:{gateway}")
    config = root / "nginx.conf"
    (root / "logs").mkdir()
    temp_paths = " ".join(f"{kind}_temp_path {root}/{kind};"
                          for kind in ("client_body", "proxy", "fastcgi", "uwsgi", "scgi"))
    config.write_text(f"pid {root}/nginx.pid; error_log stderr; events {{}} "
                      f"http {{ access_log off; {temp_paths} {browser} {preview} }}")
    validation = lab.run([nginx, "-t", "-p", str(root), "-c", str(config)])
    if validation.returncode:
        raise RuntimeError(validation.stderr.strip())
    with lab.process([nginx, "-p", str(root), "-c", str(config), "-g", "daemon off;"], {}, proxy_port):
        private = "/v1/intake/internal/attribution/bootstrap"
        authorized = {"Content-Type": "application/json", "X-Attribution-Authority-Secret": secret}
        unauthorized = authorized | {"X-Attribution-Authority-Secret": "synthetic-invalid"}
        assert route_status(api, private, authorized, b"{}") == 200
        assert route_status(api, private, unauthorized, b"{}") == 404
        assert route_status(proxy_port, "/_svc/health") == 200
        for path in ("/_svc" + private, "/_svc//v1/intake/internal/attribution/bootstrap",
                     "/_svc/v1/%69ntake/internal/attribution/bootstrap", "/_svc/v1/a/../intake/internal/attribution/bootstrap"):
            assert route_status(proxy_port, path, authorized, b"{}") == 404
        for route in ("submit", "reconciliation/bootstrap", "reconciliation/receipt"):
            assert route_status(preview_port, "/api/leads/" + route, {"Origin": origin}) == 405
        def preview_post(route, data):
            req = Request(f"http://127.0.0.1:{preview_port}/api/leads/{route}", json.dumps(data).encode(),
                          {"Content-Type": "application/json", "Origin": origin})
            with lab.HTTP.open(req, timeout=5) as response:
                assert "connect-src 'self'" in response.headers["Content-Security-Policy"]
                return json.load(response)
        reference = preview_post("reconciliation/bootstrap", {})
        lookup = preview_post("reconciliation/receipt", {
            "submission_id": reference["submission_id"], "capability": reference["capability"],
        })
        assert lookup == {"kind": "NOT_CONCLUSIVE"}
        print("nginx: normalized private paths denied, private auth 200/404, public receipt status only, CSP self")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-synthetic-only", required=True, action="store_true")
    for option in ("pg-bin", "lambda-bundle", "web-dist", "playwright-module", "chromium"):
        parser.add_argument("--" + option, required=True, type=Path)
    parser.add_argument("--ct637-origin", action="store_true")
    parser.add_argument("--nginx", type=Path)
    args = parser.parse_args()
    origin = "https://qa-web.mailerblend.com" if args.ct637_origin else lab.ORIGIN
    hostname = origin.split("//", 1)[1].split(":", 1)[0]
    lab.PG = args.pg_bin.resolve(strict=True)
    assert " 16." in lab.require([lab.PG / "postgres", "--version"])
    tests = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="crm-browser-", dir="/tmp") as workdir:
        root = Path(workdir)
        shutil.copyfile(args.lambda_bundle.resolve(strict=True), root / "lead-handler.mjs")
        cert, key = root / "cert.pem", root / "key.pem"
        lab.require(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                     "-subj", f"/CN={hostname}", "-addext", f"subjectAltName=DNS:{hostname}",
                     "-keyout", key, "-out", cert])
        src = lab.Cluster(root, "browser", 54835)
        jwt = secrets.token_urlsafe(32)
        try:
            lab.initialize(src)
            settings = {"CRM_AUTH_ENABLED": "1", "CRM_AUTH_JWT_SECRET": jwt,
                        "CRM_AUTH_ISSUER": "https://auth.example.test"}
            if args.ct637_origin:
                src.psql("CREATE ROLE postgres SUPERUSER NOLOGIN; CREATE ROLE crm_qa LOGIN NOINHERIT; "
                         "CREATE ROLE crm_auth LOGIN NOINHERIT; GRANT USAGE ON SCHEMA public, crm_notifications TO crm_qa; "
                         "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public, crm_notifications TO crm_qa")
                src.psql("SET ROLE postgres; " + (lab.QA / "20-qa-receipt-grants.sql").read_text())
                src.psql("SET ROLE postgres; " + (lab.QA / "26-qa-attribution-grants.sql").read_text())
                assert src.psql("SELECT has_table_privilege('crm_qa','webform_original_identity','SELECT'), "
                                "has_table_privilege('crm_qa','webform_original_identity','INSERT'), "
                                "has_table_privilege('crm_auth','webform_attribution_attempts','SELECT'), "
                                "has_table_privilege('crm_qa_fixture','webform_original_identity','SELECT')") == "f|t|f|t"
                settings["CRM_DB_DSN"] = f"postgresql://crm_qa@/{lab.DB}?host={src.socket}&port={src.port}"
                print("QA grants: CRM writer cannot select ciphertext, auth cannot see attempts, fixture role can resolve protected identity")

            secret = secrets.token_urlsafe(32)
            with lab.ingress(root, src, settings, origin=origin, authority_secret=secret) as (gateway, api):
                if args.nginx:
                    check_proxy(root, args.nginx.resolve(strict=True), gateway, api, secret, origin)
                with lab.process(["node", str(tests / "qa_preview.mjs"), str(args.web_dist.resolve(strict=True)),
                                  str(cert), str(key)], {}, 8443):
                    env = lab.SAFE_ENV | {
                        "PG_BIN": str(lab.PG), "QA_PG_SOCKET": str(src.socket), "QA_PG_PORT": str(src.port),
                        "QA_PG_DATABASE": lab.DB, "QA_PG_USER": lab.USER,
                        "QA_GATEWAY_PORT": str(gateway), "QA_CRM_PORT": str(api),
                        "QA_BROWSER_ORIGIN": origin, "QA_LOCAL_CERT": str(cert), "QA_PLAYWRIGHT_MODULE": args.playwright_module.resolve().as_uri(),
                        "QA_CHROMIUM": str(args.chromium.resolve(strict=True)), "QA_PYTHON": os.sys.executable,
                        "QA_CRM_JWT": jwt, "PYTHONPATH": str(lab.CRM / "api"),
                    }
                    import subprocess
                    subprocess.run(["node", tests / "qa_producer.mjs"], env=env, check=True, timeout=180)
        finally:
            src.stop()
