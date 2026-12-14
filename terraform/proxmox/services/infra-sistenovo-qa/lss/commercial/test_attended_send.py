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

    def test_selectors_fill_note_and_verify_pending(self):
        html = """<html><body><main>
        <div class="pvs-profile-actions"><button class="connect-btn" onclick="document.getElementById('m').style.display='block'">Conectar</button></div>
        <div id="m" style="display:none">
        <button class="note-btn" onclick="document.getElementById('t').style.display='block'">Añadir nota</button>
        <textarea id="t" name="message" style="display:none"></textarea>
        <button class="send-btn" onclick="document.querySelector('.connect-btn').innerText='Pendiente'">Enviar invitación</button>
        </div></main></body></html>"""
        with tempfile.TemporaryDirectory() as tmp:
            page_file = Path(tmp) / "profile.html"
            page_file.write_text(html, encoding="utf-8")
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                page = browser.new_page()
                page.goto(page_file.as_uri())
                self.assertFalse(attended_send.is_pending(page))
                attended_send.first_visible(page, attended_send.CONNECT_SELECTORS).click()
                attended_send.first_visible(page, attended_send.NOTE_SELECTORS).click()
                attended_send.first_visible(page, attended_send.TEXTAREA_SELECTORS).fill("Hola Laura")
                self.assertEqual(page.locator('textarea[name="message"]').input_value(), "Hola Laura")
                page.locator(".send-btn").click()
                self.assertTrue(attended_send.is_pending(page))
                browser.close()


if __name__ == "__main__":
    unittest.main()
