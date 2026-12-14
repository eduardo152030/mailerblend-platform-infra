#!/usr/bin/env python3
"""Attended LinkedIn invitation helper reusing historical CT620 selectors.

Policy (ADR-003): visible browser supervised by the operator, no anti-detection
flags, no typing simulation, no profile screenshots. A send is only eligible
after CRM preflight (`/manual-pilot/ready/{approval_id}`) and the operator must
confirm before clicking Send. Returns success only when LinkedIn shows Pending.
"""
import argparse
from hashlib import sha256
import json
import os
import re
import sys
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4

CONNECT_SELECTORS = (
    'main button[aria-label*="Invite"][aria-label*="to connect"]',
    'main button[aria-label*="Invitar"][aria-label*="para conectar"]',
    'main button[aria-label*="Connect with"]',
    'main button[aria-label*="Conectar con"]',
    'main .pvs-profile-actions button:has-text("Connect")',
    'main .pvs-profile-actions button:has-text("Conectar")',
)
NOTE_SELECTORS = (
    'a:has-text("Add a note")',
    'a:has-text("Añadir nota")',
    'a:has-text("Añadir una nota")',
    'button[aria-label*="Add a note"]',
    'button[aria-label*="Añadir una nota"]',
    'button:has-text("Add a note")',
    'button:has-text("Añadir nota")',
)
MORE_SELECTORS = (
    'main button[aria-label="More"]',
    'main button[aria-label*="More actions"]',
    'main button[aria-label*="Más acciones"]',
    'main .pvs-profile-actions button:has-text("More")',
    'main .pvs-profile-actions button:has-text("Más")',
)
MORE_CONNECT_SELECTORS = (
    '[role="menuitem"]:has-text("Connect")',
    '[role="menuitem"]:has-text("Conectar")',
    '.artdeco-dropdown__content button:has-text("Connect")',
    '.artdeco-dropdown__content button:has-text("Conectar")',
    '[role="menu"] text=/^(Connect|Conectar)$/i',
    '[data-popper-placement] text=/^(Connect|Conectar)$/i',
)
TEXTAREA_SELECTORS = ('div.tiptap[contenteditable="true"]', '[contenteditable="true"]', 'textarea[name="message"]', 'textarea[id*="custom-message"]', '#custom-message')
PENDING_RE = re.compile(r"pendiente|pending", re.I)


def is_official_profile(url: str) -> bool:
    parts = urlsplit(url)
    host = parts.hostname or ""
    return (parts.scheme == "https" and not parts.username and not parts.password
            and (host == "linkedin.com" or host.endswith(".linkedin.com"))
            and parts.path.startswith("/in/"))


def validate_preflight(data: dict) -> tuple[str, str]:
    if not data.get("eligible") or not data.get("digest"):
        raise ValueError("CRM preflight does not allow sending this invitation")
    url = data.get("profile_url") or ""
    if not is_official_profile(url):
        raise ValueError("Preflight profile_url is not an official LinkedIn /in/ profile")
    message = (data.get("message") or "").strip()
    if not message or len(message) > 300:
        raise ValueError("Approved invitation note must be 1..300 characters")
    if sha256(message.encode("utf-8")).hexdigest() != data["digest"]:
        raise ValueError("Preflight message does not match the approved digest")
    return url, message


def first_visible(page, selectors):
    for selector in selectors:
        for locator in page.locator(selector).all():
            if locator.is_visible():
                return locator
    return None


def on_profile(page, url: str) -> bool:
    if not is_official_profile(page.url):
        return False
    slug = urlsplit(url).path.rstrip("/").split("/")[-1].lower()
    return urlsplit(page.url).path.lower().rstrip("/") == f"/in/{slug}"


def is_pending(page, url: str) -> bool:
    if not on_profile(page, url):
        return False
    for button in page.locator("main .pvs-profile-actions button, main > section:first-child button").all():
        if button.is_visible() and PENDING_RE.search(button.inner_text() or ""):
            return True
    h1 = (page.locator("h1").first.inner_text() or "").strip()
    for toast in page.locator("text=/Invitation sent to|Invitación enviada a/i").all():
        if toast.is_visible() and toast_recipient_matches(toast.inner_text() or "", h1):
            return True
    return False


def toast_recipient_matches(text: str, h1: str) -> bool:
    match = re.search(r"(?:Invitation sent to|Invitación enviada a)\s+([^\n]+)", text, re.I)
    if not match or not h1.strip():
        return False
    stop = {"de", "del", "la", "las", "los", "to"}
    clean = lambda value: [t.lower() for t in re.findall(r"[^\W\d_]+", value) if t.lower() not in stop]
    expected, actual = clean(h1), clean(match.group(1).rstrip("."))
    if not expected or not actual or expected[0] != actual[0]:
        return False
    return len(expected[0]) > 1 or (len(expected) > 1 and len(actual) > 1 and expected[-1] == actual[-1])


def prepare_invitation(page, url: str, message: str) -> dict:
    page.goto(url, wait_until="domcontentloaded", timeout=45000)
    page.wait_for_timeout(1500)
    if "/login" in page.url or "/authwall" in page.url:
        return {"sent": False, "reason": "login_required"}
    if not on_profile(page, url):
        return {"sent": False, "reason": "unexpected_profile_redirect"}
    if is_pending(page, url):
        return {"sent": False, "already_pending": True}
    connect = first_visible(page, CONNECT_SELECTORS)
    if not connect:
        more = first_visible(page, MORE_SELECTORS)
        if more:
            more.click()
            page.wait_for_timeout(400)
            connect = first_visible(page, MORE_CONNECT_SELECTORS)
    if not connect:
        return {"sent": False, "reason": "connect_unavailable"}
    connect.click()
    note = first_visible(page, NOTE_SELECTORS)
    if not note:
        return {"sent": False, "reason": "add_note_unavailable"}
    note.click()
    box = first_visible(page, TEXTAREA_SELECTORS)
    if not box:
        return {"sent": False, "reason": "note_box_missing"}
    box.fill(message)
    tag = box.evaluate("el => el.tagName")
    actual = box.input_value() if tag in ("INPUT", "TEXTAREA", "SELECT") else box.inner_text()
    if actual.strip() != message:
        return {"sent": False, "reason": "note_mismatch"}
    return {"prepared": True}


def confirm_operator_send(page, url: str, confirm_send: bool, timeout_s: int = 180) -> dict:
    if confirm_send:
        send = first_visible(page, (
            'button[aria-label*="Send invitation"]', 'button[aria-label*="Enviar invitación"]',
            'button[aria-label*="Send now"]', 'button[aria-label*="Enviar ahora"]',
            '.artdeco-modal button:has-text("Send")', '.artdeco-modal button:has-text("Enviar")',
        ))
        if not send:
            return {"sent": False, "reason": "send_button_missing"}
        send.click()
    else:
        sys.stderr.write("Revisa y pulsa Enviar en la ventana visible; se verificará Pendiente automáticamente (o Enter para comprobar).\n")
        sys.stderr.flush()
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        if is_pending(page, url):
            return {"sent": True, "already_pending": False}
        if not confirm_send and sys.stdin.isatty():
            import select
            if select.select([sys.stdin], [], [], 1.0)[0]:
                sys.stdin.readline()
                break
        page.wait_for_timeout(1000)
    if not is_pending(page, url):
        return {"sent": False, "reason": "pending_not_verified"}
    return {"sent": True, "already_pending": False}


def crm_api(api_base: str, token: str, method: str, path: str, body: dict | None = None) -> dict:
    req = Request(api_base.rstrip("/") + path, method=method,
                  headers={"X-LinkedIn-Import-Token": token, "Content-Type": "application/json"},
                  data=json.dumps(body).encode() if body is not None else None)
    try:
        with urlopen(req, timeout=20) as resp:
            return json.loads(resp.read() or b"{}")
    except HTTPError as exc:
        raise RuntimeError(f"CRM API {method} {path} -> HTTP {exc.code}") from None


def run(url: str, message: str, session_dir: str | None, confirm_send: bool) -> dict:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        context = (pw.chromium.launch_persistent_context(session_dir, headless=False)
                   if session_dir else pw.chromium.launch(headless=False))
        page = context.new_page()
        try:
            prepared = prepare_invitation(page, url, message)
            if not prepared.get("prepared"):
                return prepared
            return confirm_operator_send(page, url, confirm_send)
        finally:
            context.close()


def run_queue(api_base: str, token: str, session_dir: str | None, confirm_send: bool, limit: int) -> list[dict]:
    from playwright.sync_api import sync_playwright
    queue = crm_api(api_base, token, "GET", f"/api/v1/linkedin-sourcing/service/attended-queue?limit={limit}")
    results = []
    with sync_playwright() as pw:
        context = pw.chromium.launch_persistent_context(session_dir, headless=False) if session_dir else pw.chromium.launch(headless=False)
        page = context.new_page()
        try:
            for pre in queue["items"]:
                url, message = validate_preflight(pre)
                prepared = prepare_invitation(page, url, message)
                if not prepared.get("prepared"):
                    results.append({"approval_id": pre["approval_id"], **prepared})
                    continue
                outcome = confirm_operator_send(page, url, confirm_send)
                if outcome.get("sent"):
                    outcome["crm"] = crm_api(api_base, token, "POST", "/api/v1/linkedin-sourcing/service/attended-result", {
                        "approval_id": pre["approval_id"], "digest": pre["digest"],
                        "sent": True, "pending_verified": True,
                        "evidence_ref": f"pending-verified:{pre['approval_id']}:{uuid4()}",
                    })
                results.append({"approval_id": pre["approval_id"], **outcome})
        finally:
            context.close()
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preflight", help="Path to CRM preflight JSON")
    parser.add_argument("--queue", action="store_true", help="Process approved invitations from CRM QA")
    parser.add_argument("--api-base", default=os.getenv("CRM_QA_API_BASE", "https://qa-lss.mailerblend.com"))
    parser.add_argument("--session-dir", help="Existing Chromium profile directory")
    parser.add_argument("--confirm-send", action="store_true", help="Click Send after operator review")
    parser.add_argument("--login-first", action="store_true", help="Open LinkedIn login in the visible window before the queue")
    parser.add_argument("--watch", action="store_true", help="Keep polling the CRM queue every 15s after running n8n")
    parser.add_argument("--limit", type=int, default=3)
    args = parser.parse_args()
    if args.queue:
        token = os.environ.get("CRM_LINKEDIN_IMPORT_TOKEN")
        if not token:
            raise SystemExit("CRM_LINKEDIN_IMPORT_TOKEN is required for --queue")
        if args.login_first and args.session_dir:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                ctx = pw.chromium.launch_persistent_context(args.session_dir, headless=False)
                pg = ctx.new_page()
                pg.goto("https://www.linkedin.com/login")
                sys.stderr.write("Inicia sesión personalmente en la ventana abierta y pulsa Enter aquí.\n")
                sys.stderr.flush()
                if sys.stdin.isatty():
                    input()
                ctx.close()
        while True:
            results = run_queue(args.api_base, token, args.session_dir, args.confirm_send, args.limit)
            print(json.dumps(results), flush=True)
            if not args.watch:
                break
            time.sleep(15)
        return
    if not args.preflight:
        raise SystemExit("Either --preflight or --queue is required")
    with open(args.preflight, encoding="utf-8") as handle:
        url, message = validate_preflight(json.load(handle))
    print(json.dumps(run(url, message, args.session_dir, args.confirm_send)))


if __name__ == "__main__":
    main()
