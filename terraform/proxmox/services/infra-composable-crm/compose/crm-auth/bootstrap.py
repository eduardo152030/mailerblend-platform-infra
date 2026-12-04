"""Provision the single production CRM operator through the private GoTrue API."""
import base64
from datetime import datetime, timezone
import hashlib
import hmac
import ipaddress
import json
import socket
import subprocess
import sys
import time
import urllib.request

issuer = "https://infra-svc01.mailerblend.com/auth/v1"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


DIRECT = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())


def ct639_base():
    if socket.gethostname() != "infra-auth":
        raise SystemExit("Run CT639 operator provisioning in the verified guest")
    address = subprocess.check_output([
        "docker", "inspect", "--format",
        '{{with index .NetworkSettings.Networks "infra-auth_default"}}{{.IPAddress}}{{end}}',
        "infra-auth-auth-1",
    ], text=True, timeout=5).strip()
    ip = ipaddress.IPv4Address(address)
    if not ip.is_private or ip.is_loopback:
        raise SystemExit("Unexpected GoTrue address")
    return f"http://{ip}:9999"


def b64(value):
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def sign(key, role, duration):
    claims = {"role": role, "iss": issuer, "exp": int(time.time()) + duration}
    prefix = b64(b'{"alg":"HS256","typ":"JWT"}') + "." + b64(json.dumps(claims).encode())
    mac = hmac.new(key.encode(), prefix.encode(), hashlib.sha256).digest()
    return prefix + "." + b64(mac)


def request(base, path, payload=None, authorization=None):
    headers = {"Content-Type": "application/json"}
    if authorization:
        headers["Authorization"] = f"Bearer {authorization}"
    encoded = json.dumps(payload).encode() if payload is not None else None
    with DIRECT.open(urllib.request.Request(base + path, encoded, headers), timeout=10) as response:
        return json.load(response)


def operator_accounts(base, email, authorization):
    users = []
    observed = set()
    for page in range(1, 1001):
        batch = request(base, f"/admin/users?per_page=50&page={page}", authorization=authorization)["users"]
        for user in batch:
            if user["id"] in observed:
                raise SystemExit("Unexpected GoTrue pagination")
            observed.add(user["id"])
            if user["email"] == email:
                users.append(user)
        if len(batch) < 50:
            if len(users) != 1:
                raise SystemExit("Expected exactly one migrated operator")
            return users
    raise SystemExit("GoTrue operator lookup exceeded the reviewed account range")



def reconcile(config, *, base, dry_run=False):
    auth = sign(config["CRM_AUTH_JWT_SECRET"], "service_role", 120)
    email = config["email"]
    users = operator_accounts(base, email, auth)
    if users:
        if len(users) != 1 or users[0]["email"] != email:
            raise SystemExit("Unexpected pre-existing GoTrue accounts")
        user = users[0]
        blocked = user.get("banned_until")
        if blocked and datetime.fromisoformat(blocked.replace("Z", "+00:00")) > datetime.now(timezone.utc):
            raise SystemExit("Existing operator is disabled")
        if user.get("app_metadata", {}).get("crm_role") != "admin":
            raise SystemExit("Existing operator lacks the approved role")
    if dry_run:
        print(f"Dry-run: altas={int(not users)}, bajas=0, cambios de rol=0")
        return
    result = request(base, "/token?grant_type=password", {"email": email, "password": config["password"]})
    if result["user"]["app_metadata"].get("crm_role") != "admin":
        raise SystemExit("Missing operator grants")
    claims = json.loads(base64.urlsafe_b64decode(result["access_token"].split(".")[1] + "==="))
    if claims.get("iss") != issuer:
        raise SystemExit("Unexpected GoTrue token issuer")
    print("Migrated administrator login verified.")


def main():
    config = json.load(sys.stdin)
    key = config["CRM_AUTH_JWT_SECRET"]
    if sys.argv[1:] == ["public-key"]:
        print(sign(key, "anon", 365 * 24 * 3600))
        return
    args = sys.argv[1:]
    if args not in ([], ["--dry-run"], ["--ct639"], ["--ct639", "--dry-run"]):
        raise SystemExit("Unknown bootstrap mode")
    base = ct639_base()
    reconcile(config, base=base, dry_run="--dry-run" in args)


if __name__ == "__main__":
    main()
