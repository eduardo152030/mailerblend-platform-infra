"""Verify claims and account continuity against the isolated CT639 GoTrue."""
import base64
import ipaddress
import json
import secrets
import socket
import subprocess
import sys
import time
from urllib.request import build_opener, ProxyHandler
from uuid import UUID

from fastapi import HTTPException
from crm_access import require_linkedin_editor, validate_gotrue_token
from recovery import admin_token, CaptureRedirect, send


DIRECT = build_opener(ProxyHandler({}), CaptureRedirect()).open


def request(url, *args, **kwargs):
    return send(url, *args, opener=DIRECT, **kwargs)


def claims(session):
    payload = session["access_token"].split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))


def main():
    if socket.gethostname() != "infra-auth" or len(sys.argv) != 1:
        raise ValueError("Run without arguments inside the verified CT639 guest")
    address = subprocess.check_output([
        "docker", "inspect", "--format",
        '{{with index .NetworkSettings.Networks "infra-auth_default"}}{{.IPAddress}}{{end}}',
        "infra-auth-auth-1",
    ], text=True).strip()
    host = ipaddress.IPv4Address(address)
    if not host.is_private or host.is_loopback:
        raise ValueError("Expected the private infra-auth Docker address")
    base = f"http://{host}:9999"
    key = sys.stdin.buffer.read().strip()
    admin = admin_token(key)
    email = f"compat187.{secrets.token_hex(8)}@example.test"
    password = secrets.token_urlsafe(32)
    grants = {"project_roles": {"form_entries": "editor", "linkedin_sourcing": "viewer"}}
    account = {"email": email, "password": password, "email_confirm": True, "app_metadata": grants}
    status, created, _ = request(base + "/admin/users", "POST", account, admin)
    assert status in (200, 201), status
    user_id = str(UUID(created["id"]))
    try:
        verify(base, account, user_id, grants, key.decode())
    finally:
        status, _, _ = request(base + "/admin/users/" + user_id, "DELETE", token=admin_token(key))
        assert status in (200, 204), status


def expect_http_error(status, operation, *args, **kwargs):
    try:
        operation(*args, **kwargs)
    except HTTPException as error:
        assert error.status_code == status
    else:
        raise AssertionError(f"Expected CRMAPI HTTP {status}")


def verify(base, account, user_id, grants, key):
    email, password = account["email"], account["password"]
    login = base + "/token?grant_type=password"
    assert request(login, "POST", {"email": email, "password": password + "x"})[0] == 400
    assert request(base + "/signup", "POST", {"email": "signup." + email, "password": password})[0] in (400, 403, 422)
    status, session, _ = request(login, "POST", {"email": email, "password": password})
    assert status == 200 and session["expires_in"] == 120
    original = claims(session)
    assert original["sub"] == user_id
    assert original["iss"] == "http://auth:9999/auth/v1"
    assert original["aud"] == original["role"] == "authenticated"
    assert original["app_metadata"]["project_roles"] == grants["project_roles"]
    assert request(base + "/user", token=session["access_token"])[1]["id"] == user_id
    access = validate_gotrue_token(session["access_token"], key=key, issuer=original["iss"])
    assert str(access.subject) == user_id and not access.is_admin
    assert access.allows_project("form_entries", write=True)
    assert access.allows_project("linkedin_sourcing")
    assert not access.allows_project("smart_management")
    expect_http_error(403, require_linkedin_editor, access)
    expect_http_error(401, validate_gotrue_token, session["access_token"], key=key, issuer="https://invalid.example.test")

    refresh = base + "/token?grant_type=refresh_token"
    status, rotated, _ = request(refresh, "POST", {"refresh_token": session["refresh_token"]})
    assert status == 200 and rotated["refresh_token"] != session["refresh_token"]
    updated = claims(rotated)
    for field in ("sub", "iss", "aud", "role", "app_metadata"):
        assert updated[field] == original[field], field
    assert request(base + "/logout", "POST", {}, rotated["access_token"])[0] == 204
    assert request(refresh, "POST", {"refresh_token": rotated["refresh_token"]})[0] in (400, 401, 403)
    print("PASS: wrong password, closed signup, claims, UUID continuity, rotation and revocation", flush=True)
    print("PASS: CRMAPI verifies signed CT639 JWT, denies wrong issuer and cross-project mutation", flush=True)

    time.sleep(max(0, original["exp"] - time.time() + 2))
    assert request(base + "/user", token=session["access_token"])[0] in (401, 403)
    expect_http_error(401, validate_gotrue_token, session["access_token"], key=key, issuer=original["iss"])
    print("PASS: GoTrue and CRMAPI reject naturally expired access token", flush=True)


if __name__ == "__main__":
    main()
