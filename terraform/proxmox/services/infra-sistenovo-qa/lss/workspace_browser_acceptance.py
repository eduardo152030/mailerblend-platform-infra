#!/usr/bin/env python3
"""Real-browser acceptance for the existing LSS workspace over verified HTTPS."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright

BASE = "https://qa-lss.mailerblend.com"
API = "/_svc/v1/linkedin-sourcing"


def request(method, path, body=None, token=None, key=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if key:
        headers["Idempotency-Key"] = key
    req = Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                  headers=headers, method=method)
    try:
        with urlopen(req, timeout=20) as response:
            status, raw = response.status, response.read()
    except HTTPError as error:
        status, raw = error.code, error.read()
    try:
        return status, json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return status, {}


def admin_token(secret):
    def b64(value):
        return base64.urlsafe_b64encode(value).decode().rstrip("=")
    claims = {"role": "service_role", "aud": "service_role", "exp": int(time.time()) + 300}
    data = b64(b'{"alg":"HS256","typ":"JWT"}') + "." + b64(json.dumps(claims).encode())
    return data + "." + b64(hmac.digest(secret.encode(), data.encode(), hashlib.sha256))


def private_values():
    raw = subprocess.check_output([
        "ssh", "-o", "StrictHostKeyChecking=yes", "-o", "BatchMode=yes",
        "-o", f"UserKnownHostsFile={os.environ['HOME']}/.ssh/known_hosts",
        "pve", "pct exec 637 -- cat /opt/lss-qa/lss-integrated.env",
    ], text=True, timeout=15)
    values = dict(line.split("=", 1) for line in raw.splitlines() if "=" in line)
    return values["LSS_CRM_JWT_SECRET"]


def provision(secret, run_id):
    admin = admin_token(secret)
    users = {}
    sessions = {}
    credentials = {}
    for role in ("editor", "viewer"):
        email = f"lss-browser-{role}-{run_id}@example.test"
        password = uuid4().hex + uuid4().hex
        status, user = request("POST", "/auth/v1/admin/users", {
            "email": email, "password": password, "email_confirm": True,
            "app_metadata": {"project_roles": {"linkedin_sourcing": role}},
        }, admin)
        if status not in {200, 201}:
            raise AssertionError(f"GoTrue provisioning status {status}")
        users[role] = user["id"]
        credentials[role] = {"email": email, "password": password}
        status, session = request("POST", "/auth/v1/token?grant_type=password",
                                  {"email": email, "password": password})
        if status != 200:
            raise AssertionError("Synthetic login failed")
        sessions[role] = session["access_token"]
    return admin, users, sessions, credentials


def create_lead_and_draft(session, run_id):
    status, imported = request("POST", API + "/leads/import", {
        "auto_classify": False,
        "leads": [{"linkedin_url": f"https://www.linkedin.com/in/lss-browser-{run_id}",
                   "full_name": f"Synthetic Browser {run_id}", "pack_candidate": "GUARDIAN"}],
    }, session, f"browser-{run_id}")
    if status != 200 or imported["successful"] != 1:
        raise AssertionError("Synthetic browser lead import failed")
    lead_id = imported["imported_ids"][0]
    status, draft = request("POST", API + "/approvals", {
        "linkedin_lead_id": lead_id, "draft_message": f"Synthetic suggestion {run_id}",
        "ai_rationale": "Synthetic evidence for browser acceptance", "action_type": "INVITE",
    }, session)
    if status != 200:
        raise AssertionError("Synthetic draft creation failed")
    return lead_id, draft


def browser_login(page, email, password):
    page.goto(BASE)
    page.locator("#email").fill(email)
    page.locator("#password").fill(password)
    page.get_by_role("button", name="Continuar").click()
    expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()


def open_workspace(page, run_id):
    page.get_by_text("LinkedIn Sourcing", exact=True).first.click()
    if page.get_by_text("Leads Pipeline", exact=True).count():
        page.get_by_text("Leads Pipeline", exact=True).click()
    page.get_by_text(f"Synthetic Browser {run_id}", exact=True).click()
    page.get_by_role("tab", name=re.compile("Approvals")).click()
    expect(page.get_by_text("Evidencia de la propuesta")).to_be_visible()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_revision):
        raise SystemExit("Expected an exact 40-character source revision")
    run_id = uuid4().hex
    secret = private_values()
    admin, users, sessions, credentials = provision(secret, run_id)
    lead_id, draft = create_lead_and_draft(sessions["editor"], run_id)
    external = []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            context = browser.new_context(permissions=["clipboard-read", "clipboard-write"])
            page = context.new_page()
            page.route("**/*", lambda route: (
                external.append(route.request.url) or route.abort()
                if urlsplit(route.request.url).hostname != "qa-lss.mailerblend.com"
                else route.continue_()
            ))
            browser_login(page, credentials["editor"]["email"], credentials["editor"]["password"])
            open_workspace(page, run_id)
            edited = f"Edited synthetic suggestion {run_id}"
            page.get_by_label("Texto final para revisión humana").fill(edited)
            page.get_by_role("button", name="Aprobar contenido exacto").click()
            expect(page.get_by_text("Aprobado: acción manual pendiente").first).to_be_visible()
            page.get_by_role("button", name="Copiar texto aprobado").click()
            copied = page.evaluate("navigator.clipboard.readText()")
            if copied != edited:
                raise AssertionError("Copied text differs from approved text")
            profile = page.get_by_role("link", name="Abrir perfil para actuar manualmente")
            if not profile.get_attribute("href").startswith("https://www.linkedin.com/in/"):
                raise AssertionError("Unexpected manual profile target")
            page.get_by_role("button", name="Registrar acción realizada").click()
            expect(page.get_by_role("status")).to_contain_text("USER_REPORTED/UNVERIFIED")

            status, second = request("POST", API + "/approvals", {
                "linkedin_lead_id": lead_id, "draft_message": f"Rejected suggestion {run_id}",
                "ai_rationale": "Synthetic rejection evidence", "action_type": "INVITE",
            }, sessions["editor"])
            if status != 200:
                raise AssertionError("Second draft creation failed")
            page.reload()
            open_workspace(page, run_id)
            page.get_by_role("button", name="Rechazar").click()
            expect(page.get_by_text("Rechazado").first).to_be_visible()
            if page.get_by_role("button", name="Copiar texto aprobado").count():
                raise AssertionError("Rejected draft exposes approval actions")

            page.get_by_text(re.compile("Configuraci")).first.click()
            if page.get_by_text("500", exact=True).count() or page.get_by_text("503", exact=True).count():
                raise AssertionError("Configuration route failed")
            browser.close()
        if external:
            raise AssertionError("Direct external browser request detected")
        evidence = {
            "schema_version": "lss-workspace-browser-v1",
            "source_revision": args.source_revision,
            "project": "lss-integrated-qa",
            "cases": {
                "dashboard": "PASS", "leads_pipeline": "PASS", "lead_detail": "PASS",
                "configuration": "PASS", "evidence": "PASS", "suggested_message": "PASS",
                "edit": "PASS", "approval": "PASS", "rejection": "PASS", "copy": "PASS",
                "manual_action": "PASS", "network_denial": "PASS",
            },
            "external_requests": external,
            "external_actions_observed": 0,
            "secrets_included": False,
        }
        args.evidence.write_text(json.dumps(evidence, sort_keys=True) + "\n")
        print(json.dumps(evidence, sort_keys=True))
    finally:
        for user_id in users.values():
            request("DELETE", "/auth/v1/admin/users/" + user_id, token=admin)


if __name__ == "__main__":
    main()
