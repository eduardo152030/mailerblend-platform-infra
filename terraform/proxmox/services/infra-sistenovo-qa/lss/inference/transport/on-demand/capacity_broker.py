"""PVE host admission for one fixed LSS QA profile. No Proxmox API access."""

import argparse
import hashlib
import hmac
import json
import os
import re
import signal
import ssl
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from uuid import UUID

from reservation import Busy, LEASE_SECONDS, MIN_AVAILABLE_KIB, PROFILE, locked, read_state, write_state

STATE = Path("/var/lib/lss-capacity")
MAX_BODY = 192


class Denied(Exception):
    def __init__(self, status, code):
        self.status = status
        self.code = code


def available_kib():
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            match = re.fullmatch(r"MemAvailable:\s+(\d+) kB", line)
            if match:
                return int(match[1])
    raise ValueError("unavailable memory telemetry")


class Broker:
    def __init__(self, directory, verified, memory=available_kib, clock=time.time):
        self.directory = directory
        self.verified = verified
        self.memory = memory
        self.clock = clock

    def request(self, operation, request_id):
        try:
            if str(UUID(request_id, version=4)) != request_id:
                raise ValueError
        except (ValueError, TypeError, AttributeError):
            raise Denied(400, "invalid_request_id") from None
        path = self.directory / "broker.json"
        with locked(self.directory / "admission.lock"):
            state = read_state(path)
            if state is None:
                raise Denied(503, "broker_state_uninitialized")
            lease = state["lease"]
            if operation == "release":
                if lease and lease["request_id"] != request_id:
                    raise Denied(409, "reservation_not_owned")
                if lease or state["released"] != request_id:
                    write_state(path, {"lease": None, "released": request_id})
                return {"released": True}
            if lease:
                if lease["expires_at"] <= self.clock():
                    raise Denied(503, "reservation_requires_reconciliation")
                if lease["request_id"] != request_id:
                    raise Denied(429, "capacity_reserved")
                return lease
            if state["released"] == request_id:
                raise Denied(409, "reservation_already_released")
            if not self.verified.is_file():
                raise Denied(503, "admission_unverified")
            if self.memory() < MIN_AVAILABLE_KIB:
                raise Denied(503, "insufficient_capacity")
            lease = {"request_id": request_id, "profile": PROFILE,
                     "expires_at": int(self.clock()) + LEASE_SECONDS}
            write_state(path, {"lease": lease, "released": state["released"]})
            return lease


def run_competitor(directory, command):
    """Local operator entrypoint. Hold admission until the foreground workload exits."""
    with locked(directory / "admission.lock") as descriptor:
        state = read_state(directory / "broker.json")
        if state is None or state["lease"] is not None:
            raise Denied(429, "capacity_reserved_or_unverified")
        return subprocess.run(command, pass_fds=(descriptor,), check=False).returncode


def deadline(_sig, _frame):
    raise TimeoutError


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_POST(self):
        try:
            cert = self.connection.getpeercert(binary_form=True)
            fingerprint = hashlib.sha256(cert).hexdigest()
            if not hmac.compare_digest(fingerprint, self.server.fingerprint):
                raise Denied(403, "identity_not_allowed")
            operation = {"/v1/reservations/acquire": "acquire",
                         "/v1/reservations/release": "release"}.get(self.path)
            if operation is None:
                raise Denied(404, "route_not_allowed")
            sizes = self.headers.get_all("Content-Length", [])
            if (self.headers.get("Transfer-Encoding") is not None
                    or self.headers.get("Content-Type") != "application/json"
                    or len(sizes) != 1 or not re.fullmatch(r"[0-9]{1,3}", sizes[0])
                    or not 1 <= int(sizes[0]) <= MAX_BODY):
                raise Denied(400, "invalid_body")
            data = json.loads(self.rfile.read(int(sizes[0])))
            if not isinstance(data, dict) or set(data) != {"request_id", "profile"} or data["profile"] != PROFILE:
                raise Denied(400, "invalid_profile")
            result = self.server.broker.request(operation, data["request_id"])
            status = 200
        except Denied as error:
            status, result = error.status, {"error": error.code}
        except Busy:
            status, result = 429, {"error": "admission_busy"}
        except (UnicodeError, json.JSONDecodeError, RecursionError):
            status, result = 400, {"error": "invalid_body"}
        except (OSError, ValueError, KeyError, TypeError):
            status, result = 503, {"error": "broker_unavailable"}
        data = json.dumps(result).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class TLSServer(HTTPServer):
    def get_request(self):
        connection, address = super().get_request()
        try:
            connection.settimeout(3)
            return self.tls.wrap_socket(connection, server_side=True), address
        except OSError:
            connection.close()
            raise

    def finish_request(self, request, address):
        signal.setitimer(signal.ITIMER_REAL, 4)
        try:
            super().finish_request(request, address)
        except OSError:
            pass
        finally:
            signal.setitimer(signal.ITIMER_REAL, 0)

    def handle_error(self, _request, _address):
        print("lss_capacity request_failed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compete", nargs=argparse.REMAINDER)
    parser.add_argument("--initialize", action="store_true")
    args = parser.parse_args()
    if args.compete:
        try:
            raise SystemExit(run_competitor(STATE, args.compete))
        except (Busy, Denied):
            raise SystemExit("LSS capacity gate busy") from None
    if args.initialize:
        with locked(STATE / "admission.lock"):
            path = STATE / "broker.json"
            if path.exists():
                raise SystemExit("Capacity journal already exists")
            write_state(path, {"lease": None, "released": None})
        return
    credentials = Path(os.environ["CREDENTIALS_DIRECTORY"])
    fingerprint = (credentials / "client.sha256").read_text().strip()
    if not re.fullmatch("[0-9a-f]{64}", fingerprint):
        raise SystemExit("Invalid CT630 certificate fingerprint")
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_3
    tls.verify_mode = ssl.CERT_REQUIRED
    tls.load_verify_locations(cafile=credentials / "client-ca.pem")
    tls.load_cert_chain(credentials / "server.crt", credentials / "server.key")
    signal.signal(signal.SIGALRM, deadline)
    with TLSServer((os.environ["LSS_BROKER_BIND"], 8446), Handler) as server:
        server.tls = tls
        server.fingerprint = fingerprint
        server.broker = Broker(STATE, Path("/etc/lss-capacity/admission-verified"))
        server.serve_forever()


if __name__ == "__main__":
    main()
