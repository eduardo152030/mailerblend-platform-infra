#!/usr/bin/env python3
"""Verify the existing production-parity CRM views in QA with real Chromium."""
import argparse
import json
from pathlib import Path
import re
import shlex
import subprocess
from urllib.parse import urlsplit
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright
from workspace_browser_acceptance import API, BASE, admin_token, private_values, request

REMOTE = r'''
import json,sys,urllib.request,urllib.error
payload=json.load(sys.stdin)
headers={"Content-Type":"application/json"}
if payload.get("token"): headers["Authorization"]="Bearer "+payload["token"]
request=urllib.request.Request("http://auth:9999"+payload["path"],
    data=json.dumps(payload.get("body")).encode() if payload.get("body") is not None else None,
    headers=headers,method=payload["method"])
try:
    with urllib.request.urlopen(request,timeout=15) as response:
        status=response.status; raw=response.read()
except urllib.error.HTTPError as error:
    status=error.code; raw=error.read()
try: body=json.loads(raw) if raw else {}
except json.JSONDecodeError: body={}
print(json.dumps({"status":status,"body":body}))
'''


def internal_request(method, path, body=None, token=None):
    command = ("pct exec 637 -- docker exec -i lss-integrated-qa-crm-api-1 python3 -c "
               + shlex.quote(REMOTE))
    result = subprocess.run([
        "ssh", "-o", "StrictHostKeyChecking=yes", "-o", "BatchMode=yes",
        "-o", f"UserKnownHostsFile={Path.home()}/.ssh/known_hosts", "pve", command,
    ], input=json.dumps({"method": method, "path": path, "body": body, "token": token}),
        capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise AssertionError("Internal GoTrue request failed")
    response = json.loads(result.stdout)
    return response["status"], response["body"]


def provision_internal(secret, run_id):
    admin = admin_token(secret)
    users, sessions, credentials = {}, {}, {}
    try:
        for role in ("editor", "viewer"):
            email = f"lss-visual-{role}-{run_id}@example.test"
            password = uuid4().hex + uuid4().hex
            status, user = internal_request("POST", "/admin/users", {
                "email": email, "password": password, "email_confirm": True,
                "app_metadata": {"project_roles": {"linkedin_sourcing": role}},
            }, admin)
            if status not in {200, 201}:
                raise AssertionError(f"GoTrue provisioning status {status}")
            users[role] = user["id"]
            credentials[role] = {"email": email, "password": password}
            status, session = internal_request("POST", "/token?grant_type=password",
                                               {"email": email, "password": password})
            if status != 200:
                raise AssertionError("Synthetic GoTrue login failed")
            sessions[role] = session["access_token"]
        return admin, users, sessions, credentials
    except Exception:
        for user_id in users.values():
            internal_request("DELETE", "/admin/users/" + user_id, token=admin)
        raise


def wait_loaded(page):
    page.wait_for_load_state("networkidle")
    body = page.locator("body").inner_text()
    for message in ("No se pudieron cargar", "No se pudo cargar", "Error al cargar"):
        if message in body:
            raise AssertionError("CRM data loading error: " + message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--evidence-dir", type=Path, required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_revision):
        raise SystemExit("Expected exact source revision")
    args.evidence_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    run_id = uuid4().hex
    full_name = f"LSS Visual {run_id}"
    secret = private_values()
    admin = None
    users = {}
    try:
        admin, users, sessions, credentials = provision_internal(secret, run_id)
        status, version = request("GET", "/version.json")
        if status != 200 or version.get("revision") != args.source_revision:
            raise AssertionError("Deployed UI revision does not match the reviewed source")
        status, imported = request("POST", API + "/leads/import", {
            "auto_classify": False,
            "leads": [{"linkedin_url": f"https://www.linkedin.com/in/lss-visual-{run_id}",
                       "full_name": full_name, "pack_candidate": "GUARDIAN"}],
        }, sessions["editor"], f"visual-{run_id}")
        if status != 200 or imported.get("successful") != 1:
            raise AssertionError("Unable to create the synthetic visual lead")
        anonymous_status, _ = request("GET", API + "/leads")
        viewer_status, _ = request("POST", API + "/leads/import", {
            "auto_classify": False,
            "leads": [{"linkedin_url": f"https://www.linkedin.com/in/viewer-{run_id}",
                       "full_name": f"Viewer Forbidden {run_id}"}],
        }, sessions["viewer"], f"viewer-{run_id}")
        admin_status, _ = internal_request("GET", "/admin/users", token=sessions["viewer"])
        if (anonymous_status, viewer_status, admin_status) != (401, 403, 403):
            raise AssertionError(f"Auth negative mismatch: {(anonymous_status, viewer_status, admin_status)}")
        failures = []
        external = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page.on("response", lambda response: failures.append(
                {"url": response.url, "status": response.status}) if response.status >= 500 else None)
            page.route("**/*", lambda route: (
                external.append(route.request.url) or route.abort()
                if urlsplit(route.request.url).hostname != "qa-lss.mailerblend.com"
                else route.continue_()
            ))
            page.goto(BASE)
            page.locator("#email").fill(credentials["editor"]["email"])
            page.locator("#password").fill(credentials["editor"]["password"])
            page.get_by_role("button", name="Continuar").click()
            expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()
            page.get_by_text("LinkedIn Sourcing", exact=True).first.click()
            wait_loaded(page)
            expect(page.get_by_role("tab", name="Dashboard", exact=True)).to_be_visible()
            expect(page.get_by_role("tab", name="Leads Pipeline", exact=True)).to_be_visible()
            expect(page.get_by_role("tab", name="Configuración", exact=True)).to_be_visible()
            page.screenshot(path=str(args.evidence_dir / "qa-dashboard.png"), full_page=True)

            page.get_by_role("tab", name="Configuración", exact=True).click()
            wait_loaded(page)
            expect(page.get_by_text("Knowledge Base", exact=True)).to_be_visible()
            expect(page.get_by_text("Synthetic GUARDIAN knowledge", exact=True)).to_be_visible()
            page.screenshot(path=str(args.evidence_dir / "qa-knowledge-base.png"), full_page=True)
            page.get_by_role("tab", name="Rate Limits", exact=True).click()
            wait_loaded(page)
            expect(page.get_by_text(re.compile("Límites Configurables"))).to_be_visible()

            page.get_by_role("tab", name="Leads Pipeline", exact=True).click()
            wait_loaded(page)
            page.get_by_text(full_name, exact=True).dblclick()
            expect(page.get_by_text(full_name, exact=True).first).to_be_visible()
            expect(page.get_by_role("tab", name=re.compile("Overview"))).to_be_visible()
            page.screenshot(path=str(args.evidence_dir / "qa-lead-detail.png"), full_page=True)
            browser.close()
        if failures or external:
            raise AssertionError(f"Browser failures detected: {failures}; external={external}")
        evidence = {
            "schema_version": "lss-existing-crm-browser-v1",
            "source_revision": args.source_revision,
            "cases": {"dashboard": "PASS", "knowledge_base": "PASS",
                      "leads_pipeline": "PASS", "lead_detail": "PASS",
                      "anonymous_denied": "PASS", "viewer_read_only": "PASS",
                      "viewer_admin_denied": "PASS", "deployed_revision": "PASS"},
            "lead_id": imported["imported_ids"][0],
            "http_5xx": failures, "external_requests": external,
            "screenshots": ["qa-dashboard.png", "qa-knowledge-base.png", "qa-lead-detail.png"],
            "secrets_included": False,
        }
        (args.evidence_dir / "evidence.json").write_text(json.dumps(evidence, sort_keys=True) + "\n")
        print(json.dumps(evidence, sort_keys=True))
    finally:
        for user_id in users.values():
            internal_request("DELETE", "/admin/users/" + user_id, token=admin)


if __name__ == "__main__":
    main()
