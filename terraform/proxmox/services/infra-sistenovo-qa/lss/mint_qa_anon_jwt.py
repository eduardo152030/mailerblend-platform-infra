#!/usr/bin/env python3
"""Derive the public GoTrue anon JWT for the isolated QA UI, without logging it."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import socket
import stat
import time


def anon_jwt(secret):
    def encode(value):
        return base64.urlsafe_b64encode(value).decode().rstrip("=")
    now = int(time.time())
    claims = {"role": "anon", "aud": "authenticated",
              "iss": "https://lss-crm.qa.test/auth/v1", "iat": now,
              "exp": now + 365 * 24 * 3600}
    data = encode(b'{"alg":"HS256","typ":"JWT"}') + "." + encode(json.dumps(claims).encode())
    return data + "." + encode(hmac.digest(secret.encode(), data.encode(), hashlib.sha256))


def public_config(secret):
    return f"window.sistenovoQaAnon = {json.dumps(anon_jwt(secret))};\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not args.execute or socket.gethostname() != "infra-sistenovo-qa":
        raise SystemExit("Refusing anon JWT derivation outside isolated CT637")
    source = Path("/opt/lss-qa/lss-integrated.env")
    if stat.S_IMODE(source.stat().st_mode) & 0o077:
        raise SystemExit("Integrated env must remain private")
    values = dict(line.split("=", 1) for line in source.read_text().splitlines() if "=" in line)
    token = public_config(values["LSS_CRM_JWT_SECRET"])
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    fd = os.open(args.output, flags, 0o644)
    with os.fdopen(fd, "w") as stream:
        stream.write(token)
    print(json.dumps({"result": "PASS", "public_runtime_config_written": True,
                      "secret_or_token_logged": False}))


if __name__ == "__main__":
    main()
