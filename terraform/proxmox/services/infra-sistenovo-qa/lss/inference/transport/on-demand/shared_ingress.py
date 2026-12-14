"""Isolated HTTP forwarding adapter for the shared llama.cpp admission boundary."""

import json
from contextlib import nullcontext
from http.client import HTTPConnection
from urllib.parse import urlsplit

HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te",
    "trailer", "transfer-encoding", "upgrade", "proxy-connection",
}
READ_ONLY = {"/health", "/v1/models"}
MAX_TRACKED_JSON_BYTES = 2 * 1024 * 1024
SSE_MARKER_TAIL_BYTES = 64


class UpstreamUncertain(Exception):
    """The adapter could not prove that the upstream workload ended."""


class ChatCompletionValidator:
    """Incrementally verify chat completion framing with bounded memory."""

    def __init__(self):
        self.mode = None
        self.prefix = bytearray()
        self.json_parts = []
        self.json_size = 0
        self.sse_tail = bytearray()
        self.sse_before = b"\n"
        self.done = False

    def _detect_mode(self):
        stripped = bytes(self.prefix).lstrip()
        if len(self.prefix) < 5 and not stripped.startswith(b"{"):
            return
        if stripped.startswith(b"data:") or b"data:".startswith(stripped):
            if stripped.startswith(b"data:"):
                self.mode = "sse"
            return
        self.mode = "json"

    def feed(self, chunk):
        if self.done:
            if chunk.strip():
                raise UpstreamUncertain("Upstream sent trailing data after completion")
            return
        if self.mode is None:
            self.prefix.extend(chunk)
            self._detect_mode()
            if self.mode is None:
                if len(self.prefix) > 64:
                    raise UpstreamUncertain("Upstream chat format prefix exceeded bound")
                return
            chunk = bytes(self.prefix)
            self.prefix.clear()
        if self.mode == "sse":
            combined = self.sse_tail + chunk
            if len(combined) > SSE_MARKER_TAIL_BYTES:
                self.sse_before = combined[-SSE_MARKER_TAIL_BYTES - 1:-SSE_MARKER_TAIL_BYTES]
            self.sse_tail = combined[-SSE_MARKER_TAIL_BYTES:]
            framed = self.sse_before + bytes(self.sse_tail)
            marker = framed.find(b"\ndata: [DONE]")
            if marker != -1 and not framed[marker + len(b"\ndata: [DONE]"):].strip(b"\r\n \t"):
                self.done = True
        elif self.mode == "json":
            self.json_size += len(chunk)
            if self.json_size > MAX_TRACKED_JSON_BYTES:
                raise UpstreamUncertain("Upstream chat JSON exceeded validation bound")
            self.json_parts.append(chunk)

    def finish(self, status):
        if 400 <= status < 500:
            return True
        if self.mode == "sse":
            if self.done:
                return True
            raise UpstreamUncertain("Upstream SSE stream lacked [DONE] marker")
        if self.mode == "json":
            def reject_constant(value):
                raise ValueError(value)

            try:
                payload = json.loads(b"".join(self.json_parts).decode("utf-8"),
                                     parse_constant=reject_constant)
            except (ValueError, UnicodeDecodeError):
                raise UpstreamUncertain("Upstream chat response was incomplete") from None
            choices = payload.get("choices") if isinstance(payload, dict) else None
            if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
                raise UpstreamUncertain("Upstream chat response lacked choices")
            if choices[0].get("finish_reason") is None:
                raise UpstreamUncertain("Upstream chat response lacked finish reason")
            return True
        raise UpstreamUncertain("Upstream chat response lacked a recognized format")


def end_to_end(headers):
    excluded = set(HOP_HEADERS)
    for name, value in headers:
        if name.lower() == "connection":
            excluded.update(token.strip().lower() for token in value.split(","))
    return [(name, value) for name, value in headers if name.lower() not in excluded]


class SharedIngress:
    def __init__(self, port, admission, confirm_termination, *, timeout=390):
        self.port = port
        self.admission = admission
        self.confirm_termination = confirm_termination
        self.timeout = timeout

    def forward(self, request_id, method, target, headers, body, send_headers, send_chunk):
        path = urlsplit(target)
        if (not target.startswith("/") or target.startswith("//") or path.scheme or path.netloc
                or path.fragment or method not in {"GET", "HEAD", "POST", "DELETE"}):
            raise ValueError("Invalid local inference target")
        observation = method in {"GET", "HEAD"} and path.path in READ_ONLY and not path.query and not body
        with (nullcontext() if observation else self.admission(request_id)):
            connection = HTTPConnection("127.0.0.1", self.port, timeout=self.timeout)
            try:
                forward_headers = {name: value for name, value in end_to_end(headers)
                                   if name.lower() not in {"host", "content-length"}}
                connection.request(method, target, body=body, headers=forward_headers)
                with connection.getresponse() as upstream:
                    client_connected = True
                    try:
                        send_headers(upstream.status, end_to_end(upstream.getheaders()))
                    except (BrokenPipeError, ConnectionResetError):
                        client_connected = False
                    tail = b""
                    validator = None
                    if method == "POST" and path.path.startswith("/v1/chat/completions"):
                        validator = ChatCompletionValidator()
                    while chunk := upstream.read1(65536):
                        tail = (tail + chunk)[-4096:]
                        if validator is not None:
                            validator.feed(chunk)
                        if client_connected:
                            try:
                                send_chunk(chunk)
                            except (BrokenPipeError, ConnectionResetError):
                                client_connected = False
                    if upstream.length:
                        raise UpstreamUncertain("Upstream body ended before its declared length")
                    if not observation and not self.confirm_termination(method, path.path, upstream.status, tail, validator):
                        raise UpstreamUncertain("Upstream termination was not verified")
            finally:
                connection.close()
