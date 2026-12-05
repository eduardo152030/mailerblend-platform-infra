"""Single-request CT630 inference supervisor with durable ownership tracking."""

import argparse
import json
import os
import runpy
import signal
import socket
import socketserver
import ssl
import struct
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPSHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

from reservation import Busy, LEASE_SECONDS, PROFILE, locked, read_state, write_state

LOAD_SECONDS = 90
INFER_SECONDS = 260
CLEANUP_SECONDS = 25
STATE = Path("/var/lib/lss-inference-supervisor")
RELAY = Path(__file__).resolve().parents[1] / "ct630-relay.py"
common = runpy.run_path(str(RELAY))
MODEL = common["MODEL"]
Reject = common["Reject"]


@contextmanager
def bounded(seconds):
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)


def deadline(_sig, _frame):
    raise TimeoutError


class ReservationClient:
    def __init__(self, base, credentials):
        url = urlsplit(base)
        if (url.scheme != "https" or not url.hostname or url.port != 8446
                or url.username is not None or url.password is not None
                or url.path or url.query or url.fragment):
            raise ValueError("Invalid fixed capacity broker origin")
        tls = ssl.create_default_context(cafile=credentials / "broker-ca.pem")
        tls.minimum_version = ssl.TLSVersion.TLSv1_3
        tls.load_cert_chain(credentials / "client.crt", credentials / "client.key")
        self.base = base
        self.opener = build_opener(ProxyHandler({}), common["NoRedirect"](), HTTPSHandler(context=tls))

    def call(self, operation, request_id):
        request = Request(self.base + "/v1/reservations/" + operation,
                          json.dumps({"profile": PROFILE, "request_id": request_id}).encode(),
                          {"Content-Type": "application/json"}, method="POST")
        with bounded(6):
            try:
                with self.opener.open(request, timeout=4) as response:
                    return json.loads(response.read(1025))
            except HTTPError as error:
                with error:
                    result = json.loads(error.read(1025))
                if operation == "acquire" and (error.code, result.get("error")) in {
                    (429, "admission_busy"), (429, "capacity_reserved"),
                    (503, "admission_unverified"), (503, "insufficient_capacity"),
                }:
                    raise AdmissionDenied(error.code, result["error"]) from None
                raise Reject(503, "reservation_unconfirmed") from None


class AdmissionDenied(Reject):
    """The broker positively denied acquisition before mutating state."""


class Model:
    def __init__(self, key, prompt):
        self.key = key
        self.prompt = prompt
        self.opener = build_opener(ProxyHandler({}), common["NoRedirect"]())

    def request(self, route, payload=None):
        headers = {"Authorization": "Bearer " + self.key}
        if payload is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(payload).encode()
        with self.opener.open(Request("http://127.0.0.1:8080" + route, payload, headers), timeout=5) as response:
            return json.loads(response.read(common["MAX_REPLY"] + 1))

    def status(self):
        models = self.request("/v1/models")["data"]
        selected, = (item for item in models if item["id"] == MODEL)
        if any(item["status"]["value"] != "unloaded" for item in models if item["id"] != MODEL):
            raise Reject(429, "competing_model_present")
        return selected["status"]["value"]

    def change(self, operation):
        if self.request("/models/" + operation, {"model": MODEL}).get("success") is not True:
            raise Reject(503, "model_operation_unconfirmed")

    def wait(self, target):
        while self.status() != target:
            time.sleep(0.25)

    def infer(self, evidence, *, allow_sleeping):
        return common["infer"](evidence, self.prompt, self.key, timeout=INFER_SECONDS,
                               allow_sleeping=allow_sleeping)


class Supervisor:
    def __init__(self, directory, broker, model, clock=time.time):
        self.path = directory / "request.json"
        self.lock = directory / "request.lock"
        self.broker = broker
        self.model = model
        self.clock = clock

    def phase(self, state, phase, **fields):
        state.update(fields, phase=phase)
        write_state(self.path, state)
        elapsed_ms = max(0, round((self.clock() - state["started_at"]) * 1000))
        print(f"lss_inference request={state['request_id']} phase={phase} elapsed_ms={elapsed_ms}", flush=True)

    def release(self, state):
        self.phase(state, "releasing")
        if self.broker.call("release", state["request_id"]) != {"released": True}:
            raise Reject(503, "release_unconfirmed")
        write_state(self.path, None)

    def cleanup(self, state):
        if state.get("owns_model"):
            with bounded(CLEANUP_SECONDS):
                status = self.model.status()
                if status not in {"loaded", "unloaded"}:
                    raise Reject(503, "cleanup_requires_reconciliation")
                if status == "loaded":
                    self.phase(state, "unloading")
                    self.model.change("unload")
                    self.model.wait("unloaded")
        self.release(state)

    def recover(self):
        state = read_state(self.path)
        if state is None:
            return
        if state["phase"] in {"acquiring", "reserved", "releasing"}:
            self.release(state)
        elif state["phase"] in {"owned", "completed"}:
            self.cleanup(state)
        else:
            raise Reject(503, "reconciliation_required")

    def acknowledge_quiescent(self, request_id):
        with locked(self.lock):
            state = read_state(self.path)
            if state is None or state["request_id"] != request_id:
                raise Reject(409, "reconciliation_id_mismatch")
            with bounded(6):
                status = self.model.status()
            if status not in {"loaded", "unloaded"} or (state.get("owns_model") and status != "unloaded"):
                raise Reject(503, "model_not_quiescent")
            self.release(state)

    def execute(self, evidence):
        with locked(self.lock):
            if read_state(self.path) is not None:
                self.recover()
                raise Reject(503, "previous_request_reconciled")
            state = {"request_id": str(uuid4()), "owns_model": False, "started_at": self.clock()}
            self.phase(state, "acquiring")
            try:
                lease = self.broker.call("acquire", state["request_id"])
            except AdmissionDenied:
                write_state(self.path, None)
                raise
            if (not isinstance(lease, dict) or lease.get("request_id") != state["request_id"] or lease.get("profile") != PROFILE
                    or type(lease.get("expires_at")) is not int):
                raise Reject(503, "invalid_reservation")
            self.phase(state, "reserved")
            remaining = lease["expires_at"] - self.clock()
            if not LOAD_SECONDS + INFER_SECONDS + CLEANUP_SECONDS + 12 <= remaining <= LEASE_SECONDS + 2:
                self.release(state)
                raise Reject(503, "insufficient_lease_time")
            try:
                with bounded(LOAD_SECONDS):
                    status = self.model.status()
                    if status == "unloaded":
                        self.phase(state, "loading", owns_model=True)
                        self.model.change("load")
                        self.model.wait("loaded")
                        self.phase(state, "owned")
                    elif status not in {"loaded", "sleeping"}:
                        raise Reject(503, "model_not_quiescent")
                if lease["expires_at"] - self.clock() < INFER_SECONDS + CLEANUP_SECONDS + 6:
                    raise Reject(503, "insufficient_lease_time")
                self.phase(state, "inferring")
                with bounded(INFER_SECONDS):
                    result = self.model.infer(evidence, allow_sleeping=not state["owns_model"])
                self.phase(state, "completed")
            finally:
                # A timed-out mutation or inference may still be active upstream.
                if state["phase"] in {"reserved", "owned", "completed"}:
                    self.cleanup(state)
            return result


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            _, uid, _ = struct.unpack("3i", self.connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != self.server.relay_uid:
                raise Reject(403, "relay_identity_not_allowed")
            with bounded(3):
                raw = self.rfile.readline(common["MAX_BODY"] + 2)
                if len(raw) > common["MAX_BODY"] + 1 or not raw.endswith(b"\n"):
                    raise Reject(400, "invalid_supervisor_body")
                evidence = common["validate_evidence"](json.loads(raw))
            payload = {"status": 200, "body": self.server.supervisor.execute(evidence)}
        except Reject as error:
            payload = {"status": error.status, "body": {"error": error.code}}
        except Busy:
            payload = {"status": 429, "body": {"error": "inference_busy"}}
        except TimeoutError:
            payload = {"status": 504, "body": {"error": "supervisor_timeout"}}
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            payload = {"status": 503, "body": {"error": "supervisor_unavailable"}}
        try:
            self.wfile.write(json.dumps(payload).encode() + b"\n")
        except OSError:
            pass  # The caller can disconnect without interrupting cleanup.


class Server(socketserver.UnixStreamServer):
    def handle_error(self, _request, _address):
        print("lss_inference request_failed", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--acknowledge-quiescent")
    args = parser.parse_args()
    credentials = Path(os.environ["CREDENTIALS_DIRECTORY"])
    signal.signal(signal.SIGALRM, deadline)
    broker = ReservationClient(os.environ["LSS_BROKER_ORIGIN"], credentials)
    model = Model((credentials / "llama.key").read_text().strip(),
                  (RELAY.parent / "places-inference.md").read_text())
    supervisor = Supervisor(STATE, broker, model)
    if args.acknowledge_quiescent:
        supervisor.acknowledge_quiescent(args.acknowledge_quiescent)
        return
    if int(os.environ.get("LISTEN_PID", "0")) != os.getpid() or os.environ.get("LISTEN_FDS") != "1":
        raise SystemExit("Expected the dedicated systemd Unix socket")
    try:
        with locked(supervisor.lock):
            supervisor.recover()
    except (Busy, Reject, OSError, ValueError, KeyError, TypeError):
        print("lss_inference startup_reconciliation_pending", flush=True)
    with Server("", Handler, bind_and_activate=False) as server:
        server.socket.close()
        server.socket = socket.socket(fileno=3)
        server.relay_uid = 0
        server.supervisor = supervisor
        server.serve_forever()


if __name__ == "__main__":
    main()
