#!/usr/bin/env python3
"""Synthetic Telegram provider. Control API is loopback/project-QA only."""
from __future__ import annotations

import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LOCK = threading.Lock()
STATE = {"next_id": 1000, "requests": [], "actions": []}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        return

    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length", "0")))

    def reply(self, status: int, body: dict):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200, {"ok": True})
        if self.path == "/__state":
            with LOCK:
                return self.reply(200, json.loads(json.dumps(STATE)))
        return self.reply(404, {"ok": False})

    def do_POST(self):
        raw = self.body()
        if self.path == "/__control":
            data = json.loads(raw or b"{}")
            with LOCK:
                if data.get("reset"):
                    STATE["requests"] = []
                    STATE["actions"] = []
                if "actions" in data:
                    STATE["actions"] = list(data["actions"])
            return self.reply(200, {"ok": True})
        if not re.fullmatch(r"/bot[^/]+/(?:sendMessage|sendDocument)", self.path):
            return self.reply(404, {"ok": False, "description": "not found"})
        with LOCK:
            action = STATE["actions"].pop(0) if STATE["actions"] else {}
        if action.get("close"):
            self.close_connection = True
            self.connection.close()
            return
        if action.get("delay"):
            time.sleep(float(action["delay"]))
        if action.get("status"):
            return self.reply(int(action["status"]), action.get("body", {"ok": False, "description": "injected"}))
        is_document = self.path.endswith("sendDocument")
        if is_document:
            content_type = self.headers.get("Content-Type", "")
            boundary = re.search(r"boundary=([^;]+)", content_type).group(1).encode()
            filename = re.search(rb'filename="([^"]+)"', raw)
            text = raw.decode("utf-8", errors="replace")
            record = {"method": "sendDocument", "filename": filename.group(1).decode(), "raw": text}
            chat_id = int(re.search(rb'name="chat_id"\r\n\r\n(\d+)', raw).group(1))
        else:
            data = json.loads(raw)
            chat_id = data["chat_id"]
            record = {"method": "sendMessage", "chat_id": chat_id, "text": data["text"]}
        with LOCK:
            STATE["next_id"] += 1
            message_id = STATE["next_id"]
            record["message_id"] = message_id
            STATE["requests"].append(record)
        result = {"message_id": message_id, "chat": {"id": chat_id}}
        if is_document:
            result["document"] = {"file_name": record["filename"]}
        else:
            result["text"] = record["text"]
        return self.reply(200, {"ok": True, "result": result})


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
