"""ThreadingHTTPServer adapter for the shared llama.cpp admission boundary."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import BoundedSemaphore
from uuid import uuid4

from reservation import Busy
from shared_admission import admitted_consumer
from shared_ingress import SharedIngress, UpstreamUncertain

MAX_BODY = 16 * 1024 * 1024
MAX_BUFFERED_BYTES = 32 * 1024 * 1024


def confirm_termination(method, path, status, tail):
    """Verify that the upstream workload ended before releasing admission."""
    if status >= 500:
        raise UpstreamUncertain("Upstream returned a server error")
    if method == "POST" and path.startswith("/v1/chat/completions"):
        content = tail.strip()
        if content.startswith(b"data:"):
            if b"data: [DONE]" not in content:
                raise UpstreamUncertain("Upstream SSE stream lacked [DONE] marker")
            return True
        try:
            payload = json.loads(content)
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise UpstreamUncertain("Upstream chat response was incomplete") from None
        if 400 <= status < 500:
            return True
        if not isinstance(payload, dict) or "choices" not in payload or not payload["choices"]:
            raise UpstreamUncertain("Upstream chat response lacked choices")
        if payload["choices"][0].get("finish_reason") is None:
            raise UpstreamUncertain("Upstream chat response lacked finish reason")
        if payload["choices"][0].get("finish_reason") is not None:
            return True
    return 200 <= status < 500


class IngressHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 390

    def log_message(self, *_):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def _read_body(self):
        if self.command == "POST":
            encoding = (self.headers.get("Transfer-Encoding") or "").lower()
            if encoding:
                return None, 411, "Length required"
            length = self.headers.get("Content-Length")
            if length is None:
                return None, 411, "Length required"
            try:
                size = int(length)
            except ValueError:
                return None, 400, "Invalid length"
            if size < 0:
                return None, 400, "Invalid length"
            if size > MAX_BODY:
                return None, 413, "Payload too large"
            return self.rfile.read(size), None, None
        return b"", None, None

    def _send_error(self, status, message):
        body = json.dumps({"error": {"message": message}}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _handle(self, method):
        body, error_status, error_message = self._read_body()
        if error_status:
            self._send_error(error_status, error_message)
            return

        request_id = str(uuid4())
        ingress = SharedIngress(
            self.server.backend_port,
            lambda rid: admitted_consumer(self.server.state_dir, rid),
            confirm_termination,
        )

        headers_sent = False
        client_connected = True

        def send_headers(status, headers):
            nonlocal headers_sent, client_connected
            try:
                self.send_response(status)
                for name, value in headers:
                    if name.lower() not in {"transfer-encoding", "connection"}:
                        self.send_header(name, value)
                self.end_headers()
            except (BrokenPipeError, ConnectionResetError):
                client_connected = False
            else:
                headers_sent = True

        def send_chunk(chunk):
            nonlocal client_connected
            try:
                self.wfile.write(chunk)
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                client_connected = False

        slots = getattr(self.server, "slots", BoundedSemaphore(2))
        if not slots.acquire(blocking=False):
            self._send_error(429, "Too many requests")
            return
        try:
            self.connection.settimeout(390)
            ingress.forward(request_id, method, self.path, list(self.headers.items()), body,
                            send_headers, send_chunk)
        except Busy:
            if not headers_sent:
                self._send_error(429, "Too many requests")
        except UpstreamUncertain:
            if not headers_sent:
                self._send_error(502, "Bad gateway")
        except ValueError:
            if not headers_sent:
                self._send_error(400, "Invalid request")
        except OSError:
            if not headers_sent:
                try:
                    self._send_error(502, "Bad gateway")
                except OSError:
                    pass
        finally:
            slots.release()
            self.close_connection = True

    def do_GET(self):
        self._handle("GET")

    def do_HEAD(self):
        self._handle("HEAD")

    def do_POST(self):
        self._handle("POST")

    def do_DELETE(self):
        self._handle("DELETE")


def main():
    parser = argparse.ArgumentParser(description="Shared LSS inference ingress")
    parser.add_argument("--bind", default="192.168.1.67")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--backend-port", type=int, default=8081)
    parser.add_argument("--state", default="/var/lib/lss-inference-supervisor")
    args = parser.parse_args()

    server = ThreadingHTTPServer((args.bind, args.port), IngressHandler)
    server.slots = BoundedSemaphore(2)
    server.backend_port = args.backend_port
    server.state_dir = Path(args.state)
    server.serve_forever()


if __name__ == "__main__":
    main()