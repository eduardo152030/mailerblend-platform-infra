#!/usr/bin/env python3
"""Create new isolated synthetic LSS env files; never read or modify stable QA secrets."""
import argparse
import os
from pathlib import Path
import secrets
import socket

from mint_qa_anon_jwt import public_config

SECRET_KEYS = (
    "LSS_POSTGRES_ADMIN_PASSWORD", "LSS_CRM_DB_PASSWORD", "LSS_AUTH_DB_PASSWORD",
    "LSS_N8N_DB_PASSWORD", "LSS_N8N_ENCRYPTION_KEY", "LSS_CRM_INGEST_SECRET",
    "LSS_CRM_LINKEDIN_IMPORT_SECRET", "LSS_CRM_JWT_SECRET",
    "LSS_ENRICHMENT_API_TOKEN", "LSS_QA_PROVIDER_KEY",
)
IMAGE_KEYS = (
    "LSS_POSTGRES_IMAGE", "LSS_N8N_IMAGE", "LSS_REDIS_IMAGE", "LSS_NGINX_IMAGE",
    "LSS_GOTRUE_IMAGE", "LSS_MAILPIT_IMAGE", "LSS_CRM_API_IMAGE", "LSS_CRM_UI_IMAGE",
    "LSS_SIGNALS_WORKER_IMAGE", "LSS_MOCK_IMAGE", "LSS_E2E_IMAGE",
)


def write_private(path, values):
    text = "".join(f"{key}={values[key]}\n" for key in sorted(values))
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(text)
    os.chmod(path, 0o600)


def create(root, image_text):
    images = {}
    for line in image_text.splitlines():
        key, separator, value = line.partition("=")
        if not separator or key in images or key not in IMAGE_KEYS or not value:
            raise ValueError("invalid or duplicate runtime image entry")
        images[key] = value
    if set(images) != set(IMAGE_KEYS):
        raise ValueError("incomplete immutable runtime image set")
    integrated = dict(images)
    integrated.update({key: secrets.token_urlsafe(48) for key in SECRET_KEYS})
    integrated.update({
        "LSS_PROVIDER_MODE": "qa",
        "LSS_MOCK_PROVIDER_BASE_URL": "http://mock-providers:8080",
        "LSS_QA_GOOGLE_PLACES_BASE_URL": "http://mock-providers:8080/v1/google-places",
        "LSS_QA_PAGESPEED_URL": "http://mock-providers:8080/v1/pagespeed",
    })
    rehearsal = {"LSS_POSTGRES_IMAGE": images["LSS_POSTGRES_IMAGE"],
                 "LSS_REHEARSAL_PASSWORD": secrets.token_urlsafe(48)}
    write_private(root / "lss-integrated.env", integrated)
    fd = os.open(root / "lss-runtime-auth.js", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w") as stream:
        stream.write(public_config(integrated["LSS_CRM_JWT_SECRET"]))
    rehearsal_path = root / "lss-rehearsal.env"
    if not rehearsal_path.exists():
        write_private(rehearsal_path, rehearsal)
    return sorted(integrated), sorted(rehearsal)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    if not args.execute or socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("Refusing runtime secret creation outside authorized CT637 --execute")
    root = Path("/opt/lss-qa")
    create(root, (root / "distribution/runtime-images.env").read_text())
    print("Created separate private integrated/rehearsal env files; values withheld.")


if __name__ == "__main__":
    main()
