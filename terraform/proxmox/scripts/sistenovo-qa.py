#!/usr/bin/env python3
"""Operate only the dedicated, synthetic Sistenovo QA Compose project."""
import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "services/infra-composable-crm/compose/sistenovo-qa/compose.yml"
PROJECT = "sistenovo-crm-qa"
ACCOUNTS = {"operator": "operator-qa@example.com", "admin": "admin-qa@example.com"}


def token(key, role):
    def b64(value):
        return base64.urlsafe_b64encode(value).decode().rstrip("=")

    claims = {"role": role, "aud": role, "exp": int(time.time()) + (3600 if role == "service_role" else 86400 * 30)}
    data = b64(b'{"alg":"HS256","typ":"JWT"}') + "." + b64(json.dumps(claims).encode())
    return data + "." + b64(hmac.digest(key.encode(), data.encode(), hashlib.sha256))


def config(path):
    if path.stat().st_mode & 0o077:
        raise SystemExit("State file must have mode 0600")
    values = {}
    for line in path.read_text().splitlines():
        key, separator, value = line.partition("=")
        if not separator or not re.fullmatch(r"QA_[A-Z_]+", key) or not re.fullmatch(r"[\w.:/-]+", value):
            raise SystemExit("Unexpected state file entry")
        values[key] = value
    validate_origin(values["QA_CRM_ORIGIN"])
    return values


def validate_origin(origin):
    url = urlsplit(origin)
    if (url.scheme != "https" or not re.fullmatch(r"qa-[a-z0-9-]+\.[a-z0-9.-]+", url.hostname or "")
            or url.netloc != url.hostname or url.path or url.query or url.fragment):
        raise SystemExit("Use a dedicated HTTPS QA origin without a path")


def compose(path, *args):
    return subprocess.run(
        ["docker", "compose", "-p", PROJECT, "-f", str(COMPOSE), "--env-file", str(path), *args],
        env={key: value for key, value in os.environ.items() if not key.startswith("QA_")},
        check=True,
    )


def initialize(path, origin):
    validate_origin(origin)
    values = {name: secrets.token_hex(32) for name in (
        "QA_DB_PASSWORD", "QA_AUTH_DB_PASSWORD", "QA_APP_DB_PASSWORD", "QA_JWT_SECRET",
        "QA_INGEST_SECRET", "QA_OPERATOR_PASSWORD", "QA_ADMIN_PASSWORD",
    )}
    values["QA_CRM_ORIGIN"] = origin
    values["QA_AUTH_ANON_KEY"] = token(values["QA_JWT_SECRET"], "anon")
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as handle:
        handle.writelines(f"{key}={value}\n" for key, value in values.items())


def request(path, method="GET", data=None, bearer=None):
    headers = {"Content-Type": "application/json"}
    if bearer:
        headers["Authorization"] = "Bearer " + bearer
    req = Request("http://127.0.0.1:18095" + path, json.dumps(data).encode() if data else None, headers, method=method)
    with urlopen(req, timeout=8) as response:
        return json.load(response)


def seed_users(values):
    admin = token(values["QA_JWT_SECRET"], "service_role")
    existing = request("/auth/v1/admin/users", bearer=admin)["users"]
    by_email = {user["email"]: user for user in existing}
    for role, email in ACCOUNTS.items():
        metadata = {"crm_role": "admin"} if role == "admin" else {"project_roles": {"form_entries": "viewer"}}
        payload = {"email": email, "password": values[f"QA_{role.upper()}_PASSWORD"],
                   "email_confirm": True, "app_metadata": metadata}
        user = by_email.get(email)
        route = "/auth/v1/admin/users" + ("/" + user["id"] if user else "")
        request(route, "PUT" if user else "POST", payload, admin)
    print("Synthetic operator and admin ready")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "up", "stop", "users", "check", "evidence", "reset", "down"])
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--origin")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--confirm-reset")
    args = parser.parse_args()
    path = args.state.resolve()
    if args.command == "init":
        initialize(path, args.origin or "")
        return
    values = config(path)
    if args.command == "up":
        compose(path, "config", "--quiet")
        compose(path, "up", "-d", "--build", "--wait")
    elif args.command in {"stop", "down"}:
        compose(path, args.command)
    elif args.command == "reset":
        if args.confirm_reset != PROJECT:
            raise SystemExit(f"Reset requires --confirm-reset {PROJECT}")
        compose(path, "down", "--volumes")
        compose(path, "up", "-d", "--wait")
    elif args.command == "users":
        seed_users(values)
    else:
        results = {"crmapi": request("/_svc/ready"), "gotrue": request("/auth/v1/health")}
        if args.command == "evidence":
            if args.output is None:
                raise SystemExit("evidence requires --output")
            with args.output.open("x") as handle:
                json.dump(results, handle, indent=2)
        else:
            print(json.dumps(results))


if __name__ == "__main__":
    main()
