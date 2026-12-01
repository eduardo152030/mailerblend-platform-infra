"""Authenticated browser regression for a private synthetic Sistenovo QA deployment."""
import os
from ipaddress import IPv4Address
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


SETTING = "/_svc/v1/"
RESTRICTED = {"gastos", "gastos/stats-timeseries", "linkedin-sourcing/dashboard"}


def endpoint(url):
    path = urlparse(url).path
    return path.removeprefix(SETTING) if path.startswith(SETTING) else ""


with sync_playwright() as playwright:
    ip = os.environ.get("SISTENOVO_QA_RESOLVE_IP")
    host = urlparse(os.environ["SISTENOVO_QA_CRM_URL"]).hostname
    assert host and (host.startswith("qa-") or host == "127.0.0.1")
    browser = playwright.chromium.launch(args=[f"--host-resolver-rules=MAP {host} {IPv4Address(ip)}"] if ip else [])
    page = browser.new_page()
    seen = []
    requested = []
    page.on("request", lambda request: requested.append(endpoint(request.url)))
    page.on("response", lambda response: seen.append((endpoint(response.url), response.status)))

    for role in ("ADMIN", "OPERATOR"):
        page.goto(os.environ["SISTENOVO_QA_CRM_URL"])
        page.locator("#email").fill(os.environ[f"SISTENOVO_QA_{role}_EMAIL"])
        page.locator("#password").fill(os.environ[f"SISTENOVO_QA_{role}_PASSWORD"])
        seen.clear()
        requested.clear()
        with page.expect_response(lambda response: "/auth/v1/token?" in response.url) as signed_in, \
                page.expect_response(lambda response: endpoint(response.url) == "contacts"):
            page.get_by_role("button", name="Continuar").click()
        assert signed_in.value.status == 200
        expect(page.get_by_role("heading", name="Dashboard")).to_be_visible()

        if role == "ADMIN":
            expect(page.get_by_text("Gastos", exact=True)).to_be_visible()
            expect(page.get_by_text("LinkedIn Sourcing", exact=True)).to_be_visible()
            for path in RESTRICTED:
                if (path, 200) not in seen:
                    page.wait_for_event("response", predicate=lambda response: (
                        endpoint(response.url) == path and response.status == 200
                    ))
        else:
            expect(page.get_by_text("Gastos", exact=True)).to_have_count(0)
            expect(page.get_by_text("LinkedIn Sourcing", exact=True)).to_have_count(0)
            assert not (set(requested) & RESTRICTED), requested
            assert all(status != 403 for path, status in seen if path), seen
            token = signed_in.value.json()["access_token"]
            for path in RESTRICTED:
                response = page.request.get(
                    os.environ["SISTENOVO_QA_CRM_URL"].rstrip("/") + SETTING + path,
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert response.status == 403, (path, response.status)

        page.get_by_role("button", name="Cerrar sesión").click()
        expect(page.locator("#email")).to_be_visible()

    browser.close()
    print("PASS: admin and operator dashboard permissions after session change")
