#!/usr/bin/env python3
"""Provision a dedicated LSS import credential without logging or changing others."""
import argparse
import json
import os
from pathlib import Path
import secrets
import socket


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.execute or socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("Refusing LSS credential provisioning outside CT637")
    if args.output.exists():
        raise SystemExit("Refusing to overwrite an existing LSS import credential")
    fd = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(f"LSS_CRM_LINKEDIN_IMPORT_SECRET={secrets.token_urlsafe(48)}\n")
    print(json.dumps({"result": "PASS", "dedicated_lss_credential_created": True,
                      "generic_ingest_preserved": True, "secret_logged": False}))


if __name__ == "__main__":
    main()
