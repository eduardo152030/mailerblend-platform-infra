"""Start the synthetic browser acceptance lab from source artifacts, without existing data."""
import argparse
import os
from pathlib import Path
import secrets
import shutil
import tempfile

import qa_pitr as lab


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local-synthetic-only", required=True, action="store_true")
    for option in ("pg-bin", "lambda-bundle", "web-dist", "playwright-module", "chromium"):
        parser.add_argument("--" + option, required=True, type=Path)
    args = parser.parse_args()
    lab.PG = args.pg_bin.resolve(strict=True)
    assert " 16." in lab.require([lab.PG / "postgres", "--version"])
    tests = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix="crm-browser-", dir="/tmp") as workdir:
        root = Path(workdir)
        shutil.copyfile(args.lambda_bundle.resolve(strict=True), root / "lead-handler.mjs")
        cert, key = root / "cert.pem", root / "key.pem"
        lab.require(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                     "-subj", "/CN=qa-local.example.test", "-addext", "subjectAltName=DNS:qa-local.example.test",
                     "-keyout", key, "-out", cert])
        src = lab.Cluster(root, "browser", 54835)
        jwt = secrets.token_urlsafe(32)
        try:
            lab.initialize(src)
            settings = {"CRM_AUTH_ENABLED": "1", "CRM_AUTH_JWT_SECRET": jwt,
                        "CRM_AUTH_ISSUER": "https://auth.example.test"}
            with lab.ingress(root, src, settings) as (gateway, api):
                with lab.process(["node", str(tests / "qa_preview.mjs"), str(args.web_dist.resolve(strict=True)),
                                  str(cert), str(key)], {}, 8443):
                    env = lab.SAFE_ENV | {
                        "PG_BIN": str(lab.PG), "QA_PG_SOCKET": str(src.socket), "QA_PG_PORT": str(src.port),
                        "QA_PG_DATABASE": lab.DB, "QA_PG_USER": lab.USER,
                        "QA_GATEWAY_PORT": str(gateway), "QA_CRM_PORT": str(api),
                        "QA_LOCAL_CERT": str(cert), "QA_PLAYWRIGHT_MODULE": args.playwright_module.resolve().as_uri(),
                        "QA_CHROMIUM": str(args.chromium.resolve(strict=True)), "QA_PYTHON": os.sys.executable,
                        "QA_CRM_JWT": jwt, "PYTHONPATH": str(lab.CRM / "api"),
                    }
                    import subprocess
                    subprocess.run(["node", tests / "qa_producer.mjs"], env=env, check=True, timeout=180)
        finally:
            src.stop()
