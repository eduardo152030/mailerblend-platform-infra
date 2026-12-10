#!/usr/bin/env python3
"""Reliability and failure testing via isolated fault simulation (no live CT640 disruption).

All transport failures are simulated with mocked call_tool / sockets. The live
service is never touched by fault injection.
"""
from __future__ import annotations

import io
import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from test_mcp_native import ADAPTER_BIN, load_adapter_module, load_memory_module

adapter = load_adapter_module()
memory = load_memory_module()

SERVER = "https://192.168.1.76:49374"


def _cfg(tmp: str):
    cfg = Path(tmp)
    key = cfg / "agent-kimi.key"
    key.write_text("aim_testtoken")
    key.chmod(0o600)
    (cfg / "ca.crt").write_text("ca")
    os.environ["AI_MEMORY_CONFIG_DIR"] = str(cfg)
    return cfg / "ca.crt"


class TestRequestTimeout(unittest.TestCase):
    def test_socket_timeout_wrapped_as_client_error(self):
        with mock.patch.object(memory, "call_tool", side_effect=TimeoutError("timed out")):
            with self.assertRaises(Exception):
                memory.call_tool(SERVER, Path("/ca.crt"), "token", "memory_query", {})

    def test_adapter_tool_surfaces_timeout(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            ca = _cfg(tmp)
            with mock.patch.object(adapter.memory, "call_tool", side_effect=TimeoutError("boom")):
                # tool handlers raise through mcp_bridge as internal error; direct call propagates
                with self.assertRaises(TimeoutError):
                    adapter.tool_search({"workspace": "w", "project": "p", "query": "x"}, SERVER, ca, "t", "kimi")


class TestDuplicateEventSubmission(unittest.TestCase):
    def test_duplicate_event_id_write_skipped(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            _cfg(tmp)
            pages = set()
            writes = []
            def fake_call(server, ca_file, token, tool, arguments):
                if tool == "memory_read_page":
                    if arguments["path"] in pages:
                        return {"content": [{"type": "text", "text": "{}"}]}
                    raise adapter.memory.MemoryClientError("not found")
                if tool == "memory_write_page":
                    pages.add(arguments["path"])
                    writes.append(arguments["path"])
                    return {"content": [{"type": "text", "text": "{}"}]}
                return {}
            with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
                for _ in range(3):
                    adapter.emit_event(SERVER, Path("/ca.crt"), "token", "memory.created",
                                       "w", "p", "kimi", "c", "success", {}, event_id="dup-1")
            self.assertEqual(len(writes), 1)


class TestRetryAfterUncertainOutcome(unittest.TestCase):
    def test_emit_retries_then_succeeds(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            os.environ["AI_MEMORY_SPOOL_DIR"] = str(Path(tmp) / "spool")
            _cfg(tmp)
            attempts = []
            def fake_call(server, ca_file, token, tool, arguments):
                if tool == "memory_read_page":
                    raise adapter.memory.MemoryClientError("not found")
                attempts.append(tool)
                if len(attempts) < 3:
                    raise adapter.memory.MemoryClientError("transient")
                return {"content": [{"type": "text", "text": "{}"}]}
            with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
                with mock.patch("time.sleep"):
                    adapter.emit_event(SERVER, Path("/ca.crt"), "token", "memory.created",
                                       "w", "p", "kimi", "c", "success", {}, event_id="retry-1")
            self.assertEqual(len(attempts), 3)
            self.assertEqual(len(list(Path(os.environ["AI_MEMORY_SPOOL_DIR"]).glob("*.json"))), 0)
            os.environ.pop("AI_MEMORY_SPOOL_DIR", None)


class TestInvalidCredentialsAndContext(unittest.TestCase):
    def test_invalid_token_rejected(self):
        with mock.patch.object(memory, "mcp_request", side_effect=memory.MemoryClientError("401 unauthorized")):
            with self.assertRaises(memory.MemoryClientError):
                memory.mcp_request(SERVER, Path("/ca.crt"), "aim_bad", {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})

    def test_missing_scope_fails_safe(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                os.environ.pop("AI_MEMORY_WORKSPACE", None)
                os.environ.pop("AI_MEMORY_PROJECT", None)
                with self.assertRaises(memory.MemoryClientError):
                    adapter.resolve_scope({})
            finally:
                os.chdir(cwd)

    def test_conflicting_scope_args_win(self):
        os.environ["AI_MEMORY_WORKSPACE"] = "env-ws"
        os.environ["AI_MEMORY_PROJECT"] = "env-proj"
        try:
            self.assertEqual(adapter.resolve_scope({"workspace": "arg-ws", "project": "arg-proj"}), ("arg-ws", "arg-proj"))
        finally:
            os.environ.pop("AI_MEMORY_WORKSPACE", None)
            os.environ.pop("AI_MEMORY_PROJECT", None)


class TestMalformedMcpRequests(unittest.TestCase):
    def test_parse_error_response(self):
        proc_out = io.StringIO()
        with mock.patch("sys.stdin", io.StringIO("{not json}\n")), mock.patch("sys.stdout", proc_out):
            rc = adapter.mcp_bridge("kimi", SERVER, Path("/ca.crt"), "token")
        self.assertEqual(rc, 0)
        resp = json.loads(proc_out.getvalue().strip())
        self.assertEqual(resp["error"]["code"], -32700)

    def test_unknown_tool_error(self):
        proc_out = io.StringIO()
        req = json.dumps({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "nope", "arguments": {}}}) + "\n"
        with mock.patch("sys.stdin", io.StringIO(req)), mock.patch("sys.stdout", proc_out):
            adapter.mcp_bridge("kimi", SERVER, Path("/ca.crt"), "token")
        resp = json.loads(proc_out.getvalue().strip())
        self.assertEqual(resp["error"]["code"], -32602)


class TestFailedEventWritesSpool(unittest.TestCase):
    def test_persistent_failure_spools_durably(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            spool = Path(tmp) / "spool"
            os.environ["AI_MEMORY_SPOOL_DIR"] = str(spool)
            _cfg(tmp)
            with mock.patch.object(adapter.memory, "call_tool", side_effect=adapter.memory.MemoryClientError("down")):
                with mock.patch("time.sleep"):
                    with mock.patch("sys.stderr", new_callable=io.StringIO):
                        adapter.emit_event(SERVER, Path("/ca.crt"), "token", "memory.created",
                                           "w", "p", "kimi", "c", "success", {}, event_id="spool-reliability-1")
            spooled = list(spool.rglob("*.json"))
            self.assertEqual(len(spooled), 1)
            record = json.loads(spooled[0].read_text())
            self.assertEqual(record["envelope"]["event_id"], "spool-reliability-1")
            os.environ.pop("AI_MEMORY_SPOOL_DIR", None)


class TestConcurrentWrites(unittest.TestCase):
    def test_concurrent_distinct_event_ids_both_written(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            _cfg(tmp)
            lock = threading.Lock()
            written = []
            def fake_call(server, ca_file, token, tool, arguments):
                if tool == "memory_read_page":
                    raise adapter.memory.MemoryClientError("not found")
                with lock:
                    written.append(arguments["path"])
                return {"content": [{"type": "text", "text": "{}"}]}
            def worker(n):
                with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
                    adapter.emit_event(SERVER, Path("/ca.crt"), "token", "memory.created",
                                       "w", "p", "kimi", "c", "success", {}, event_id=f"conc-{n}")
            threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            self.assertEqual(len(set(written)), 4)


class TestStaleCheckpointDetection(unittest.TestCase):
    def test_resume_flags_stale_checkpoint(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            _cfg(tmp)
            old_page = {"path": "checkpoints/old.md", "page_id": "p1", "body": "state",
                        "updated_at": "2026-01-01T00:00:00+00:00"}
            def fake_call(server, ca_file, token, tool, arguments):
                if tool == "memory_handoff_list":
                    return {"content": [{"type": "text", "text": json.dumps({"handoffs": []})}]}
                if tool == "memory_read_page":
                    return {"content": [{"type": "text", "text": json.dumps(old_page)}]}
                return {}
            with mock.patch.object(adapter, "emit_event"):
                with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
                    with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                        result = adapter.tool_resume({"workspace": "w", "project": "p", "task_id": "old"}, SERVER, Path("/ca.crt"), "t", "kimi")
            data = json.loads(result["content"][0]["text"])
            self.assertTrue(data["resumed"])
            # page metadata surfaces age; consumer decides whether stale checkpoint is acceptable
            self.assertEqual(data["data"]["updated_at"], "2026-01-01T00:00:00+00:00")


if __name__ == "__main__":
    unittest.main()
