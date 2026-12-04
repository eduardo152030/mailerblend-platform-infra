#!/usr/bin/env python3
"""Check rejected form inputs on the HTTPS preview without submitting a lead."""
import argparse
import json
from pathlib import Path
import re
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect

ORIGIN = "https://qa-web.mailerblend.com"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    password = (args.state / "preview-pass").read_text().strip()
    checks = [
        ("email-personal", "email", "qa@gmail.com", "Email inválido"),
        ("telefono", "telefono", "123", "Teléfono inválido"),
        ("captcha", "captcha", "999", "Respuesta incorrecta, inténtalo de nuevo."),
        ("consentimiento", "gdprConsent", False, "Consentimiento requerido"),
        ("procedencia", "comoNosConociste", "", "Campo obligatorio"),
    ]
    records = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=["--host-resolver-rules=MAP qa-web.mailerblend.com 54.220.188.3"])
        for name, changed, value, feedback in checks:
            trace = str(uuid4())
            page = browser.new_page(http_credentials={"username": "qa", "password": password, "origin": ORIGIN})
            seen = []
            page.on("request", lambda request: seen.append(request.method) if "execute-api" in request.url else None)
            page.goto(ORIGIN + "/contacto")
            reject = page.get_by_role("button", name="Rechazar")
            if reject.count():
                reject.click()
            def field(key):
                return page.locator(f'[name="{key}"]')
            for key, data in (("nombre", "QA-" + trace), ("empresa", "QA"), ("email", f"qa-{trace}@example.com"),
                              ("telefono", "612345678"), ("mensaje", "QA-" + trace)):
                field(key).fill(data)
            field("numeroEmpleados").select_option("2-5")
            field("comoNosConociste").select_option("Otro")
            captcha = page.get_by_text(re.compile("Verificación anti-bots")).inner_text()
            nums = re.search(r"(\d+)\s*\+\s*(\d+)", captcha).groups()
            field("captcha").fill(str(sum(map(int, nums))))
            field("gdprConsent").check()
            if changed == "gdprConsent":
                field(changed).uncheck()
            elif changed == "comoNosConociste":
                field(changed).select_option(value)
            else:
                field(changed).fill(value)
            page.get_by_role("button", name="Enviar mensaje").click()
            expect(page.get_by_text(feedback, exact=True).first).to_be_visible()
            assert not seen, (name, seen)
            page.screenshot(path=str(args.evidence / f"negativo-{name}.png"), full_page=True)
            records.append({"case": name, "uuid": trace, "feedback": feedback, "gateway_requests": seen})
            page.close()
    (args.evidence / "negativos.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print(f"{len(records)} casos negativos bloqueados antes de Gateway")


if __name__ == "__main__":
    main()
