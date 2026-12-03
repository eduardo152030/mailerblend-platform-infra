#!/usr/bin/env python3
"""Read-only HTTP and browser baseline for the Knowledge Platform."""
import argparse
import gzip
import json
import math
import statistics
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from zoneinfo import ZoneInfo

import requests

OUTLINE = "https://infra-doc.mailerblend.com"
DRAWIO = "https://infra-diagrams.mailerblend.com"
TITLE = "Prueba de integración — Outline, Draw.io y PlantUML"


def safe_url(value):
    parts = urlsplit(value)
    return urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def percentiles(samples):
    ordered = sorted(samples)
    index = max(0, math.ceil(len(ordered) * 0.95) - 1)
    return {
        "count": len(ordered),
        "min_ms": round(min(ordered) * 1000, 2),
        "p50_ms": round(statistics.median(ordered) * 1000, 2),
        "p95_ms": round(ordered[index] * 1000, 2),
        "max_ms": round(max(ordered) * 1000, 2),
    }


def timed_http(session, method, url, body, iterations):
    samples = []
    status = None
    size = 0
    headers = {}
    for _ in range(iterations):
        started = time.perf_counter()
        response = session.post(url, json=body, timeout=30, allow_redirects=False) if body is not None else session.get(
            url, timeout=30, allow_redirects=False,
        )
        response.raise_for_status()
        content = response.content
        samples.append(time.perf_counter() - started)
        status = response.status_code
        size = len(content)
        headers = {
            "content_encoding": response.headers.get("Content-Encoding"),
            "cache_control": response.headers.get("Cache-Control"),
            "etag": bool(response.headers.get("ETag")),
            "last_modified": bool(response.headers.get("Last-Modified")),
        }
        if urlsplit(url).path == "/js/app.min.js":
            compressed = gzip.compress(content, compresslevel=3, mtime=0)
            headers["gzip_level3_bytes"] = len(compressed)
            headers["gzip_reduction_percent"] = round((1 - len(compressed) / len(content)) * 100, 1)
        response.close()
    return {"url": safe_url(url), "method": method, "status": status,
            "bytes": size, **headers, "timings": percentiles(samples)}


def http_baseline(token_path, iterations):
    results = []
    with requests.Session() as session:
        for url in (OUTLINE + "/", OUTLINE + "/login", OUTLINE + "/_health",
                    DRAWIO + "/", DRAWIO + "/js/app.min.js"):
            results.append(timed_http(session, "GET", url, None, iterations))
    if token_path:
        token = token_path.read_text(encoding="utf-8").strip()
        with requests.Session() as session:
            session.headers["Authorization"] = "Bearer " + token
            results.append(timed_http(
                session, "documents.info", OUTLINE + "/api/documents.info",
                {"id": "14b33e83-3218-402a-bad1-4d298264e459"}, iterations,
            ))
            results.append(timed_http(
                session, "collections.list", OUTLINE + "/api/collections.list", {}, iterations,
            ))
    return results


def agent_password(path):
    email = "outline-agent@knowledge.test"
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = data.get(email) if isinstance(data, dict) else None
    if isinstance(data, list):
        entry = next((item for item in data if isinstance(item, dict)
                      and item.get("email") == email), None)
    elif isinstance(data, dict) and entry is None and data.get("email") == email:
        entry = data
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        for key in ("password", "pass", "contraseña"):
            if entry.get(key):
                return entry[key]
    raise SystemExit("Authorized agent password is unavailable")


def browser_baseline(login_json, document_url, iterations):
    from playwright.sync_api import sync_playwright

    password = agent_password(login_json) if login_json else None
    routes = [(OUTLINE + "/home", False), (DRAWIO + "/", False)]
    if document_url:
        routes.append((document_url, True))
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(ignore_https_errors=False)
        context.add_init_script("""
          window.__knowledgePerf = {longTasks: [], lcp: 0};
          try { new PerformanceObserver(list => {
            for (const entry of list.getEntries()) window.__knowledgePerf.longTasks.push(entry.duration);
          }).observe({type: 'longtask', buffered: true}); } catch (e) {}
          try { new PerformanceObserver(list => {
            const entries = list.getEntries();
            if (entries.length) window.__knowledgePerf.lcp = entries[entries.length - 1].startTime;
          }).observe({type: 'largest-contentful-paint', buffered: true}); } catch (e) {}
        """)
        page = context.new_page()
        if login_json:
            page.goto(OUTLINE + "/login", wait_until="domcontentloaded", timeout=30000)
            username = page.locator('input[name="login"], #login').first
            username.wait_for(state="visible", timeout=45000)
            username.fill("outline-agent@knowledge.test")
            page.locator('input[name="password"], #password').first.fill(password)
            page.locator('button[type="submit"], input[type="submit"]').first.click()
            page.wait_for_url(url=lambda value: urlsplit(value).path.rstrip("/") == "/home", timeout=30000)
        cdp = context.new_cdp_session(page)
        cdp.send("Network.enable")
        for url, spa in routes:
            for iteration in range(iterations):
                cold = iteration == 0
                cdp.send("Network.setCacheDisabled", {"cacheDisabled": cold})
                started = time.perf_counter()
                if spa:
                    page.goto(OUTLINE + "/home", wait_until="load", timeout=45000)
                    page.evaluate("() => performance.clearResourceTimings()")
                    started = time.perf_counter()
                    page.evaluate(
                        "path => { history.pushState({}, '', path); "
                        "window.dispatchEvent(new PopStateEvent('popstate')); }",
                        urlsplit(url).path,
                    )
                    page.locator('span[contenteditable="true"]').filter(has_text=TITLE).first.wait_for(
                        state="visible", timeout=30000,
                    )
                else:
                    page.goto(url, wait_until="load", timeout=45000)
                wall_ms = (time.perf_counter() - started) * 1000
                page.wait_for_timeout(500)
                metrics = page.evaluate("""
                  () => {
                    const nav = performance.getEntriesByType('navigation')[0];
                    const resources = performance.getEntriesByType('resource');
                    return {
                      ttfb: nav ? nav.responseStart - nav.requestStart : null,
                      response: nav ? nav.responseEnd - nav.responseStart : null,
                      dom: nav ? nav.domContentLoadedEventEnd - nav.startTime : null,
                      load: nav ? nav.loadEventEnd - nav.startTime : null,
                      resourceCount: resources.length,
                      transferBytes: resources.reduce((sum, item) => sum + item.transferSize, 0),
                      encodedBytes: resources.reduce((sum, item) => sum + item.encodedBodySize, 0),
                      longTaskCount: window.__knowledgePerf.longTasks.length,
                      longTaskTotal: window.__knowledgePerf.longTasks.reduce((a, b) => a + b, 0),
                      lcp: window.__knowledgePerf.lcp,
                    };
                  }
                """)
                results.append({"url": safe_url(url), "navigation": "spa" if spa else "document",
                                "cache": "cold" if cold else "warm", "wall_ms": round(wall_ms, 2),
                                "settle_ms": 500,
                                **{key: round(value, 2) if isinstance(value, float) else value
                                   for key, value in metrics.items()}})
        browser.close()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--login-json", type=Path)
    parser.add_argument("--token", type=Path)
    parser.add_argument("--document-url")
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.iterations <= 10:
        parser.error("iterations must be between 1 and 10")
    if args.document_url and not args.login_json:
        parser.error("an authenticated document requires --login-json")
    evidence = {
        "timestamp": datetime.now(ZoneInfo("Europe/Madrid")).isoformat(),
        "content_writes": False,
        "iterations": args.iterations,
        "http": http_baseline(args.token, args.iterations),
        "browser": browser_baseline(args.login_json, args.document_url, args.iterations),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "http_checks": len(evidence["http"]),
                      "browser_checks": len(evidence["browser"]), "content_writes": False}))


if __name__ == "__main__":
    main()
