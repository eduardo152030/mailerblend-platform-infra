#!/usr/bin/env python3
"""Submit the three R2 acceptance probes to real, dedicated QA services."""
import argparse
import csv
from ipaddress import IPv4Address
import subprocess
from shlex import quote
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
    parser.add_argument("--gateway", required=True)
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--ssh-known", type=Path, required=True)
    parser.add_argument("--matrix", type=Path)
    parser.add_argument("--relay-ip", type=IPv4Address)
    parser.add_argument("--continue-matrix", action="store_true")
    args = parser.parse_args()
    url = urlsplit(args.gateway)
    if (url.scheme != "https" or not re.fullmatch(r"[a-z0-9]+\.execute-api\.eu-west-1\.amazonaws\.com", url.netloc)
            or url.hostname.startswith("exnixipxv8.") or url.path != "/qa/api/leads/submit" or url.query or url.fragment):
        raise SystemExit("Expected a dedicated Sistenovo QA Gateway")
    state = args.state.resolve()
    secrets = dict(line.split("=", 1) for line in (state / "qa.env").read_text().splitlines())
    preview_pass = (state / "preview-pass").read_text().strip()
    submit_token = (state / "submit-token").read_text().strip()
    args.evidence.mkdir(parents=True, exist_ok=True)
    cases = [
        ("A", "No lo tengo claro", 44, "", "", {}, "Unqualified", 10, "desktop", "2-5", "Otro"),
        ("B", "Cloud y DevOps", 210, "Lo antes posible", "AWS", {}, "Hot", 70, "desktop", "2-5", "Otro"),
        ("C", "SRE / Observabilidad", 100, "", "Caídas frecuentes sin saber por qué",
         {"utm_source": "qa", "utm_medium": "cpc", "utm_campaign": "qa", "gclid": "qa"},
         "Qualified", 50, "desktop", "2-5", "Otro"),
    ]
    if args.continue_matrix:
        if not args.matrix:
            parser.error("--continue-matrix requires --matrix")
        for name in ("A", "B", "C"):
            if not (args.evidence / f"{name}-contact.png").is_file():
                raise SystemExit(f"Missing authenticated CRM evidence for {name}")
        verify_lambda_probes(args.ssh_known, args.evidence, ("A", "B", "C"))
        cases = []
    matrix = list(matrix_cases(args.matrix)) if args.matrix else []
    cases.extend(matrix)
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
            if args.continue_matrix and where.is_file():
                evidence = json.loads(where.read_text())
                assert evidence["http"] == 200 and evidence["body"]["ok"], evidence
                assert evidence["body"]["triage"]["lead_tag"] == tag and evidence["body"]["triage"]["score"] == points
                if (args.evidence / f"{case}-crm.png").is_file() and (args.evidence / f"{case}-contact.png").is_file():
                    verify_persistence(evidence, evidence["persistence"])
                    print(case, evidence["uuid"], "persisted and verified previously", flush=True)
                else:
                    finish_case(args, crm, secrets, evidence, where)
                continue
            trace = str(uuid4())
            domain = "qa-" + trace + "@example.com"
            page = browser.new_page(
                http_credentials={"username": "qa", "password": preview_pass, "origin": WEB},
                **(pw.devices["iPhone 13"] if profile == "mobile" else {}),
            )
            def add_qa_request_credentials(route):
                route.continue_(headers={**route.request.headers, "x-qa-token": submit_token, "x-request-id": trace})
            # Supply request authentication. Gateway, Lambda, CRM and response stay live.
            page.route(args.gateway, add_qa_request_credentials)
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
                        "gateway_request_id": http.headers.get("x-amzn-requestid"), "body": result,
                        "outbound_hosts": sorted(outbound)}
            where.write_text(json.dumps(evidence, ensure_ascii=False, indent=2))
            page.screenshot(path=str(args.evidence / f"{case}-web.png"), full_page=True)
            assert http.status == 200 and result["ok"], evidence
            assert result["triage"]["lead_tag"] == tag and result["triage"]["score"] == points, evidence
            assert outbound <= {urlsplit(WEB).netloc, url.netloc}, outbound
            finish_case(args, crm, secrets, evidence, where)
            page.close()
            if case == "C":
                verify_lambda_probes(args.ssh_known, args.evidence, ("A", "B", "C"))
        if args.matrix:
            verify_lambda_probes(args.ssh_known, args.evidence, (case[0] for case in matrix))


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
         "-o", f"UserKnownHostsFile={known}", "aws-workshop", command],
        text=True, timeout=25,
    )


def database_and_mail(known, trace):
    for _ in range(8):
        lines = qa_ssh(known, f"/var/lib/sistenovo-r2-qa/scripts/sistenovo-qa-evidence.sh {trace}").splitlines()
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


def verify_lambda_probes(known, directory, names):
    paths = [directory / f"{name}.json" for name in names]
    evidence = [json.loads(path.read_text()) for path in paths]
    needed = {item["uuid"] for item in evidence}
    marker = quote('"sistenovo_qa_submit"')
    command = ("aws logs filter-log-events --region eu-west-1 --log-group-name /aws/lambda/sistenovo-leads-qa "
               f"--filter-pattern {marker} --query 'events[].message' --output json")
    found = {}
    for _ in range(8):
        found.clear()
        for message in json.loads(qa_ssh(known, command)):
            first_brace = message.find("{")
            if first_brace < 0:
                continue
            event = json.loads(message[first_brace:])
            if event.get("event") == "sistenovo_qa_submit" and event.get("correlation") in needed:
                trace = event["correlation"]
                assert trace not in found, f"Multiple Lambda submissions for {trace}"
                found[trace] = event
        if needed <= found.keys():
            break
        time.sleep(2)
    assert needed <= found.keys(), f"Missing Lambda evidence for {sorted(needed - found.keys())}"
    for path, item in zip(paths, evidence):
        event = found[item["uuid"]]
        assert event["status"] == 200 and event.get("lambdaRequestId"), event
        assert event["gatewayRequestId"] == item["gateway_request_id"], event
        item["lambda"] = event
        path.write_text(json.dumps(item, ensure_ascii=False, indent=2))


def matrix_cases(path):
    weights = {
        "No lo tengo claro": 0, "Desarrollo web y software a medida": 10,
        "Cloud y DevOps": 20, "SRE / Observabilidad": 20, "Infraestructura gestionada": 15,
        "Integraciones / Automatización": 15, "Outsourcing IT / CAU": 15,
    }
    urgency_points = {"": 0, "Lo antes posible": 20, "Durante este mes": 15,
                      "En los próximos 2-3 meses": 5, "Aún no lo sé": 0}
    for i, row in enumerate(csv.DictReader(path.open(encoding="utf-8-sig")), 1):
        if row["ejecucion"] != "inicial":
            continue
        campaign = {}
        clicks = ("", "gclid", "msclkid", "li_fat_id", "fbclid", "")
        if i % 6:
            campaign = {"utm_source": "qa", "utm_medium": "qa", "utm_campaign": "matrix"}
            if clicks[i % 6]:
                campaign[clicks[i % 6]] = "qa"
        length = (44, 100, 210, 260)[i % 4]
        if row["servicio"] == "No lo tengo claro":
            length = 44
            campaign = {}
        click = bool(set(campaign) & set(clicks[1:5]))
        points = 10 + weights[row["servicio"]] + urgency_points[row["urgencia"]]
        points += (20 if length >= 200 else 10 if length >= 80 else 0) + (10 if click else 0)
        tag = "Unqualified"
        if points >= 55:
            tag = "Hot"
        elif points >= 35:
            tag = "Warm"
        elif points >= 20:
            tag = "Cold"
        if tag in ("Warm", "Hot") and (click or length >= 250):
            tag = "Qualified"
        yield (f"M{i:02d}", row["servicio"], length, row["urgencia"], row["detalle"],
               campaign, tag, points, row["dispositivo"], row["empleados"], row["origen"] or "Otro")


if __name__ == "__main__":
    main()
