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
import re
import sys
from urllib.parse import urlsplit

CONNECT_SELECTORS = (
    'button[aria-label*="Invite"][aria-label*="to connect"]',
    'button[aria-label*="Invitar"][aria-label*="para conectar"]',
    'button[aria-label*="Connect with"]',
    'button[aria-label*="Conectar con"]',
    '.pvs-profile-actions button:has-text("Connect")',
    '.pvs-profile-actions button:has-text("Conectar")',
)
NOTE_SELECTORS = (
    'button[aria-label*="Add a note"]',
    'button[aria-label*="Añadir una nota"]',
    'button:has-text("Add a note")',
    'button:has-text("Añadir nota")',
)
TEXTAREA_SELECTORS = ('textarea[name="message"]', 'textarea[id*="custom-message"]', '#custom-message')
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


def is_pending(page) -> bool:
    for button in page.locator(".pvs-profile-actions button").all():
        if button.is_visible() and PENDING_RE.search(button.inner_text() or ""):
            return True
    return False


def run(url: str, message: str, session_dir: str | None, confirm_send: bool) -> dict:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        if session_dir:
            context = pw.chromium.launch_persistent_context(session_dir, headless=False)
            browser = None
        else:
            browser = pw.chromium.launch(headless=False)
            context = browser.new_context()
        page = context.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            page.wait_for_timeout(1500)
            if "/login" in page.url or "/authwall" in page.url:
                return {"sent": False, "reason": "login_required"}
            if not on_profile(page, url):
                return {"sent": False, "reason": "unexpected_profile_redirect"}
            if is_pending(page):
                return {"sent": False, "already_pending": True}
            connect = first_visible(page, CONNECT_SELECTORS)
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
            if box.input_value().strip() != message:
                return {"sent": False, "reason": "note_mismatch"}
            if not confirm_send:
                sys.stderr.write("Revisa destinatario y nota en el navegador. Pulsa Enviar allí y confirma aquí (Enter) para verificar.\n")
                sys.stderr.flush()
                input()
                if not on_profile(page, url) or not is_pending(page):
                    return {"sent": False, "reason": "pending_not_verified"}
                return {"sent": True, "already_pending": False}
            send = first_visible(page, (
                'button[aria-label*="Send invitation"]',
                'button[aria-label*="Enviar invitación"]',
                'button[aria-label*="Send now"]',
                'button[aria-label*="Enviar ahora"]',
                '.artdeco-modal button:has-text("Send")',
                '.artdeco-modal button:has-text("Enviar")',
            ))
            if not send:
                return {"sent": False, "reason": "send_button_missing"}
            send.click()
            page.wait_for_timeout(2000)
            if not on_profile(page, url) or not is_pending(page):
                return {"sent": False, "reason": "pending_not_verified"}
            return {"sent": True, "already_pending": False}
        finally:
            if browser:
                browser.close()
            else:
                context.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preflight", required=True, help="Path to CRM preflight JSON")
    parser.add_argument("--session-dir", help="Existing Chromium profile directory")
    parser.add_argument("--confirm-send", action="store_true", help="Click Send after operator review")
    args = parser.parse_args()
    with open(args.preflight, encoding="utf-8") as handle:
        url, message = validate_preflight(json.load(handle))
    print(json.dumps(run(url, message, args.session_dir, args.confirm_send)))


if __name__ == "__main__":
    main()
