#!/usr/bin/env python3
"""Replay the 79 historical browser cases against the private CT637 QA stack."""
import argparse
from ipaddress import IPv4Address
import subprocess
import time
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, urlencode
from uuid import uuid4

from playwright.sync_api import sync_playwright, expect

WEB = "https://qa-web.mailerblend.com"
CRM = "https://qa-crm.mailerblend.com"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--historical", type=Path, required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--preview-user", default="qa")
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--ssh-known", type=Path, required=True)
    parser.add_argument("--relay-ip", type=IPv4Address)
    args = parser.parse_args()
    args.gateway = WEB + "/api/leads/submit"
    state = args.state.resolve()
    secrets = dict(line.split("=", 1) for line in (state / "qa.env").read_text().splitlines())
    preview_pass = (state / "preview-pass").read_text().strip()
    args.evidence.mkdir(parents=True, exist_ok=True)
    records = {p.stem: json.loads(p.read_text()) for folder in ("e2e-01", "e2e-02")
               for p in (args.historical / folder).glob("*.json")
               if re.fullmatch(r"[ABC]|M\d{2}", p.stem)}
    assert len(records) == 79
    cases = [(key, d["service"], len(d["message"]), d["urgency"] or "", d["detail"], d["utm"],
              d["body"]["triage"]["lead_tag"], d["body"]["triage"]["score"], d["profile"],
              d["size"], d["source"]) for key, d in sorted(records.items())]
    with sync_playwright() as pw:
        browser_options = []
        if args.relay_ip:
            browser_options.append(f"--host-resolver-rules=MAP qa-crm.mailerblend.com {args.relay_ip}, MAP qa-web.mailerblend.com {args.relay_ip}")
        browser = pw.chromium.launch(args=browser_options)
        crm = browser.new_page()
        crm.goto(CRM)
        crm.locator("#email").fill("operator-qa@example.com")
        crm.locator("#password").fill(secrets["QA_OPERATOR_PASSWORD"])
        crm.get_by_role("button", name="Continuar").click()
        expect(crm).to_have_url(CRM + "/dashboard")
        for case, service, length, urgency, detail, campaign, tag, points, profile, size, source in cases:
            where = args.evidence / f"{case}.json"
            if where.is_file():
                prior = json.loads(where.read_text())
                if "persistence" in prior and (args.evidence / f"{case}-contact.png").is_file():
                    verify_persistence(prior, prior["persistence"])
                    continue
                finish_case(args, crm, secrets, prior, where)
                continue
            trace = str(uuid4())
            domain = "qa-" + trace + "@example.com"
            page = browser.new_page(
                http_credentials={"username": args.preview_user, "password": preview_pass, "origin": WEB},
                **(pw.devices["iPhone 13"] if profile == "mobile" else {}),
            )
            outbound = set()
            page.on("request", lambda request: outbound.add(urlsplit(request.url).netloc)
                    if urlsplit(request.url).scheme in ("http", "https") else None)
            query = dict(campaign)
            for click in ("gclid", "msclkid", "li_fat_id", "fbclid"):
                if click in query:
                    query[click] = "qa-" + trace
            page.goto(WEB + "/contacto" + ("?" + urlencode(query) if query else ""))
            reject = page.get_by_role("button", name="Rechazar")
            if reject.count():
                reject.click()
            def field(name):
                return page.locator(f'[name="{name}"]')
            message = ("QA-" + trace + " " + "x" * length)[:length]
            for name, value in (
                ("nombre", "QA-" + trace), ("email", domain), ("empresa", "QA-" + trace),
                ("telefono", "612345678"), ("mensaje", message),
            ):
                field(name).fill(value)
            field("numeroEmpleados").select_option(size)
            field("servicio").select_option(service)
            field("urgencia").select_option(urgency)
            field("comoNosConociste").select_option(source)
            if detail:
                if field("preguntaExtra").evaluate("(element) => element.tagName") == "SELECT":
                    field("preguntaExtra").select_option(detail)
                else:
                    field("preguntaExtra").fill(detail)
            captcha = page.get_by_text(re.compile("Verificación anti-bots")).inner_text()
            numbers = re.search(r"(\d+)\s*\+\s*(\d+)", captcha).groups()
            field("captcha").fill(str(sum(map(int, numbers))))
            field("gdprConsent").check()
            with page.expect_response(lambda r: r.url == args.gateway and r.request.method == "POST") as response:
                page.get_by_role("button", name="Enviar mensaje").click()
            http = response.value
            result = http.json()
            evidence = {"case": case, "uuid": trace, "email": domain, "service": service, "detail": detail,
                        "urgency": urgency or None, "message": message, "profile": profile, "size": size, "source": source, "utm": query, "http": http.status,
                        "gateway_request_id": http.headers.get("x-request-id"), "body": result,
                        "outbound_hosts": sorted(outbound)}
            where.write_text(json.dumps(evidence, ensure_ascii=False, indent=2))
            page.screenshot(path=str(args.evidence / f"{case}-web.png"), full_page=True)
            assert http.status == 200 and result["ok"], evidence
            assert result["triage"]["lead_tag"] == tag and result["triage"]["score"] == points, evidence
            assert outbound <= {urlsplit(WEB).netloc}, outbound
            assert evidence["gateway_request_id"]
            finish_case(args, crm, secrets, evidence, where)
            page.close()


def finish_case(args, crm, secrets, evidence, path):
    case = evidence["case"]
    trace = evidence["uuid"]
    message = evidence["message"]
    local = database_and_mail(args.ssh_known, trace)
    verify_persistence(evidence, local)
    evidence["persistence"] = local
    path.write_text(json.dumps(evidence, ensure_ascii=False, indent=2))
    # A full navigation avoids reusing the form list, cached for 30 seconds.
    crm.goto(CRM + "/formulario_web")
    crm.locator("#email").fill("operator-qa@example.com")
    crm.locator("#password").fill(secrets["QA_OPERATOR_PASSWORD"])
    crm.get_by_role("button", name="Continuar").click()
    crm.get_by_role("link", name="Formularios web").click()
    expect(crm.get_by_text(message, exact=False).first).to_be_visible()
    crm.screenshot(path=str(args.evidence / f"{case}-crm.png"), full_page=True)
    crm.get_by_role("link", name="Contactos", exact=True).click()
    crm.get_by_placeholder("Buscar por nombre, email, empresa...").fill(trace)
    expect(crm.get_by_text("QA-" + trace, exact=True).first).to_be_visible()
    crm.screenshot(path=str(args.evidence / f"{case}-contact.png"), full_page=True)
    triage = evidence["body"]["triage"]
    print(case, trace, evidence["http"], triage["lead_tag"], triage["score"], flush=True)


def qa_ssh(known, command):
    return subprocess.check_output(
        ["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
         "-o", f"UserKnownHostsFile={known}", "root@192.168.1.74", command],
        text=True, timeout=25,
    )


def database_and_mail(known, trace):
    for _ in range(8):
        lines = qa_ssh(known, f"/opt/sistenovo-qa/runtime/evidence.sh {trace}").splitlines()
        if len(lines) >= 2:
            db, mail = map(json.loads, lines[-2:])
            if mail["mailpit"] and db["mail_deliveries"] == [{"sent": True}]:
                return {**db, **mail}
        time.sleep(2)
    raise AssertionError(f"{trace}: no matching PostgreSQL and Mailpit evidence")


def verify_persistence(e, data):
    assert data["contact"]["id"] == e["body"]["contact_id"], data
    contact = data["contact"]
    assert contact["email"] == e["email"], data
    assert contact["nombre"] == contact["company_name"] == "QA-" + e["uuid"], data
    assert contact["telefono"] == "+34612345678" and contact["company_size"] == e["size"], data
    assert contact["gdpr_consent"] is True and contact["marketing_consent"] is False, data
    assert contact["lead_score"] is None, data
    assert len(data["forms"]) == 1, data
    form = data["forms"][0]
    assert form["servicio_relacionado"] == e["service"], data
    assert form["mensaje"] == e["message"] and form["urgencia"] == e["urgency"], data
    assert form["como_nos_conociste"] == e["source"], data
    if e["detail"]:
        assert any(form[k] == e["detail"] for k in ("tipo_solucion", "situacion_infraestructura",
                   "problema_fiabilidad", "parte_infraestructura", "herramientas_conectar", "tipo_soporte")), data
    triage = e["body"]["triage"]
    assert len(data["opportunities"]) == int(triage["lead_tag"] != "Unqualified"), data
    if data["opportunities"]:
        op = data["opportunities"][0]
        assert op["lead_tag"] == triage["lead_tag"] and op["prioridad"] == triage["prioridad"], data
        assert op["next_action"] == triage["next_action"] and op["probabilidad"] == triage["probabilidad"], data
    scoring = [h for h in data["history"] if h["subject"] == "EVENT::LEAD_QUALIFIED"]
    assert len(scoring) == 1 and f'"score":{triage["score"]},' in scoring[0]["notes"], data
    assert any(h["subject"] == "EVENT::LEAD_CREATED" for h in data["history"]), data
    assert data["mail_deliveries"] == [{"sent": True}], data
    assert len(data["mailpit"]) == 1, data
    if e["utm"]:
        assert len(data["utm"]) == 1, data
        got = data["utm"][0]
        for name, val in e["utm"].items():
            assert got[name] == val, data
        for click, platform in {"gclid":"GOOGLE", "msclkid":"BING", "li_fat_id":"LINKEDIN", "fbclid":"FACEBOOK"}.items():
            if click in e["utm"]:
                assert got["ads_platform"] == platform, data


if __name__ == "__main__":
    main()
