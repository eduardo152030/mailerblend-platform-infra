#!/usr/bin/env python3
"""Prepare the Knowledge Platform test document and run browser checks."""
import argparse
import json
import os
import re
import traceback
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

import requests
from playwright.sync_api import sync_playwright

from publish import api

OUTLINE = "https://infra-doc.mailerblend.com"
DRAWIO_HOST = "infra-diagrams.mailerblend.com"
AGENT_EMAIL = "outline-agent@knowledge.test"


def safe_url(value):
    parts = urlsplit(value)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def agent_credentials(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = data.get(AGENT_EMAIL) if isinstance(data, dict) else None
    if isinstance(data, list):
        entry = next((item for item in data if isinstance(item, dict)
                      and item.get("email") == AGENT_EMAIL), None)
    elif isinstance(data, dict) and entry is None and data.get("email") == AGENT_EMAIL:
        entry = data
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        for key in ("password", "pass", "contraseña"):
            if entry.get(key):
                return entry[key]
    raise SystemExit("The authorized agent credential is missing")


def save_state(context, path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    previous = os.umask(0o077)
    try:
        context.storage_state(path=str(path))
    finally:
        os.umask(previous)
    path.chmod(0o600)


def login(args):
    password = agent_credentials(args.login_json)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(ignore_https_errors=False)
        page = context.new_page()
        stage = "open_login"
        try:
            page.goto(OUTLINE + "/login", wait_until="domcontentloaded", timeout=30000)
            stage = "wait_dex"
            username = page.locator('input[name="login"], #login').first
            password_input = page.locator('input[name="password"], #password').first
            username.wait_for(state="visible", timeout=45000)
            stage = "fill_credentials"
            username.fill(AGENT_EMAIL)
            password_input.fill(password)
            stage = "submit_credentials"
            page.locator('button[type="submit"], input[type="submit"]').first.click()
            stage = "wait_home"
            page.wait_for_url(re.compile(r"^https://infra-doc\.mailerblend\.com/home/?$"),
                              timeout=30000)
            page.wait_for_load_state("domcontentloaded")
            save_state(context, args.state)
            print(json.dumps({"login": "PASS", "url": safe_url(page.url)}))
        except Exception as exc:
            details = []
            if "/dex/" in page.url:
                details = page.locator('[role="alert"], .alert, .error, .help-block').all_inner_texts()
                inputs = page.locator("input").evaluate_all(
                    "els => els.map(e => ({name: e.name, id: e.id, type: e.type, "
                    "visible: !!(e.offsetWidth || e.offsetHeight || e.getClientRects().length)}))"
                )
                buttons = page.locator("button").all_inner_texts()
            else:
                inputs, buttons = [], []
            frames = [frame for frame in traceback.extract_tb(exc.__traceback__)
                      if Path(frame.filename) == Path(__file__)]
            location = frames[-1]
            print(json.dumps({"login": "FAIL", "stage": stage,
                              "stage_url": safe_url(page.url), "details": details,
                              "inputs": inputs, "buttons": buttons,
                              "error_location": {"line": location.lineno, "function": location.name},
                              "error": type(exc).__name__}))
            raise SystemExit(1) from None
        finally:
            browser.close()


def prepare_document(args):
    title = "Prueba de integración — Outline, Draw.io y PlantUML"
    begin = "PlantUML begin: prueba-topologia"
    end = "PlantUML end: prueba-topologia"
    token = os.environ.get("OUTLINE_API_TOKEN", "").strip()
    if not token:
        raise SystemExit("prepare requires OUTLINE_API_TOKEN")

    with requests.Session() as session:
        session.headers["Authorization"] = "Bearer " + token

        def call(method, body):
            try:
                return api(session, OUTLINE, method, body)
            except SystemExit as error:
                raise SystemExit(f"{method}: {error}") from None
            except requests.RequestException:
                raise SystemExit(f"{method}: Outline API request failed") from None

        collections = call("collections.list", {})
        welcome = [item for item in collections if item.get("name") == "Welcome"]
        if len(welcome) != 1:
            raise SystemExit(f"Welcome found {len(welcome)} times")
        collection_id = welcome[0]["id"]
        results = call("documents.search", {"query": title})
        candidates = []
        for item in results:
            document = item.get("document", item)
            if (document.get("title") == title
                    and document.get("collectionId") == collection_id):
                candidates.append(document)
        previous = {}
        if args.document_record.exists():
            previous = json.loads(args.document_record.read_text(encoding="utf-8"))
        if len(candidates) > 1:
            matches = [item for item in candidates if item.get("id") == previous.get("id")]
            if len(matches) != 1:
                raise SystemExit("Multiple candidates without an unambiguous previous UUID")
            document = matches[0]
            created = False
        elif candidates:
            document = candidates[0]
            created = False
        else:
            text = (
                "Documento sintético para validar la plataforma de conocimiento.\n\n"
                "## Draw.io\n\nDiagrama nativo de prueba.\n\n## PlantUML\n\n"
                f"{begin}\n\n{end}\n\n## Control\n\n"
                "Este texto exterior debe permanecer intacto.\n"
            )
            document = call("documents.create", {
                "collectionId": collection_id, "title": title, "text": text, "publish": True,
            })
            created = True
        current = call("documents.info", {"id": document["id"]})
        lines = current["text"].splitlines()
        if lines.count(begin) == 0 and lines.count(end) == 0:
            original = current["text"]
            original_lines = original.splitlines()
            find_text = None
            for count in range(1, len(original_lines) + 1):
                candidate = "\n".join(original_lines[-count:])
                if candidate.strip() and original.count(candidate) == 1:
                    find_text = candidate
                    break
            if not find_text:
                raise SystemExit("No unique anchor is available for the managed markers")
            call("documents.update", {
                "id": current["id"], "lastRevision": current["revision"],
                "editMode": "patch", "findText": find_text,
                "text": find_text + f"\n\n{begin}\n\n{end}",
            })
            current = call("documents.info", {"id": current["id"]})
        lines = current["text"].splitlines()
        if lines.count(begin) != 1 or lines.count(end) != 1:
            raise SystemExit("Managed markers are not unambiguous")
        record = {
            "id": current["id"], "url": OUTLINE + current["url"],
            "revision": current["revision"], "collectionId": collection_id,
        }
        previous_umask = os.umask(0o077)
        try:
            args.document_record.write_text(
                json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
            )
        finally:
            os.umask(previous_umask)
        print(json.dumps({"created": created, **record}, ensure_ascii=False))


def inspect_document(args):
    record = json.loads(args.document_record.read_text(encoding="utf-8"))
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(storage_state=str(args.state), ignore_https_errors=False,
                                      viewport={"width": 1600, "height": 1200})
        page = context.new_page()
        page.goto(OUTLINE + "/home", wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)
        document_path = urlsplit(record["url"]).path
        page.evaluate(
            "path => { history.pushState({}, '', path); "
            "window.dispatchEvent(new PopStateEvent('popstate')); }", document_path,
        )
        page.wait_for_timeout(5000)
        editable = page.locator('[contenteditable="true"]').evaluate_all(
            "els => els.map(e => ({tag: e.tagName, role: e.getAttribute('role'), "
            "text: (e.innerText || '').slice(0, 120)}))"
        )
        buttons = page.locator("button").all_inner_texts()
        images = page.locator("img").evaluate_all(
            "els => els.map(e => ({alt: e.alt, src: (e.src || '').split('?')[0]}))"
        )
        print(json.dumps({"url": safe_url(page.url), "title": page.title(),
                          "buttons": buttons, "editable": editable, "images": images},
                         ensure_ascii=False))
        browser.close()


def drawio_test(args):
    record = json.loads(args.document_record.read_text(encoding="utf-8"))
    evidence = {"popup_origin": None, "files_create_statuses": []}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(storage_state=str(args.state), ignore_https_errors=False,
                                      viewport={"width": 1600, "height": 1200})
        page = context.new_page()

        def open_document():
            page.goto(OUTLINE + "/home", wait_until="domcontentloaded", timeout=30000)
            page.wait_for_timeout(2500)
            page.evaluate(
                "path => { history.pushState({}, '', path); "
                "window.dispatchEvent(new PopStateEvent('popstate')); }",
                urlsplit(record["url"]).path,
            )
            page.wait_for_timeout(4500)

        def wait_editor(popup):
            popup.wait_for_load_state("domcontentloaded", timeout=30000)
            popup.wait_for_timeout(5000)
            if urlsplit(popup.url).hostname != DRAWIO_HOST:
                raise SystemExit("Unexpected Draw.io popup origin")
            evidence["popup_origin"] = "https://" + DRAWIO_HOST + "/"
            popup.locator(".geDiagramContainer").wait_for(state="visible", timeout=30000)

        def insert_shape(popup, name):
            canvas = popup.locator(".geDiagramContainer")
            search = popup.locator("#geOmniSearch")
            search.click()
            search.press("Control+A")
            search.press_sequentially(name, delay=80)
            popup.wait_for_timeout(1200)
            popup.get_by_text(name.capitalize(), exact=True).first.click()
            popup.wait_for_timeout(1800)
            return {
                "rect": canvas.locator("svg rect").count(),
                "ellipse": canvas.locator("svg ellipse").count(),
            }

        def save_popup(popup):
            with page.expect_response(
                    lambda response: "/api/files.create" in response.url
                    and response.request.method == "POST", timeout=60000) as response_info:
                popup.get_by_role("button", name="Save", exact=True).click()
            response = response_info.value
            evidence["files_create_statuses"].append(response.status)
            if not 200 <= response.status < 300:
                raise SystemExit(f"files.create returned HTTP {response.status}")
            page.wait_for_timeout(4000)
            if not popup.is_closed():
                popup.close()

        def native_image():
            editor = page.locator('div[contenteditable="true"]').first
            return editor.locator(
                'img[src*="/api/attachments.redirect"]:not([alt="PlantUML diagram"])',
            ).last

        def edit_native():
            image = native_image()
            image.wait_for(state="visible", timeout=30000)
            image.locator("xpath=ancestor::div[contains(@class, 'image-wrapper')][1]").click()
            edit = page.locator(
                'button[title="Edit diagram"], button[aria-label="Edit diagram"]',
            ).first
            if edit.count() == 0:
                edit = page.get_by_text("Edit diagram", exact=True).first
            with context.expect_page(timeout=30000) as popup_info:
                edit.click()
            popup = popup_info.value
            wait_editor(popup)
            return popup

        open_document()
        if native_image().count():
            evidence["reused_existing"] = True
            popup = edit_native()
            first_shapes = {
                "rect": popup.locator(".geDiagramContainer svg rect").count(),
                "ellipse": popup.locator(".geDiagramContainer svg ellipse").count(),
            }
            evidence["rectangle_inserted"] = first_shapes
            if first_shapes["rect"] < 1:
                raise SystemExit("Reused Draw.io diagram has no rectangle")
        else:
            evidence["reused_existing"] = False
            editor = page.locator('div[contenteditable="true"]').first
            editor.click()
            page.keyboard.press("Control+End")
            page.keyboard.press("Enter")
            page.keyboard.type("/diagram")
            page.wait_for_timeout(1500)
            with context.expect_page(timeout=30000) as popup_info:
                page.get_by_text("Diagrams.net diagram", exact=True).first.click()
            popup = popup_info.value
            wait_editor(popup)
            first_shapes = insert_shape(popup, "rectangle")
            if first_shapes["rect"] < 1:
                raise SystemExit("Rectangle was not inserted in Draw.io")
            evidence["rectangle_inserted"] = first_shapes
            save_popup(popup)
            popup = edit_native()
        if first_shapes["ellipse"] >= 1:
            evidence["reused_second_edit"] = True
            second_shapes = first_shapes
            popup.close()
        else:
            evidence["reused_second_edit"] = False
            second_shapes = insert_shape(popup, "ellipse")
            if second_shapes["ellipse"] < 1:
                raise SystemExit("Ellipse was not inserted in Draw.io")
            save_popup(popup)
        evidence["ellipse_inserted"] = second_shapes

        page.reload(wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(2500)
        evidence["reload_recovered_via_home"] = urlsplit(page.url).path != urlsplit(record["url"]).path
        if evidence["reload_recovered_via_home"]:
            open_document()
        popup = edit_native()
        reopened_shapes = {
            "rect": popup.locator(".geDiagramContainer svg rect").count(),
            "ellipse": popup.locator(".geDiagramContainer svg ellipse").count(),
        }
        evidence["reopened_after_reload"] = reopened_shapes
        evidence["both_figures_editable"] = (
            reopened_shapes["rect"] >= 1 and reopened_shapes["ellipse"] >= 1
        )
        print(json.dumps(evidence))
        if not evidence["both_figures_editable"]:
            raise SystemExit("Saved figures did not survive reload and reopen")
        popup.close()
        result_path = args.document_record.with_name("drawio-result.json")
        previous_umask = os.umask(0o077)
        try:
            result_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
        finally:
            os.umask(previous_umask)
        browser.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("login", "prepare", "inspect", "drawio"))
    parser.add_argument("--login-json", type=Path)
    parser.add_argument("--state", type=Path, help="Browser session file for login, inspect and drawio")
    parser.add_argument("--document-record", type=Path)
    args = parser.parse_args()
    if args.command != "prepare" and not args.state:
        parser.error(f"{args.command} requires --state")
    if args.command == "login":
        if not args.login_json:
            parser.error("login requires --login-json")
        login(args)
    elif args.command == "prepare":
        if not args.document_record:
            parser.error("prepare requires --document-record")
        prepare_document(args)
    elif args.command == "inspect":
        if not args.document_record:
            parser.error("inspect requires --document-record")
        inspect_document(args)
    else:
        if not args.document_record:
            parser.error("drawio requires --document-record")
        drawio_test(args)


if __name__ == "__main__":
    main()
