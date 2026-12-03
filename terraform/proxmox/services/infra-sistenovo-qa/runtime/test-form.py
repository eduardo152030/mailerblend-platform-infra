#!/usr/bin/env python3
"""Check browser-side rejections and the deliberate optional-source acceptance."""
import argparse
import json
from ipaddress import IPv4Address
from pathlib import Path
import re
from uuid import uuid4
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--origin", required=True)
    parser.add_argument("--preview-user", default="qa")
    parser.add_argument("--only-case", choices=[case[0] for case in [
        ("email-personal",), ("telefono",), ("captcha",), ("consentimiento",),
        ("mensaje-corto",), ("procedencia-opcional",)]])
    parser.add_argument("--resolve-ip", type=IPv4Address)
    args = parser.parse_args()
    origin = urlsplit(args.origin)
    if origin.scheme != "https" or not (origin.hostname or "").startswith("qa-") or origin.path or origin.query or origin.fragment:
        parser.error("--origin must be the private HTTPS QA preview")
    endpoint = args.origin + "/api/leads/submit"
    allowed_writes = {endpoint, args.origin + "/api/leads/reconciliation/bootstrap"}
    password = (args.state / "preview-pass").read_text().strip()
    checks = [
        ("email-personal", "email", "qa@gmail.com", "Usa tu email profesional, ej: tu@tuempresa.es"),
        ("telefono", "telefono", "123", "Introduce un teléfono español válido (fijo o móvil)"),
        ("captcha", "captcha", "999", "Respuesta incorrecta, inténtalo de nuevo."),
        ("consentimiento", "gdprConsent", False, "Debes aceptar la política de privacidad para continuar."),
        ("mensaje-corto", "mensaje", "a", "Describe qué problema quieres resolver en al menos 20 caracteres."),
        ("procedencia-opcional", "comoNosConociste", "", None),
    ]
    records = []
    with sync_playwright() as pw:
        args_chromium = [f"--host-resolver-rules=MAP {origin.hostname} {args.resolve_ip}"] if args.resolve_ip else []
        browser = pw.chromium.launch(args=args_chromium)
        for name, changed, value, feedback in checks:
            if args.only_case and name != args.only_case:
                continue
            trace = str(uuid4())
            page = browser.new_page(http_credentials={"username": args.preview_user, "password": password, "origin": args.origin})
            post_paths = []
            def keep_writes_private(route):
                request = route.request
                if request.method == "POST":
                    post_paths.append(urlsplit(request.url).path)
                if request.method == "POST" and request.url not in allowed_writes:
                    route.abort()
                else:
                    route.continue_()
            page.route("**/*", keep_writes_private)
            seen = []
            page.on("request", lambda request: seen.append(request.method) if request.url == endpoint else None)
            page.goto(args.origin + "/contacto")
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
            submit = page.get_by_role("button", name="Enviar mensaje")
            if feedback:
                submit.click()
                expect(page.get_by_text(feedback, exact=True).first).to_be_visible()
                assert not seen, (name, seen)
            else:
                disabled = submit.is_disabled()
                try:
                    with page.expect_response(lambda response: response.url == endpoint and response.request.method == "POST") as pending:
                        submit.click()
                        page.wait_for_timeout(500)
                        invalid = page.locator(":invalid").evaluate_all(
                            "nodes => nodes.map(node => node.getAttribute('name')).filter(Boolean)")
                        assert not invalid, {"native_validation_blocked": invalid}
                    response = pending.value
                except Exception as exc:
                    alerts = page.locator("[role=alert], [aria-live=polite]").all_inner_texts()
                    page.screenshot(path=str(args.evidence / f"{name}-failure.png"), full_page=True)
                    raise AssertionError({"post_paths": post_paths, "submit_disabled": disabled,
                                          "alerts": alerts}) from exc
                assert response.ok and response.json().get("ok") is True
                assert "Cómo nos conociste" not in response.request.post_data_json
                expect(field("mensaje")).to_have_value("")
            page.screenshot(path=str(args.evidence / f"{name}.png"), full_page=True)
            records.append({"case": name, "uuid": trace, "feedback": feedback, "gateway_requests": seen})
            page.close()
    (args.evidence / "negativos.json").write_text(json.dumps(records, ensure_ascii=False, indent=2))
    print(f"{len(records)} casos de contrato evaluados")


if __name__ == "__main__":
    main()
