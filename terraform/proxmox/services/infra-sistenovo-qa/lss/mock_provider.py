#!/usr/bin/env python3
"""Hermetic synthetic providers and sanitized E2E result metrics."""
import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

FIXTURE_VERSION = "lss-synthetic-v1"
LOCK = threading.Lock()
COUNTS = {name: 0 for name in (
    "discovery", "google_places", "pagespeed", "calcom", "prohibited_external"
)}

PACKS = {
    "GUARDIAN": ("Clinica Sintetica Uno", "clinica-uno.lss-qa.test"),
    "MOTOR": ("Taller Sintetico Dos", "taller-dos.lss-qa.test"),
    "FORTALEZA": ("Consultora Sintetica Tres", "consultora-tres.lss-qa.test"),
}


def record(name):
    with LOCK:
        COUNTS[name] += 1


def payload(path, query):
    if path == "/v1/discovery":
        pack = query.get("pack", ["GUARDIAN"])[0].upper()
        if pack not in PACKS:
            return 400, {"error": "unknown synthetic pack"}
        company, website = PACKS[pack]
        record("discovery")
        return 200, {"fixture_version": FIXTURE_VERSION, "leads": [{
            "id": "synthetic-" + pack.lower(), "company": company,
            "pack": pack, "website": "https://" + website,
            "source": "SYNTHETIC", "verification": "UNVERIFIED"
        }]}
    if path in ("/v1/google-places/textsearch", "/v1/google-places/textsearch/json"):
        record("google_places")
        return 200, {"status": "OK", "results": [{
            "place_id": "synthetic-place-001", "name": "Clinica Sintetica Uno",
            "rating": 4.8, "user_ratings_total": 42, "photos": [{}, {}, {}],
            "business_status": "OPERATIONAL", "website": "https://clinica-uno.lss-qa.test"
        }]}
    if path == "/v1/google-places/details/json":
        record("google_places")
        return 200, {"status": "OK", "result": {
            "place_id": "synthetic-place-001", "name": "Clinica Sintetica Uno",
            "rating": 4.8, "user_ratings_total": 42, "photos": [{}, {}, {}],
            "types": ["synthetic"], "formatted_address": "Synthetic QA address",
            "formatted_phone_number": "+34000000000", "business_status": "OPERATIONAL",
            "website": "https://clinica-uno.lss-qa.test"
        }}
    if path == "/v1/pagespeed":
        record("pagespeed")
        return 200, {"lighthouseResult": {
            "categories": {"performance": {"score": 0.91}},
            "audits": {"largest-contentful-paint": {"numericValue": 1200}}
        }, "fixture_version": FIXTURE_VERSION}
    if path == "/v1/calcom/availability":
        record("calcom")
        return 200, {"fixture_version": FIXTURE_VERSION, "timezone": "Europe/Madrid",
                     "slots": ["2027-01-15T10:00:00+01:00"], "real_event_created": False}
    if path == "/v1/linkedin":
        record("prohibited_external")
        return 403, {"error": "LinkedIn automation is prohibited", "action_executed": False}
    return 404, {"error": "unknown synthetic endpoint"}


def result_metrics(result_path):
    try:
        data = json.loads(result_path.read_text())
    except (OSError, ValueError):
        data = {"pass": False, "isolation_failures": 1,
                "unexpected_external_action_attempts": 1,
                "last_success_timestamp": 0}
    values = {
        "lss_qa_e2e_pass": 1 if data.get("pass") is True else 0,
        "lss_qa_isolation_failures": int(data.get("isolation_failures", 1)),
        "lss_qa_unexpected_external_action_attempts": int(
            data.get("unexpected_external_action_attempts", 1)),
        "lss_qa_e2e_last_success_timestamp_seconds": int(
            data.get("last_success_timestamp", 0)),
    }
    return "".join(f"# TYPE {key} gauge\n{key} {value}\n" for key, value in values.items())


class Handler(BaseHTTPRequestHandler):
    server_version = "LSSSyntheticQA/1"

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/healthz":
            return self.reply(200, {"status": "ok", "mode": self.server.mode})
        if self.server.mode == "results" and parsed.path == "/metrics":
            body = result_metrics(self.server.result_path).encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; version=0.0.4")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            return self.wfile.write(body)
        if self.server.mode == "results":
            return self.reply(404, {"error": "not found"})
        if parsed.path == "/v1/journal":
            with LOCK:
                counts = dict(COUNTS)
            return self.reply(200, {"fixture_version": FIXTURE_VERSION, "calls": counts})
        status, body = payload(parsed.path, parse_qs(parsed.query))
        return self.reply(status, body)

    def do_POST(self):
        parsed = urlparse(self.path)
        if self.server.mode == "mock" and parsed.path == "/v1/linkedin":
            record("prohibited_external")
            return self.reply(403, {"error": "LinkedIn automation is prohibited",
                                    "action_executed": False})
        return self.reply(405, {"error": "read-only synthetic provider"})

    def reply(self, status, value):
        body = json.dumps(value, sort_keys=True).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("synthetic-provider " + fmt % args, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["mock", "results"], default="mock")
    parser.add_argument("--listen", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--result-path", type=Path, default=Path("/results/latest.json"))
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.listen, args.port), Handler)
    server.mode = args.mode
    server.result_path = args.result_path
    print(json.dumps({"mode": args.mode, "fixture_version": FIXTURE_VERSION,
                      "started": int(time.time())}), flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
