"""Generate new candidate-only secret references into a private file, without printing values."""
import argparse
import base64
import hashlib
import hmac
import json
import os
import re
from pathlib import Path
import secrets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--baseline-state", type=Path)
    parser.add_argument("--public-auth", type=Path)
    args = parser.parse_args()
    target = args.output
    if bool(args.baseline_state) != bool(args.public_auth):
        parser.error("--baseline-state and --public-auth must be supplied together")
    public_key = None
    if args.baseline_state:
        state = dict(line.split("=", 1) for line in args.baseline_state.read_text().splitlines()
                     if "=" in line and not line.startswith("#"))
        public_key = state.get("QA_AUTH_ANON_KEY", "").strip()
        qa_signing = state.get("QA_JWT_SECRET", "").strip()
        if not public_key or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", public_key):
            raise SystemExit("Missing QA anonymous JWT")
        payload = public_key.split(".")[1]
        try:
            claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        except (ValueError, TypeError):
            raise SystemExit("Invalid QA anonymous JWT") from None
        signed, given = public_key.rsplit(".", 1)
        expected = base64.urlsafe_b64encode(
            hmac.new(qa_signing.encode(), signed.encode(), hashlib.sha256).digest()
        ).decode().rstrip("=")
        if not qa_signing or not hmac.compare_digest(given, expected):
            raise SystemExit("QA anonymous JWT signature does not match QA state")
        if not isinstance(claims, dict) or claims.get("role") != "anon":
            raise SystemExit("The public asset requires a JWT with role anon")
    values = {
        "QA_ATTRIBUTION_AUTHORITY_SECRET": secrets.token_urlsafe(48),
        "QA_ATTRIBUTION_IDENTITY_KEY": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
    }
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as stream:
        for name, value in values.items():
            stream.write(f"{name}={value}\n")
    if args.public_auth:
        fd = os.open(args.public_auth, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
        with os.fdopen(fd, "w") as stream:
            stream.write("window.sistenovoQaAnon = " + json.dumps(public_key) + ";\n")
            stream.flush()
            os.fchmod(stream.fileno(), 0o644)


if __name__ == "__main__":
    main()
