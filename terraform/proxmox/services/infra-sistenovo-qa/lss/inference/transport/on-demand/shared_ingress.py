"""Isolated HTTP forwarding adapter for the shared llama.cpp admission boundary."""

from contextlib import nullcontext
from http.client import HTTPConnection
from urllib.parse import urlsplit

HOP_HEADERS = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te",
    "trailer", "transfer-encoding", "upgrade", "proxy-connection",
}
READ_ONLY = {"/health", "/v1/models"}


class UpstreamUncertain(Exception):
    """The adapter could not prove that the upstream workload ended."""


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
                    while chunk := upstream.read1(65536):
                        tail = (tail + chunk)[-4096:]
                        if b"data: [DONE]" in chunk:
                            tail = b"data: [DONE]\n\n"
                        if client_connected:
                            try:
                                send_chunk(chunk)
                            except (BrokenPipeError, ConnectionResetError):
                                client_connected = False
                    if upstream.length:
                        raise UpstreamUncertain("Upstream body ended before its declared length")
                    if not observation and not self.confirm_termination(method, path.path, upstream.status, tail):
                        raise UpstreamUncertain("Upstream termination was not verified")
            finally:
                connection.close()
