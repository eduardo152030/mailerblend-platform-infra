import hashlib
import importlib.util
import json
import multiprocessing
import os
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

LSS = Path(__file__).resolve().parents[2] / "services/infra-sistenovo-qa/lss"
PILOT = LSS / "inference/transport/on-demand"
sys.path.insert(0, str(PILOT))
from capacity_broker import Broker, Denied, Handler, TLSServer, deadline, run_competitor
from inference_supervisor import AdmissionDenied, Handler as SupervisorHandler, Reject, Server, Supervisor
from reservation import Busy, LEASE_SECONDS, MIN_AVAILABLE_KIB, PROFILE, locked, read_state, write_state


class IsolatedState(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.verified = self.directory / "verified"
        self.path = self.directory / "broker.json"
        write_state(self.path, {"lease": None, "released": None})


class CapacityTests(IsolatedState):
    def test_denies_missing_attestation_and_low_memory(self):
        broker = Broker(self.directory, self.verified, lambda: MIN_AVAILABLE_KIB - 1)
        request_id = str(uuid4())
        with self.assertRaisesRegex(Denied, "admission_unverified"):
            broker.request("acquire", request_id)
        self.verified.touch()
        with self.assertRaisesRegex(Denied, "insufficient_capacity"):
            broker.request("acquire", request_id)
        self.assertIsNone(read_state(self.path)["lease"])

    def test_lease_survives_restart_expiry_and_excludes_competitor(self):
        self.verified.touch()
        clock = [1000]
        broker = Broker(self.directory, self.verified, lambda: MIN_AVAILABLE_KIB, lambda: clock[0])
        request_id = str(uuid4())
        with locked(self.directory / "admission.lock"):
            with self.assertRaises(Busy):
                broker.request("acquire", request_id)
        lease = broker.request("acquire", request_id)
        self.assertEqual(lease["expires_at"], 1000 + LEASE_SECONDS)
        self.assertEqual(broker.request("acquire", request_id), lease)
        with self.assertRaisesRegex(Denied, "capacity_reserved"):
            broker.request("acquire", str(uuid4()))
        with patch("capacity_broker.subprocess.run") as launch:
            with self.assertRaises(Denied):
                run_competitor(self.directory, [sys.executable])
            launch.assert_not_called()
        clock[0] += LEASE_SECONDS
        restarted = Broker(self.directory, self.verified, lambda: MIN_AVAILABLE_KIB, lambda: clock[0])
        with self.assertRaisesRegex(Denied, "requires_reconciliation"):
            restarted.request("acquire", request_id)
        with self.assertRaisesRegex(Denied, "not_owned"):
            restarted.request("release", str(uuid4()))
        self.assertEqual(restarted.request("release", request_id), {"released": True})
        self.assertEqual(restarted.request("release", request_id), {"released": True})
        with self.assertRaisesRegex(Denied, "already_released"):
            restarted.request("acquire", request_id)

    def test_competing_process_retains_lock_through_exec(self):
        child = (
            "from reservation import Busy, locked\n"
            "from pathlib import Path\n"
            "import sys\n"
            "try:\n"
            "    with locked(Path(sys.argv[1])): sys.exit(1)\n"
            "except Busy: sys.exit(0)\n"
        )
        with patch.dict("os.environ", {"PYTHONPATH": str(PILOT)}):
            self.assertEqual(run_competitor(self.directory, [
                sys.executable, "-c", child, str(self.directory / "admission.lock"),
            ]), 0)

    def test_cancel_before_acquire_prevents_late_grant(self):
        self.verified.touch()
        broker = Broker(self.directory, self.verified, lambda: MIN_AVAILABLE_KIB)
        request_id = str(uuid4())
        broker.request("release", request_id)
        with self.assertRaisesRegex(Denied, "already_released"):
            broker.request("acquire", request_id)


class FakeModel:
    def __init__(self, status):
        self.current = status
        self.actions = []
        self.failure = None

    def status(self):
        return self.current

    def change(self, action):
        self.actions.append(action)
        self.current = {"load": "loaded", "unload": "unloaded"}[action]
        if self.failure == action:
            raise TimeoutError

    def wait(self, target):
        if self.current != target:
            raise TimeoutError

    def infer(self, _evidence, *, allow_sleeping):
        self.actions.append("infer")
        if self.failure == "infer":
            raise TimeoutError
        if self.current == "sleeping" and allow_sleeping:
            self.current = "loaded"
        return {"analysis": "synthetic"}


class SupervisorTests(IsolatedState):
    def setUp(self):
        super().setUp()
        self.verified.touch()
        self.broker = Broker(self.directory, self.verified, lambda: MIN_AVAILABLE_KIB, lambda: 1000)
        self.broker.call = self.broker.request
        bounds = patch("inference_supervisor.bounded", lambda _: nullcontext())
        bounds.start()
        self.addCleanup(bounds.stop)

    def test_load_infer_unload_and_release(self):
        model = FakeModel("unloaded")
        supervisor = Supervisor(self.directory, self.broker, model, lambda: 1000)
        self.assertEqual(supervisor.execute({}), {"analysis": "synthetic"})
        self.assertEqual(model.actions, ["load", "infer", "unload"])
        self.assertIsNone(read_state(self.path)["lease"])

    def test_preexisting_model_is_preserved(self):
        model = FakeModel("loaded")
        supervisor = Supervisor(self.directory, self.broker, model, lambda: 1000)
        supervisor.execute({})
        self.assertEqual(model.actions, ["infer"])
        self.assertEqual(model.current, "loaded")

    def test_borrowed_sleeping_model_wakes_without_ownership(self):
        model = FakeModel("sleeping")
        supervisor = Supervisor(self.directory, self.broker, model, lambda: 1000)
        supervisor.execute({})
        self.assertEqual(model.actions, ["infer"])
        self.assertEqual(model.current, "loaded")
        self.assertIsNone(read_state(self.path)["lease"])

    def test_uncertain_wake_retains_lease_and_preserves_ownership(self):
        model = FakeModel("sleeping")
        model.failure = "infer"
        supervisor = Supervisor(self.directory, self.broker, model, lambda: 1000)
        with self.assertRaises(TimeoutError):
            supervisor.execute({})
        self.assertFalse(read_state(supervisor.path)["owns_model"])
        self.assertIsNotNone(read_state(self.path)["lease"])
        with self.assertRaisesRegex(Reject, "reconciliation_required"):
            supervisor.execute({})
        self.assertEqual(model.actions, ["infer"])

    def test_short_lease_is_released_before_talking_to_model(self):
        model = FakeModel("unloaded")
        supervisor = Supervisor(self.directory, self.broker, model, lambda: 1100)
        with self.assertRaisesRegex(Reject, "insufficient_lease_time"):
            supervisor.execute({})
        self.assertEqual(model.actions, [])
        self.assertIsNone(read_state(self.path)["lease"])

    def test_busy_supervisor_never_requests_admission(self):
        model = FakeModel("unloaded")
        supervisor = Supervisor(self.directory, self.broker, model, lambda: 1000)
        with locked(supervisor.lock), self.assertRaises(Busy):
            supervisor.execute({})
        self.assertIsNone(read_state(self.path)["lease"])

    def test_approved_denial_clears_state(self):
        model = FakeModel("unloaded")
        supervisor = Supervisor(self.directory, self.broker, model, lambda: 1000)
        with patch.object(self.broker, "call", side_effect=AdmissionDenied(503, "insufficient_capacity")):
            with self.assertRaises(AdmissionDenied):
                supervisor.execute({})
        self.assertIsNone(read_state(supervisor.path))
        self.assertEqual(model.actions, [])

    def test_uncertain_operations_retain_lease_and_block_restart(self):
        for failure, phase in (("load", "loading"), ("infer", "inferring"), ("unload", "unloading")):
            with self.subTest(failure=failure):
                model = FakeModel("unloaded")
                model.failure = failure
                supervisor = Supervisor(self.directory, self.broker, model, lambda: 1000)
                with self.assertRaises(TimeoutError):
                    supervisor.execute({})
                state = read_state(supervisor.path)
                self.assertEqual(state["phase"], phase)
                self.assertIsNotNone(read_state(self.path)["lease"])
                restarted = Supervisor(self.directory, self.broker, model, lambda: 1000)
                with self.assertRaisesRegex(Reject, "reconciliation_required"):
                    restarted.execute({})
                model.current = "unloaded"  # Operator verified and reconciled the mock upstream.
                restarted.acknowledge_quiescent(state["request_id"])
                self.assertIsNone(read_state(self.path)["lease"])

    def test_lost_release_response_recovers_without_second_inference(self):
        def lose_reply(action, request_id):
            result = self.broker.request(action, request_id)
            if action == "release":
                raise TimeoutError
            return result
        model = FakeModel("unloaded")
        supervisor = Supervisor(self.directory, self.broker, model, lambda: 1000)
        with patch.object(self.broker, "call", side_effect=lose_reply), self.assertRaises(TimeoutError):
            supervisor.execute({})
        self.assertEqual(read_state(supervisor.path)["phase"], "releasing")
        with self.assertRaisesRegex(Reject, "previous_request_reconciled"):
            supervisor.execute({})
        self.assertEqual(model.actions, ["load", "infer", "unload"])
        self.assertIsNone(read_state(supervisor.path))


def unix_server(directory, ready, started, finish, queued=False):
    class BlockingModel(FakeModel):
        def infer(self, evidence, *, allow_sleeping):
            started.set()
            if not finish.wait(5):
                raise TimeoutError
            result = super().infer(evidence, allow_sleeping=allow_sleeping)
            return {**result, "duration_ms": 1, "signal_hash": evidence["signal_hash"]}

    from inference_supervisor import deadline as supervisor_deadline

    signal.signal(signal.SIGALRM, supervisor_deadline)
    broker = Broker(directory, directory / "verified", lambda: MIN_AVAILABLE_KIB)
    broker.call = broker.request
    with Server(str(directory / "supervisor.sock"), SupervisorHandler) as server:
        server.relay_uid = os.getuid()
        server.supervisor = Supervisor(directory, broker, BlockingModel("unloaded"))
        if queued:
            from inference_queue import InferenceQueue
            from provider_contract import read_configuration
            server.queue = InferenceQueue(directory / "queue.sqlite")
            server.configuration = read_configuration(PILOT / "providers-v1.json")
        ready.set()
        server.serve_forever()


class SocketTests(IsolatedState):
    def test_disconnect_completes_cleanup_without_releasing_early(self):
        self.verified.touch()
        context = multiprocessing.get_context("fork")
        ready, started, finish = (context.Event() for _ in range(3))
        server = context.Process(target=unix_server, args=(self.directory, ready, started, finish))
        server.start()
        self.addCleanup(server.join, 5)
        self.addCleanup(server.terminate)
        self.assertTrue(ready.wait(5))
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(3)
            client.connect(str(self.directory / "supervisor.sock"))
            client.sendall(b"{}\n")
            self.assertEqual(json.loads(client.recv(1024))["status"], 422)
        request = {
            "fixture": "synthetic-guardian",
            "evidence": {
                "id": "places-001", "provider": "QA_PLACES_MOCK",
                "place_id": "synthetic-place-001", "signal_hash": "026a080ea29b1872",
                "company": "Clinica Sintetica Uno", "rating": 4.8, "review_count": 42,
            },
        }
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(self.directory / "supervisor.sock"))
            client.sendall(json.dumps(request).encode() + b"\n")
            self.assertTrue(started.wait(5))
        self.assertIsNotNone(read_state(self.path)["lease"])
        with self.assertRaises(Denied):
            run_competitor(self.directory, [sys.executable])
        finish.set()
        cutoff = time.monotonic() + 5
        journal = self.directory / "request.json"
        while read_state(journal) is not None and time.monotonic() < cutoff:
            time.sleep(0.01)
        self.assertIsNone(read_state(journal))
        self.assertIsNone(read_state(self.path)["lease"])


    def test_async_listener_accepts_waiting_jobs_and_replays_receipt(self):
        from inference_supervisor import common

        self.verified.touch()
        context = multiprocessing.get_context("fork")
        ready, started, finish = (context.Event() for _ in range(3))
        server = context.Process(target=unix_server, args=(self.directory, ready, started, finish, True))
        server.start()
        self.addCleanup(server.join, 5)
        self.addCleanup(server.terminate)
        self.assertTrue(ready.wait(5))

        def call(operation, job_id, **fields):
            with socket.socket(socket.AF_UNIX) as client:
                client.settimeout(3)
                client.connect(str(self.directory / "supervisor.sock"))
                body = {"operation": operation, "job_id": job_id, **fields}
                client.sendall(json.dumps(body).encode() + b"\n")
                with client.makefile("rb") as stream:
                    return json.loads(stream.readline())["body"]

        fixture = {"fixture": "synthetic-guardian", "evidence": common["SYNTHETIC_EVIDENCE"]}
        self.assertEqual(call("submit", "first", input=fixture)["phase"], "pending")
        self.assertTrue(started.wait(5))
        self.assertEqual(call("status", "first")["phase"], "active")
        self.assertEqual(call("submit", "second", input=fixture)["phase"], "pending")
        self.assertEqual(call("cancel", "second")["phase"], "cancelled")
        finish.set()
        cutoff = time.monotonic() + 5
        while time.monotonic() < cutoff:
            receipt = call("status", "first")
            if receipt["phase"] == "completed":
                break
            time.sleep(0.02)
        self.assertEqual(receipt["phase"], "completed")
        self.assertEqual(call("submit", "first", input=fixture), receipt)

    def test_sync_request_bypasses_queue_dispatch(self):
        from inference_supervisor import common

        self.verified.touch()
        context = multiprocessing.get_context("fork")
        ready, started, finish = (context.Event() for _ in range(3))
        server = context.Process(target=unix_server, args=(self.directory, ready, started, finish, True))
        server.start()
        self.addCleanup(server.join, 5)
        self.addCleanup(server.terminate)
        self.assertTrue(ready.wait(5))
        fixture = {"fixture": "synthetic-guardian", "evidence": common["SYNTHETIC_EVIDENCE"]}
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(3)
            client.connect(str(self.directory / "supervisor.sock"))
            client.sendall(json.dumps(fixture).encode() + b"\n")
            self.assertTrue(started.wait(5))
            finish.set()
            response = json.loads(client.recv(4096))
        self.assertEqual(response["status"], 200)
        self.assertEqual(response["body"]["signal_hash"], fixture["evidence"]["signal_hash"])


class SharedAdmissionTests(IsolatedState):
    def test_consumer_failure_blocks_qa_and_next_consumer(self):
        from shared_admission import admitted_consumer
        with self.assertRaises(TimeoutError), admitted_consumer(self.directory, "consumer"):
            raise TimeoutError
        with self.assertRaises(Busy), admitted_consumer(self.directory, "next"):
            pass
        supervisor = Supervisor(self.directory, None, None)
        with self.assertRaisesRegex(AdmissionDenied, "competing_operation_unreconciled"):
            supervisor.execute({})


def tls_server(directory, fingerprint, ready):
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_3
    tls.verify_mode = ssl.CERT_REQUIRED
    tls.load_verify_locations(cafile=directory / "ca.crt")
    tls.load_cert_chain(directory / "server.crt", directory / "server.key")
    signal.signal(signal.SIGALRM, deadline)
    with TLSServer(("127.0.0.1", 0), Handler) as server:
        server.tls = tls
        server.fingerprint = fingerprint
        server.broker = Broker(directory, directory / "verified", lambda: MIN_AVAILABLE_KIB)
        ready.send(server.server_port)
        ready.close()
        server.serve_forever()


class MTlsTests(IsolatedState):
    def test_only_pinned_client_can_use_fixed_operations(self):
        def openssl(*args):
            subprocess.run(["openssl", *args], cwd=self.directory, check=True, capture_output=True)
        openssl("req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
                "-nodes", "-subj", "/CN=LSS-QA-test-CA", "-days", "1", "-keyout", "ca.key", "-out", "ca.crt")
        (self.directory / "san").write_text("subjectAltName=IP:127.0.0.1\n")
        for name in ("server", "client", "other"):
            openssl("req", "-new", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1",
                    "-nodes", "-subj", "/CN=" + name, "-keyout", name + ".key", "-out", name + ".csr")
            options = ["-extfile", "san"] if name == "server" else []
            openssl("x509", "-req", "-in", name + ".csr", "-CA", "ca.crt", "-CAkey", "ca.key",
                    "-CAcreateserial", "-days", "1", "-out", name + ".crt", *options)
        time.sleep(1)
        fingerprint = hashlib.sha256(ssl.PEM_cert_to_DER_cert((self.directory / "client.crt").read_text())).hexdigest()
        self.verified.touch()
        context = multiprocessing.get_context("fork")
        receiver, sender = context.Pipe(duplex=False)
        server = context.Process(target=tls_server, args=(self.directory, fingerprint, sender))
        server.start()
        sender.close()
        try:
            self.assertTrue(receiver.poll(5))
            base = f"https://127.0.0.1:{receiver.recv()}"
            request_id = str(uuid4())

            def call(path, certificate=None, profile=PROFILE):
                tls = ssl.create_default_context(cafile=self.directory / "ca.crt")
                if certificate:
                    tls.load_cert_chain(self.directory / (certificate + ".crt"),
                                        self.directory / (certificate + ".key"))
                body = json.dumps({"profile": profile, "request_id": request_id}).encode()
                request = Request(base + path, body, {"Content-Type": "application/json"})
                with urlopen(request, context=tls, timeout=4) as response:
                    return json.load(response)

            with self.assertRaises((URLError, OSError)):
                call("/v1/reservations/acquire")
            with self.assertRaises(HTTPError) as wrong_identity:
                call("/v1/reservations/acquire", "other")
            self.assertEqual(wrong_identity.exception.code, 403)
            with self.assertRaises(HTTPError) as wrong_profile:
                call("/v1/reservations/acquire", "client", "pve-admin")
            self.assertEqual(wrong_profile.exception.code, 400)
            with self.assertRaises(HTTPError) as wrong_route:
                call("/models/load", "client")
            self.assertEqual(wrong_route.exception.code, 404)
            self.assertEqual(call("/v1/reservations/acquire", "client")["request_id"], request_id)
            self.assertEqual(call("/v1/reservations/release", "client"), {"released": True})
        finally:
            receiver.close()
            server.terminate()
            server.join(5)


class WorkflowCandidateTests(unittest.TestCase):
    def test_integrated_candidate_uses_fixed_internal_endpoint_without_credentials(self):
        path = LSS / "workflows/render_crm_import_qa.py"
        spec = importlib.util.spec_from_file_location("render", path)
        renderer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(renderer)
        queued = renderer.queued_candidate()
        self.assertFalse(queued["active"])
        self.assertGreaterEqual(queued["settings"]["executionTimeout"], 2200)
        self.assertIn("Wait for Inference Job", queued["connections"])
        graph = renderer.candidate()
        self.assertFalse(graph["active"])
        self.assertEqual(graph["id"], "LssCrmImportQa1")
        self.assertNotIn("crm-import-mock", json.dumps(graph))
        nodes = {node["name"]: node for node in graph["nodes"]}
        self.assertEqual(nodes["Send CRM Import"]["parameters"]["url"], "http://crm-api:8080" + renderer.ROUTE)
        self.assertIn("pack_candidate: lead.pack", nodes["Map CRM Lead Import"]["parameters"]["jsCode"])
        self.assertIn("response.data", nodes["Validate CRM Import Receipt"]["parameters"]["jsCode"])
        self.assertIn("INTEGRATED_QA", nodes["Validate CRM Import Receipt"]["parameters"]["jsCode"])
        self.assertFalse(any("credentials" in node for node in graph["nodes"]))


class ProviderPolicyTests(unittest.TestCase):
    def test_wait_alternative_reject_and_external_boundary(self):
        from provider_contract import Policy, Provider, read_configuration, select_provider

        primary, configured, policy = read_configuration(PILOT / "providers-v1.json")
        self.assertEqual(configured, ())
        self.assertEqual(policy, Policy.WAIT)
        other = Provider("mock", "isolated-mock", "sample", "mock-token")
        cloud = Provider("paid", "external", "sample", "cloud-token", external=True)
        availability = lambda provider: "BUSY" if provider == primary else "READY"
        self.assertIsNone(select_provider(primary, [other], availability))
        self.assertEqual(select_provider(primary, [cloud, other], availability, policy=Policy.ALTERNATIVE), other)
        with self.assertRaises(LookupError):
            select_provider(primary, [cloud], availability, policy=Policy.ALTERNATIVE)
        with self.assertRaises(LookupError):
            select_provider(primary, [other], availability, policy=Policy.REJECT)

        from provider_contract import InferenceRequest, InferenceResult, execute_selected

        selected = select_provider(primary, [other], availability, policy=Policy.ALTERNATIVE)
        request = InferenceRequest("test-correlation", "places-v1", "output-v1", 30, 80)

        def adapter(provider, job):
            return InferenceResult(job.correlation_id, provider.identity, provider.model,
                                   {"hypothesis": "INSUFFICIENT_EVIDENCE"}, 2)

        def validate(schema, output):
            return schema == "output-v1" and output == {"hypothesis": "INSUFFICIENT_EVIDENCE"}

        self.assertEqual(execute_selected(selected, request, adapter, validate).provider, "mock")
        with self.assertRaises(ValueError):
            execute_selected(selected, request, adapter, lambda *_: False)

    def test_queue_restart_timeout_cancellation_and_capacity(self):
        from inference_queue import FIXTURE, InferenceQueue, QueueUnavailable

        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "queue.sqlite"
            queue = InferenceQueue(path, capacity=2, ttl=10)
            queue.enqueue("first", FIXTURE, 100)
            queue.enqueue("second", FIXTURE, 105)
            with self.assertRaises(QueueUnavailable):
                queue.enqueue("full", FIXTURE, 105)
            self.assertIsNone(queue.claim(105, capacity_verified=False))
            self.assertEqual(queue.claim(105, capacity_verified=True), ("first", FIXTURE))
            restarted = InferenceQueue(path, capacity=2, ttl=10)
            self.assertFalse(restarted.cancel("first"))
            self.assertIsNone(restarted.claim(111, capacity_verified=True))
            with self.assertRaises(QueueUnavailable):
                restarted.reconcile("first", workload_terminated=False, cleanup_verified=True)
            self.assertTrue(restarted.reconcile("first", workload_terminated=True, cleanup_verified=True))
            self.assertEqual(restarted.claim(111, capacity_verified=True), ("second", FIXTURE))
            restarted.enqueue("cancel", FIXTURE, 111)
            self.assertTrue(restarted.cancel("cancel"))
            restarted.enqueue("expires", FIXTURE, 111)
            restarted.reconcile("second", workload_terminated=True, cleanup_verified=True)
            self.assertIsNone(restarted.claim(121, capacity_verified=True))


class SharedIngressTests(IsolatedState):
    def test_stream_disconnect_drains_upstream_and_reconciles(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Event, Thread

        from shared_admission import admitted_consumer
        from shared_ingress import SharedIngress, UpstreamUncertain

        seen = []
        disconnected = Event()

        class FakeUpstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def do_POST(self):
                seen.append((self.path, self.headers.get("Authorization"),
                             self.rfile.read(int(self.headers["Content-Length"]))))
                result = b"data: result\n\ndata: [DONE]\n\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(result)))
                self.end_headers()
                self.wfile.write(b"data: result\n\n")
                self.wfile.flush()
                if disconnected.wait(3):
                    self.wfile.write(b"data: [DONE]\n\n")

        with ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstream) as backend:
            thread = Thread(target=backend.serve_forever, daemon=True)
            thread.start()
            try:
                def admit(request_id):
                    return admitted_consumer(self.directory, request_id)

                def confirmed(_, path, status, tail, validator=None):
                    return path == "/v1/chat/completions" and status == 200 and tail.endswith(b"data: [DONE]\n\n")

                proxy = SharedIngress(backend.server_port, admit, confirmed)
                target = "/v1/chat/completions?autoload=false"
                headers = [("Authorization", "Bearer disposable"), ("Content-Type", "application/json")]
                request = b'{"stream":true}'

                def disconnect(_):
                    with self.assertRaises(Busy), admit("competitor"):
                        pass
                    disconnected.set()
                    raise BrokenPipeError

                proxy.forward("first", "POST", target, headers, request, lambda *_: None, disconnect)
                self.assertEqual(seen, [(target, "Bearer disposable", request)])
                self.assertIsNone(read_state(self.directory / "consumer.json"))

                with admit("in-flight"):
                    proxy.forward("health", "GET", "/health", [], b"", lambda *_: None, lambda _: None)
                    with self.assertRaises(Busy):
                        proxy.forward("second", "POST", target, headers, request, lambda *_: None, lambda _: None)
                self.assertEqual(len(seen), 1)

                proxy.confirm_termination = lambda *_: False
                with self.assertRaises(UpstreamUncertain):
                    proxy.forward("uncertain", "POST", target, headers, request, lambda *_: None, lambda _: None)
                self.assertEqual(read_state(self.directory / "consumer.json"), {"request_id": "uncertain"})
            finally:
                backend.shutdown()
                thread.join(5)

    def test_forward_post_sse_auth_and_marker_cleanup(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread

        from shared_ingress_server import IngressHandler

        seen = []

        class FakeUpstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length) if length else b""
                seen.append((self.path, self.headers.get("Authorization"), body))
                result = b'data: {"choices":[{"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Content-Length", str(len(result)))
                self.end_headers()
                self.wfile.write(result)

        with ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstream) as backend:
            thread = Thread(target=backend.serve_forever, daemon=True)
            thread.start()
            try:
                ingress_server = ThreadingHTTPServer(("127.0.0.1", 0), IngressHandler)
                ingress_server.backend_port = backend.server_port
                ingress_server.state_dir = self.directory
                ingress_thread = Thread(target=ingress_server.serve_forever, daemon=True)
                ingress_thread.start()
                try:
                    import urllib.request
                    request_body = b'{"stream":true}'
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{ingress_server.server_port}/v1/chat/completions",
                        data=request_body,
                        headers={"Authorization": "Bearer test-token", "Content-Type": "application/json"},
                        method="POST"
                    )
                    with urllib.request.urlopen(req, timeout=5) as response:
                        self.assertEqual(response.status, 200)
                        content = response.read()
                        self.assertIn(b"data:", content)
                        self.assertIn(b"[DONE]", content)

                    self.assertEqual(len(seen), 1)
                    path, auth, body = seen[0]
                    self.assertEqual(path, "/v1/chat/completions")
                    self.assertEqual(auth, "Bearer test-token")
                    self.assertEqual(body, request_body)

                    cutoff = time.monotonic() + 2
                    while read_state(self.directory / "consumer.json") is not None and time.monotonic() < cutoff:
                        time.sleep(0.01)
                    self.assertIsNone(read_state(self.directory / "consumer.json"))
                finally:
                    ingress_server.shutdown()
                    ingress_thread.join(5)
            finally:
                backend.shutdown()
                thread.join(5)

    def test_request_json_blocks_admission(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread

        from shared_ingress_server import IngressHandler

        write_state(self.directory / "request.json", {"phase": "active"})

        class FakeUpstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

        with ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstream) as backend:
            thread = Thread(target=backend.serve_forever, daemon=True)
            thread.start()
            try:
                ingress_server = ThreadingHTTPServer(("127.0.0.1", 0), IngressHandler)
                ingress_server.backend_port = backend.server_port
                ingress_server.state_dir = self.directory
                ingress_thread = Thread(target=ingress_server.serve_forever, daemon=True)
                ingress_thread.start()
                try:
                    import urllib.request
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{ingress_server.server_port}/v1/chat/completions",
                        data=b'{"test":true}',
                        headers={"Content-Type": "application/json"},
                        method="POST"
                    )
                    with self.assertRaises(urllib.error.HTTPError) as ctx:
                        urllib.request.urlopen(req, timeout=5)
                    self.assertEqual(ctx.exception.code, 429)
                finally:
                    ingress_server.shutdown()
                    ingress_thread.join(5)
            finally:
                backend.shutdown()
                thread.join(5)

    def test_confirm_termination_json_sse_and_5xx(self):
        from shared_ingress_server import confirm_termination
        from shared_ingress import UpstreamUncertain

        self.assertTrue(confirm_termination("POST", "/v1/chat/completions", 200, b'{"choices":[{"finish_reason":"stop"}]}'))
        self.assertTrue(confirm_termination("POST", "/v1/chat/completions", 200, b'data: {"choices":[{"finish_reason":"stop"}]}\n\ndata: [DONE]\n\n'))
        self.assertTrue(confirm_termination("GET", "/health", 200, b'{"status":"ok"}'))

        with self.assertRaises(UpstreamUncertain):
            confirm_termination("POST", "/v1/chat/completions", 500, b'{"error":"internal"}')

        with self.assertRaises(UpstreamUncertain):
            confirm_termination("POST", "/v1/chat/completions", 200, b'{"choices":[]}')

        with self.assertRaises(UpstreamUncertain):
            confirm_termination("POST", "/v1/chat/completions", 200, b'data: {"partial":true}\n\n')
        with self.assertRaises(UpstreamUncertain):
            confirm_termination("POST", "/v1/chat/completions", 200, b'{"choices":[')
        with self.assertRaises(UpstreamUncertain):
            confirm_termination("POST", "/v1/chat/completions", 200, b'{"choices":[{"finish_reason":null}]}')
        with self.assertRaises(UpstreamUncertain):
            confirm_termination("POST", "/v1/chat/completions", 200, b'data: ' + b'x' * 5000)

    def test_long_json_sse_and_4xx_complete_without_retaining_marker(self):
        from shared_ingress_server import confirm_termination
        from shared_ingress import UpstreamUncertain

        long_json = json.dumps({"choices": [{"finish_reason": "stop"}], "text": "x" * 10000}).encode()
        self.assertTrue(confirm_termination("POST", "/v1/chat/completions", 200, long_json))
        self.assertTrue(confirm_termination("POST", "/v1/chat/completions", 400, b'{"error":"invalid_request"}'))
        with self.assertRaises(UpstreamUncertain):
            confirm_termination("POST", "/v1/chat/completions", 200, b'data: {"partial":true}\n')
        long_sse = (b"data: " + b"x" * 10000 + b"\n\ndata: [DONE]\n\n")
        self.assertTrue(confirm_termination("POST", "/v1/chat/completions", 200, long_sse))

    def test_streaming_chat_validator_production_chunking(self):
        from shared_ingress import ChatCompletionValidator, UpstreamUncertain

        def validate_chunks(chunks, status=200):
            validator = ChatCompletionValidator()
            for chunk in chunks:
                validator.feed(chunk)
            return validator.finish(status)

        long_json = json.dumps({"choices": [{"finish_reason": "stop"}], "text": "x" * 10000}).encode()
        self.assertTrue(validate_chunks([long_json[i:i + 1000] for i in range(0, len(long_json), 1000)]))
        with self.assertRaises(UpstreamUncertain):
            validate_chunks([long_json[-4096:]])
        malformed_with_stop = b'{"choices":[{"finish_reason":"stop"}],"text":"' + b'x' * 10000
        with self.assertRaises(UpstreamUncertain):
            validate_chunks([malformed_with_stop[i:i + 1000] for i in range(0, len(malformed_with_stop), 1000)])
        with self.assertRaises(UpstreamUncertain):
            validate_chunks([b'{"choices":[{"finish_reason":null}]}'])
        incomplete_sse = (b'data: {"choices":[{"finish_reason":"stop"}],"text":"' + b'x' * 10000
                          + b'\n\ndata: partial\n\n')
        with self.assertRaises(UpstreamUncertain):
            validate_chunks([incomplete_sse[i:i + 1000] for i in range(0, len(incomplete_sse), 1000)])
        complete_sse = (b'data: {"choices":[{"finish_reason":"stop"}]}\n\n'
                        + b'data: {"choices":[]}\n\ndata: [DONE]\n\n')
        self.assertTrue(validate_chunks([complete_sse[i:i + 7] for i in range(0, len(complete_sse), 7)]))
        with self.assertRaises(UpstreamUncertain):
            validate_chunks([b'data: {"finish_reason":"stop"}\n\n: data: [DONE]\n\n'])
        with self.assertRaises(UpstreamUncertain):
            validate_chunks([b'data: {}\n\n: data: [DONE]\n\n' + b' ' * 50])
        with self.assertRaises(UpstreamUncertain):
            validate_chunks([b' ' * 100])
        with self.assertRaises(UpstreamUncertain):
            validate_chunks([b'{"choices":[{"finish_reason":"stop","extra":NaN}]}'])

    def test_slots_bound_concurrency(self):
        from threading import BoundedSemaphore

        slots = BoundedSemaphore(2)
        self.assertTrue(slots.acquire(blocking=False))
        self.assertTrue(slots.acquire(blocking=False))
        self.assertFalse(slots.acquire(blocking=False))
        slots.release()
        slots.release()

    def test_negative_content_length_rejected(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        import urllib.request

        from shared_ingress_server import IngressHandler

        class FakeUpstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

        with ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstream) as backend:
            thread = Thread(target=backend.serve_forever, daemon=True)
            thread.start()
            try:
                ingress_server = ThreadingHTTPServer(("127.0.0.1", 0), IngressHandler)
                ingress_server.backend_port = backend.server_port
                ingress_server.state_dir = self.directory
                ingress_thread = Thread(target=ingress_server.serve_forever, daemon=True)
                ingress_thread.start()
                try:
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{ingress_server.server_port}/v1/chat/completions",
                        data=b'{"test":true}',
                        headers={"Content-Type": "application/json"},
                        method="POST"
                    )
                    req.add_header("Content-Length", "-1")
                    with self.assertRaises(urllib.error.HTTPError) as ctx:
                        urllib.request.urlopen(req, timeout=5)
                    self.assertEqual(ctx.exception.code, 400)
                finally:
                    ingress_server.shutdown()
                    ingress_thread.join(5)
            finally:
                backend.shutdown()
                thread.join(5)

    def test_oserror_returns_502_without_details(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        import urllib.request

        from shared_ingress_server import IngressHandler

        class FakeUpstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_POST(self):
                raise OSError("simulated upstream failure")

        with ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstream) as backend:
            thread = Thread(target=backend.serve_forever, daemon=True)
            thread.start()
            try:
                ingress_server = ThreadingHTTPServer(("127.0.0.1", 0), IngressHandler)
                ingress_server.backend_port = backend.server_port
                ingress_server.state_dir = self.directory
                ingress_thread = Thread(target=ingress_server.serve_forever, daemon=True)
                ingress_thread.start()
                try:
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{ingress_server.server_port}/v1/chat/completions",
                        data=b'{"test":true}',
                        headers={"Content-Type": "application/json"},
                        method="POST"
                    )
                    with self.assertRaises(urllib.error.HTTPError) as ctx:
                        urllib.request.urlopen(req, timeout=5)
                    self.assertEqual(ctx.exception.code, 502)
                finally:
                    ingress_server.shutdown()
                    ingress_thread.join(5)
            finally:
                backend.shutdown()
                thread.join(5)

    def test_connection_closed_after_response(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        import socket

        from shared_ingress_server import IngressHandler

        class FakeUpstream(BaseHTTPRequestHandler):
            def log_message(self, *_):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Length", "0")
                self.end_headers()

        with ThreadingHTTPServer(("127.0.0.1", 0), FakeUpstream) as backend:
            thread = Thread(target=backend.serve_forever, daemon=True)
            thread.start()
            try:
                ingress_server = ThreadingHTTPServer(("127.0.0.1", 0), IngressHandler)
                ingress_server.backend_port = backend.server_port
                ingress_server.state_dir = self.directory
                ingress_thread = Thread(target=ingress_server.serve_forever, daemon=True)
                ingress_thread.start()
                try:
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
                        sock.connect(("127.0.0.1", ingress_server.server_port))
                        sock.sendall(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n")
                        response = sock.recv(4096)
                        self.assertIn(b"HTTP/1.1 200", response)
                        self.assertEqual(sock.recv(1), b"", "Connection should be closed after response")
                finally:
                    ingress_server.shutdown()
                    ingress_thread.join(5)
            finally:
                backend.shutdown()
                thread.join(5)
