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
        COUNTS[name] = COUNTS.get(name, 0) + 1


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
    if path in ("/v1/google-places/textsearch", "/v1/google-places/textsearch/json",
                "/v1/google-places/details/json"):
        record("google_places")
        details = path.endswith("/details/json")
        for index, (company, website) in enumerate(PACKS.values(), start=1):
            place_id = f"synthetic-place-{index:03d}"
            if details:
                if query.get("place_id", [""])[0] != place_id:
                    continue
            elif not query.get("query", [""])[0].startswith(company):
                continue
            place = {
                "place_id": place_id, "name": company, "rating": 4.8,
                "user_ratings_total": 42, "photos": [{}, {}, {}],
                "business_status": "OPERATIONAL", "website": "https://" + website,
            }
            if details:
                place.update(types=["synthetic"], formatted_address="Synthetic QA address",
                             formatted_phone_number="+34000000000")
                return 200, {"status": "OK", "result": place}
            return 200, {"status": "OK", "results": [place]}
        return 200, {"status": "ZERO_RESULTS", "results": []}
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
        if self.server.mode == "mock" and parsed.path in ("/v1/research", "/botisolated416/sendMessage"):
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                return self.reply(400, {"error": "invalid length"})
            if not 0 < length <= 4096:
                return self.reply(413, {"error": "invalid length"})
            try:
                request = json.loads(self.rfile.read(length))
                if not isinstance(request, dict):
                    raise ValueError
            except ValueError:
                return self.reply(400, {"error": "invalid request"})
            if parsed.path == "/botisolated416/sendMessage":
                if str(request.get("chat_id")) != "416" or not isinstance(request.get("text"), str):
                    return self.reply(400, {"ok": False, "description": "invalid test reminder"})
                record("reminders")
                return self.reply(200, {"ok": True, "result": {
                    "message_id": COUNTS["reminders"], "chat": {"id": 416, "type": "private"},
                    "text": request["text"], "date": int(time.time()), "destination": "isolated-inbox",
                }})
            evidence = request.get("evidence", {})
            if not isinstance(evidence, dict):
                return self.reply(400, {"error": "invalid evidence"})
            for index, (pack, (company, _)) in enumerate(PACKS.items(), start=1):
                if (request.get("fixture") == "synthetic-" + pack.lower()
                        and evidence.get("company") == company
                        and evidence.get("place_id") == f"synthetic-place-{index:03d}"
                        and evidence.get("provider") == "QA_PLACES_MOCK"):
                    return self.reply(200, {
                        "model": "research-mock-v1", "duration_ms": 0,
                        "signal_hash": evidence.get("signal_hash"),
                        "analysis": {"evidence_ids": ["places-001"], "pack": None,
                                     "draft": None, "hypothesis": "INSUFFICIENT_EVIDENCE"},
                    })
            return self.reply(400, {"error": "fixture mismatch"})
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
