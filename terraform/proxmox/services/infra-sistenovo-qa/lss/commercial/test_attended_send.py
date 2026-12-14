from hashlib import sha256
import tempfile
import unittest
from pathlib import Path

import attended_send
from playwright.sync_api import sync_playwright
from types import SimpleNamespace


class AttendedSendTest(unittest.TestCase):
    def test_on_profile_rejects_redirect_and_already_pending(self):
        target = "https://www.linkedin.com/in/laura"
        fake = SimpleNamespace(url="https://example.org/in/laura")
        self.assertFalse(attended_send.on_profile(fake, target))
        fake.url = "https://user:pw@www.linkedin.com/in/laura"
        self.assertFalse(attended_send.on_profile(fake, target))
        fake.url = target + "/"
        self.assertTrue(attended_send.on_profile(fake, target))

    def test_preflight_rejects_non_linkedin_or_blocked(self):
        base = dict(eligible=True, digest=sha256("Hola Laura".encode()).hexdigest(),
                    profile_url="https://www.linkedin.com/in/laura", message="Hola Laura")
        self.assertEqual(attended_send.validate_preflight(base), (base["profile_url"], "Hola Laura"))
        for bad in (dict(base, eligible=False), dict(base, profile_url="https://example.com/in/laura"),
                    dict(base, profile_url="https://notlinkedin.com/in/laura"),
                    dict(base, profile_url="https://user:pw@www.linkedin.com/in/laura"),
                    dict(base, message=""), dict(base, message="x" * 301),
                    dict(base, message="Otro texto")):
            with self.assertRaises(ValueError):
                attended_send.validate_preflight(bad)

    def test_contenteditable_note_and_recipient_correlated_toast(self):
        html = """<html><head><meta charset="utf-8"></head><body><h1>Yago D.</h1><main>
        <button class="connect-btn" aria-label="Conectar con Yago" onclick="document.getElementById('m').style.display='block'">Conectar</button>
        <div id="m" style="display:none">
        <a class="note-btn">Add a note</a>
        <div id="ed" contenteditable="true" class="tiptap" style="min-height:20px"></div>
        </div></main><div id="toast" style="display:none">Invitation sent to Yago</div>
        <div id="other-toast">Invitation sent to Mariana</div></body></html>"""
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            target = "https://www.linkedin.com/in/yago"
            page.route(target, lambda route: route.fulfill(body=html, content_type="text/html"))
            page.goto(target)
            self.assertEqual(attended_send.prepare_invitation(page, target, "Hola Yago"), {"prepared": True})
            ed = attended_send.first_visible(page, attended_send.TEXTAREA_SELECTORS)
            self.assertEqual(ed.inner_text(), "Hola Yago")
            self.assertFalse(attended_send.is_pending(page, target))
            page.locator("#other-toast").evaluate("e => e.style.display='block'")
            self.assertFalse(attended_send.is_pending(page, target))
            page.locator("#toast").evaluate("e => e.style.display='block'")
            self.assertTrue(attended_send.is_pending(page, target))
            ana_html = "<html><body><h1>Ana García</h1><main></main><div>Invitation sent to Mariana García</div></body></html>"
            page.route("https://www.linkedin.com/in/ana", lambda route: route.fulfill(body=ana_html, content_type="text/html; charset=utf-8"))
            page.goto("https://www.linkedin.com/in/ana")
            self.assertFalse(attended_send.is_pending(page, "https://www.linkedin.com/in/ana"))
            self.assertFalse(attended_send.toast_recipient_matches("Invitation sent to Mariana García", "J. García"))
            self.assertFalse(attended_send.toast_recipient_matches("Invitation sent to Mariana García", "To Nguyen"))
            self.assertTrue(attended_send.toast_recipient_matches("Invitation sent to MARISA ALMAZOR LOPEZ.", "MARISA ALMAZOR LOPEZ"))
            self.assertFalse(attended_send.toast_recipient_matches("Invitation sent to Françoise", "Fran"))
            self.assertTrue(attended_send.toast_recipient_matches("Invitation sent to J. García", "J. García"))
            self.assertFalse(attended_send.toast_recipient_matches("Invitation sent to J. García", "J. Pérez"))
            browser.close()

    def test_selectors_fill_note_and_verify_pending(self):
        html = """<html><head><meta charset="utf-8"></head><body><h1>Laura</h1><main>
        <div class="pvs-profile-actions"><button class="connect-btn" onclick="document.getElementById('m').style.display='block'">Conectar</button></div>
        <div id="m" style="display:none">
        <button class="note-btn" onclick="document.getElementById('t').style.display='block'">Añadir nota</button>
        <textarea id="t" name="message" style="display:none"></textarea>
        <button class="send-btn" onclick="document.querySelector('.connect-btn').innerText='Pendiente'">Enviar invitación</button>
        </div></main></body></html>"""
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            target = "https://www.linkedin.com/in/laura"
            page.route(target, lambda route: route.fulfill(body=html, content_type="text/html"))
            page.goto(target)
            self.assertFalse(attended_send.is_pending(page, target))
            attended_send.first_visible(page, attended_send.CONNECT_SELECTORS).click(); page.wait_for_timeout(150)
            attended_send.first_visible(page, attended_send.NOTE_SELECTORS).click()
            attended_send.first_visible(page, attended_send.TEXTAREA_SELECTORS).fill("Hola Laura")
            self.assertEqual(page.locator('textarea[name="message"]').input_value(), "Hola Laura")
            page.locator(".send-btn").click()
            self.assertTrue(attended_send.is_pending(page, target))
            browser.close()


if __name__ == "__main__":
    unittest.main()
