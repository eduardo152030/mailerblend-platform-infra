#!/usr/bin/env python3
"""Forced SSH command. Receives one bounded LSS inference request on stdin."""

import fcntl
import hmac
import json
import re
import signal
import socket
import stat
import sys
import time
from http import HTTPStatus
from pathlib import Path
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

BASE = Path("/opt/infra-llm/lss-qa")
PATH = "/v1/chat/completions"
MODEL = "gemma-4-e4b"
MAX_BODY = 4096
MAX_REPLY = 24 * 1024
TIMEOUT = 390
WINDOW_SECONDS = 900
SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["evidence_ids", "hypothesis", "pack", "draft"],
    "properties": {
        "evidence_ids": {"type": "array", "items": {"enum": ["places-001"]},
                         "minItems": 1, "maxItems": 1},
        "hypothesis": {"enum": ["REPUTATION_REVIEW", "INSUFFICIENT_EVIDENCE"]},
        "pack": {"type": "null"},
        "draft": {"type": "null"},
    },
}


class Reject(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def read_request(stream, token):
    if stream.readline(256) not in (b"POST /v1/chat/completions HTTP/1.0\r\n",
                                    b"POST /v1/chat/completions HTTP/1.1\r\n"):
        raise Reject(404, "route_not_allowed")
    headers = {}
    for _ in range(32):
        line = stream.readline(1024)
        if line == b"\r\n":
            break
        name, sep, value = line.partition(b":")
        name = name.lower()
        if not sep or not line.endswith(b"\r\n") or name in headers:
            raise Reject(400, "invalid_headers")
        headers[name] = value.strip()
    else:
        raise Reject(400, "invalid_headers")
    expected = b"Bearer " + token
    if not token or not hmac.compare_digest(headers.get(b"authorization", b""), expected):
        raise Reject(401, "unauthorized")
    if headers.get(b"content-type", b"").split(b";", 1)[0].lower() != b"application/json":
        raise Reject(415, "invalid_content_type")
    size = headers.get(b"content-length", b"")
    if (b"transfer-encoding" in headers or not re.fullmatch(rb"[0-9]{1,4}", size)
            or not 1 <= int(size) <= MAX_BODY):
        raise Reject(400, "invalid_length")
    body = stream.read(int(size))
    if len(body) != int(size):
        raise Reject(400, "truncated_body")
    try:
        return json.loads(body)
    except (UnicodeError, ValueError, RecursionError):
        raise Reject(400, "invalid_json") from None


SYNTHETIC_GUARDIAN = {
    "id": "places-001", "provider": "QA_PLACES_MOCK", "place_id": "synthetic-place-001",
    "company": "Clinica Sintetica Uno", "rating": 4.8, "review_count": 42,
    "signal_hash": "026a080ea29b1872",
}

SYNTHETIC_MOTOR = {
    "id": "places-001", "provider": "QA_PLACES_MOCK", "place_id": "synthetic-place-002",
    "company": "Taller Sintetico Dos", "rating": 4.8, "review_count": 42,
    "signal_hash": "a9dc54886c4540e1",
}

SYNTHETIC_FORTALEZA = {
    "id": "places-001", "provider": "QA_PLACES_MOCK", "place_id": "synthetic-place-003",
    "company": "Consultora Sintetica Tres", "rating": 4.8, "review_count": 42,
    "signal_hash": "2757088d62cc5009",
}

SYNTHETIC_EVIDENCE = SYNTHETIC_GUARDIAN

FIXTURES = {
    "synthetic-guardian": SYNTHETIC_GUARDIAN,
    "synthetic-motor": SYNTHETIC_MOTOR,
    "synthetic-fortaleza": SYNTHETIC_FORTALEZA,
}


def validate_evidence(body):
    if not isinstance(body, dict) or set(body) != {"fixture", "evidence"}:
        raise Reject(422, "invalid_evidence")
    fixture = body["fixture"]
    if not isinstance(fixture, str) or fixture not in FIXTURES:
        raise Reject(422, "invalid_evidence")
    expected = FIXTURES[fixture]
    evidence = body["evidence"]
    if (not isinstance(evidence, dict) or set(evidence) != set(expected)
            or any(evidence[key] != value for key, value in expected.items())
            or type(evidence["review_count"]) is not int):
        raise Reject(422, "invalid_evidence")
    return evidence


def require_guarded_window(window, now):
    try:
        mode = window.lstat()
        if (not stat.S_ISREG(mode.st_mode) or mode.st_uid != 0
                or stat.S_IMODE(mode.st_mode) != 0o600):
            raise ValueError
        started = int(window.read_text())
        if not started <= now <= started + WINDOW_SECONDS:
            raise ValueError
    except (OSError, ValueError):
        raise Reject(503, "guarded_window_closed") from None


def require_warm_model(opener, authorization, *, allow_sleeping=False):
    request = Request("http://127.0.0.1:8081/v1/models",
                      headers={"Authorization": authorization})
    try:
        with opener.open(request, timeout=5) as response:
            payload = json.loads(response.read(MAX_REPLY + 1))
        models = [model for model in payload["data"] if model["id"] == MODEL]
        model, = models
        ready = {"loaded", "sleeping"} if allow_sleeping else {"loaded"}
        if model["status"]["value"] not in ready:
            raise ValueError
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        raise Reject(503, "model_not_ready") from None


def infer(evidence, prompt, upstream_key, *, timeout=TIMEOUT, allow_sleeping=False):
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": prompt},
            {"role": "user", "content": json.dumps(evidence, ensure_ascii=False)},
        ],
        "response_format": {"type": "json_schema", "schema": SCHEMA},
        "stream": False,
        "temperature": 0,
        "max_tokens": 112,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    authorization = "Bearer " + upstream_key
    opener = build_opener(ProxyHandler({}), NoRedirect())
    require_warm_model(opener, authorization, allow_sleeping=allow_sleeping)
    request = Request("http://127.0.0.1:8081" + PATH + "?autoload=false", json.dumps(payload).encode(),
                      {"Content-Type": "application/json", "Authorization": authorization})
    start = time.monotonic()
    try:
        with opener.open(request, timeout=timeout) as response:
            raw = response.read(MAX_REPLY + 1)
        if len(raw) > MAX_REPLY:
            raise ValueError
        data = json.loads(raw)
        choice, = data["choices"]
        if data.get("model") != MODEL or choice.get("finish_reason") != "stop":
            raise ValueError
        if choice["message"].get("tool_calls"):
            raise ValueError
        result = json.loads(choice["message"]["content"])
        if (not isinstance(result, dict) or set(result) != set(SCHEMA["required"])
                or result["evidence_ids"] != [evidence["id"]]
                or result["hypothesis"] not in ("REPUTATION_REVIEW", "INSUFFICIENT_EVIDENCE")
                or result["pack"] is not None or result["draft"] is not None):
            raise ValueError
    except TimeoutError:
        raise Reject(504, "inference_timeout") from None
    except (URLError, OSError, TypeError, KeyError, ValueError, RecursionError):
        raise Reject(502, "inference_rejected") from None
    return {"model": MODEL, "duration_ms": round((time.monotonic() - start) * 1000),
            "analysis": result, "signal_hash": evidence["signal_hash"]}


def call_supervisor(body):
    request = json.dumps(body).encode()
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(TIMEOUT + 30)
        connection.connect("/run/lss-inference-supervisor.sock")
        connection.sendall(request + b"\n")
        with connection.makefile("rb") as stream:
            raw = stream.readline(MAX_REPLY + 1)
    if len(raw) > MAX_REPLY or not raw.endswith(b"\n"):
        raise Reject(503, "supervisor_reply_invalid")
    try:
        result = json.loads(raw)
        status, body = result["status"], result["body"]
        if status not in {200, 202, 400, 403, 404, 409, 422, 429, 502, 503, 504} or not isinstance(body, dict):
            raise ValueError
        return status, body
    except (ValueError, KeyError, TypeError, RecursionError):
        raise Reject(503, "supervisor_reply_invalid") from None


def reply(status, payload):
    data = json.dumps(payload, ensure_ascii=False).encode()
    sys.stdout.buffer.write(
        f"HTTP/1.0 {status} {HTTPStatus(status).phrase}\r\n"
        f"Content-Type: application/json\r\nContent-Length: {len(data)}\r\n"
        "Connection: close\r\n\r\n".encode() + data
    )
    sys.stdout.buffer.flush()


def alarm(_sig, _frame):
    raise Reject(408, "request_timeout")


def inference_alarm(_sig, _frame):
    raise Reject(504, "inference_timeout")


def main():
    signal.signal(signal.SIGALRM, alarm)
    signal.alarm(TIMEOUT + 15)
    try:
        body = read_request(sys.stdin.buffer, (BASE / "qa-token").read_bytes().strip())
        if (BASE / "on-demand-enabled").is_file():
            reply(*call_supervisor(body))
            return
        evidence = validate_evidence(body)
        signal.signal(signal.SIGALRM, inference_alarm)
        signal.alarm(TIMEOUT + 15)
        with (BASE / "inference.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Reject(429, "inference_busy") from None
            require_guarded_window(BASE / "guarded-window", time.time())
            prompt = (BASE / "places-inference.md").read_text()
            upstream_key = Path("/etc/llama/api.key").read_text().strip()
            reply(200, infer(evidence, prompt, upstream_key))
    except Reject as error:
        reply(error.status, {"error": error.code})
    except (OSError, UnicodeError):
        reply(503, {"error": "relay_unavailable"})
    finally:
        signal.alarm(0)


if __name__ == "__main__":
    main()
