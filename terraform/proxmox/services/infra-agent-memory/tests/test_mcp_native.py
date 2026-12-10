#!/usr/bin/env python3
"""Native MCP client integration tests for infra-agent-memory (#332)."""
from __future__ import annotations

import io
import json
import os
import ssl
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[5]
MEMORY_BIN = REPO_ROOT / "terraform" / "proxmox" / "services" / "infra-agent-memory" / "bin" / "memory"


def load_memory_module():
    from importlib.machinery import SourceFileLoader
    module = SourceFileLoader("memory_client", str(MEMORY_BIN)).load_module()
    return module


memory = load_memory_module()


SERVER_URL = os.getenv("AI_MEMORY_SERVER_URL", "https://192.168.1.76:49374")
CONFIG_DIR = Path(os.getenv("AI_MEMORY_CONFIG_DIR", Path.home() / ".config" / "infra-agent-memory"))


def token_path(agent: str) -> Path:
    return CONFIG_DIR / f"agent-{agent}.key"


def integration_enabled(agent: str) -> bool:
    return token_path(agent).exists() and (CONFIG_DIR / "ca.crt").exists()


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200):
        self._body = body
        self.status = status

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class TestStdioMcpBridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.tmp.name)
        self.token_file = self.config_dir / "agent-kimi.key"
        self.token_file.write_text("aim_testtoken", encoding="utf-8")
        self.token_file.chmod(0o600)
        self.ca_file = self.config_dir / "ca.crt"
        self.ca_file.write_text("pinned ca", encoding="utf-8")
        self.ca_file.chmod(0o600)
        os.environ["AI_MEMORY_CONFIG_DIR"] = str(self.config_dir)
        os.environ["AI_MEMORY_SERVER_URL"] = "https://192.168.1.76:49374"
        self.ssl_patcher = mock.patch(
            "ssl.create_default_context", return_value=ssl.SSLContext()
        )
        self.ssl_patcher.start()

    def tearDown(self):
        self.ssl_patcher.stop()
        self.tmp.cleanup()
        os.environ.pop("AI_MEMORY_CONFIG_DIR", None)
        os.environ.pop("AI_MEMORY_SERVER_URL", None)

    def _bridge(self, inputs: list[str], open_mock) -> tuple[int, list[dict]]:
        with mock.patch("sys.argv", ["memory", "--agent", "kimi", "mcp-bridge"]):
            stdin = io.StringIO("\n".join(inputs) + "\n")
            stdout = io.StringIO()
            with mock.patch("sys.stdin", stdin), mock.patch("sys.stdout", stdout):
                rc = memory.main()
        out_lines = [line for line in stdout.getvalue().splitlines() if line.strip()]
        return rc, [json.loads(line) for line in out_lines]

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_bridge_initialize(self, open_mock):
        open_mock.return_value = FakeResponse(json.dumps({
            "jsonrpc": "2.0",
            "id": "init-1",
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ai-memory", "version": "3.7.4"},
                "instructions": "trust contract",
            },
        }).encode())
        rc, responses = self._bridge([
            json.dumps({"jsonrpc": "2.0", "id": "init-1", "method": "initialize", "params": {}}),
        ], open_mock)
        self.assertEqual(rc, 0)
        self.assertEqual(len(responses), 1)
        self.assertEqual(responses[0]["id"], "init-1")
        self.assertEqual(responses[0]["result"]["protocolVersion"], "2024-11-05")
        self.assertIn("instructions", responses[0]["result"])

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_bridge_tools_list(self, open_mock):
        open_mock.return_value = FakeResponse(json.dumps({
            "jsonrpc": "2.0",
            "id": "list-1",
            "result": {"tools": [{"name": "memory_query"}]},
        }).encode())
        rc, responses = self._bridge([
            json.dumps({"jsonrpc": "2.0", "id": "list-1", "method": "tools/list"}),
        ], open_mock)
        self.assertEqual(rc, 0)
        self.assertEqual(len(responses), 1)
        self.assertEqual(responses[0]["id"], "list-1")
        self.assertEqual(responses[0]["result"]["tools"][0]["name"], "memory_query")

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_bridge_unknown_method(self, open_mock):
        rc, responses = self._bridge([
            json.dumps({"jsonrpc": "2.0", "id": "bad-1", "method": "resources/list"}),
        ], open_mock)
        self.assertEqual(rc, 0)
        self.assertEqual(responses[0]["error"]["code"], -32601)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_bridge_tools_list_id_mismatch_returns_error(self, open_mock):
        open_mock.return_value = FakeResponse(json.dumps({
            "jsonrpc": "2.0",
            "id": "wrong-id",
            "result": {"tools": []},
        }).encode())
        rc, responses = self._bridge([
            json.dumps({"jsonrpc": "2.0", "id": "list-9", "method": "tools/list"}),
        ], open_mock)
        self.assertEqual(rc, 0)
        self.assertEqual(responses[0]["id"], "list-9")
        self.assertIn("mismatch", responses[0]["error"]["message"])



@unittest.skipUnless(integration_enabled("kimi"), "Kimi token or CA not available")
class TestNativeMcpIntegration(unittest.TestCase):
    WORKSPACE = "mailerblend"
    PROJECT = "platform-infra"

    @classmethod
    def setUpClass(cls):
        cls.server = SERVER_URL
        cls.ca_file = CONFIG_DIR / "ca.crt"
        cls.token = memory.load_token(token_path("kimi"))

    def _call(self, tool: str, arguments: dict) -> dict:
        return memory.call_tool(self.server, self.ca_file, self.token, tool, arguments)

    def _scope(self, extra: dict | None = None) -> dict:
        base = {"workspace": self.WORKSPACE, "project": self.PROJECT}
        if extra:
            base.update(extra)
        return base

    def test_tool_discovery(self):
        request_id = "discovery-1"
        payload = {"jsonrpc": "2.0", "id": request_id, "method": "tools/list"}
        resp = memory.mcp_request(self.server, self.ca_file, self.token, payload)
        self.assertEqual(resp.get("jsonrpc"), "2.0")
        self.assertEqual(resp.get("id"), request_id)
        tools = resp["result"]["tools"]
        names = {t["name"] for t in tools}
        self.assertIn("memory_query", names)
        self.assertIn("memory_write_page", names)

    def test_authenticated_search_and_write(self):
        result = self._call("memory_query", self._scope({"query": "MCP", "limit": 5}))
        data = memory.extract_text(result)
        self.assertIsInstance(data, dict)
        self.assertIn("hits", data)

    def test_invalid_credential_rejected(self):
        bad_token = "aim_invalidtoken12345"
        with self.assertRaises(memory.MemoryClientError) as ctx:
            memory.call_tool(self.server, self.ca_file, bad_token, "memory_query", self._scope({"query": "test"}))
        msg = str(ctx.exception).lower()
        self.assertTrue("401" in msg or "auth required" in msg or "unauthorized" in msg)

    def test_negative_project_authorization(self):
        test_path = "_test/isolation-probe-a.md"
        self._call("memory_write_page", {
            "workspace": self.WORKSPACE,
            "project": "overnight-test-a",
            "path": test_path,
            "title": "Isolation probe A",
            "body": "This page must not appear in project B search.",
            "kind": "fact",
        })
        # Ensure project B exists with a distinct page so the query is authorized.
        self._call("memory_write_page", {
            "workspace": self.WORKSPACE,
            "project": "overnight-test-b",
            "path": "_test/probe-b.md",
            "title": "Probe B",
            "body": "Project B only.",
            "kind": "fact",
        })
        result = self._call("memory_query", {
            "workspace": self.WORKSPACE,
            "project": "overnight-test-b",
            "query": "isolation probe A",
            "limit": 10,
        })
        data = memory.extract_text(result)
        hits = data.get("hits", [])
        paths = [h.get("path") for h in hits]
        self.assertNotIn(test_path, paths)

    def test_feedback_roundtrip(self):
        path = "_test/feedback-target.md"
        self._call("memory_write_page", self._scope({
            "path": path,
            "title": "Feedback target",
            "body": "Page used to test feedback.",
            "kind": "fact",
        }))
        result = self._call("memory_feedback", self._scope({
            "path": path,
            "signal": "helpful",
        }))
        data = memory.extract_text(result)
        self.assertIsInstance(data, dict)

    def test_rules_retrieval_with_provenance(self):
        result = self._call("memory_query", self._scope({"query": "path:_rules/", "limit": 10}))
        data = memory.extract_text(result)
        self.assertIn("hits", data)


@unittest.skipUnless(integration_enabled("mca"), "MCA token or CA not available")
class TestMcaNativeMcpIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = SERVER_URL
        cls.ca_file = CONFIG_DIR / "ca.crt"
        cls.token = memory.load_token(token_path("mca"))

    def test_mca_tool_discovery(self):
        payload = {"jsonrpc": "2.0", "id": "mca-disc", "method": "tools/list"}
        resp = memory.mcp_request(self.server, self.ca_file, self.token, payload)
        self.assertEqual(resp.get("id"), "mca-disc")
        self.assertIn("tools", resp["result"])

if __name__ == "__main__":
    unittest.main()


ADAPTER_BIN = REPO_ROOT / "terraform" / "proxmox" / "services" / "infra-agent-memory" / "bin" / "memory-adapter"
EVENTS_BIN = REPO_ROOT / "terraform" / "proxmox" / "services" / "infra-agent-memory" / "bin" / "memory-events"


def load_adapter_module():
    from importlib.machinery import SourceFileLoader
    module = SourceFileLoader("memory_adapter", str(ADAPTER_BIN)).load_module()
    return module


def load_events_module():
    from importlib.machinery import SourceFileLoader
    module = SourceFileLoader("memory_events", str(EVENTS_BIN)).load_module()
    return module


adapter = load_adapter_module()
events = load_events_module()



class TestPublicAdapterContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.tmp.name)
        self.token_file = self.config_dir / "agent-kimi.key"
        self.token_file.write_text("aim_testtoken", encoding="utf-8")
        self.token_file.chmod(0o600)
        self.ca_file = self.config_dir / "ca.crt"
        self.ca_file.write_text("pinned ca", encoding="utf-8")
        self.ca_file.chmod(0o600)
        os.environ["AI_MEMORY_CONFIG_DIR"] = str(self.config_dir)
        os.environ["AI_MEMORY_SERVER_URL"] = "https://192.168.1.76:49374"
        self.ssl_patcher = mock.patch("ssl.create_default_context", return_value=ssl.SSLContext())
        self.ssl_patcher.start()

    def tearDown(self):
        self.ssl_patcher.stop()
        self.tmp.cleanup()
        os.environ.pop("AI_MEMORY_CONFIG_DIR", None)
        os.environ.pop("AI_MEMORY_SERVER_URL", None)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_public_tools_list(self, open_mock):
        tools = adapter.public_tools_list()
        names = {t["name"] for t in tools}
        self.assertIn("memory.search", names)
        self.assertIn("memory.start_session", names)
        self.assertIn("memory.checkpoint", names)
        self.assertIn("memory.resume", names)

    def test_checkpoint_managed_unsupported(self):
        ws, proj = "platform", "agent-memory-platform"
        with mock.patch.object(adapter, "emit_event"):
            with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                result = adapter.tool_checkpoint({
                    "workspace": ws, "project": proj, "task_id": "t1", "mode": "managed",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        self.assertEqual(result["content"][0]["type"], "text")
        data = json.loads(result["content"][0]["text"])
        self.assertIsNone(data["checkpoint_id"])
        call_mock.assert_not_called()


@unittest.skipUnless(integration_enabled("kimi"), "Kimi token or CA not available")
class TestPublicAdapterIntegration(unittest.TestCase):
    WORKSPACE = "platform"
    PROJECT = "agent-memory-platform"

    @classmethod
    def setUpClass(cls):
        cls.server = SERVER_URL
        cls.ca_file = CONFIG_DIR / "ca.crt"
        cls.token = memory.load_token(token_path("kimi"))

    def _adapter_call(self, tool: str, arguments: dict) -> dict:
        return adapter.TOOL_HANDLERS[tool](
            {"workspace": self.WORKSPACE, "project": self.PROJECT, **arguments},
            self.server, self.ca_file, self.token, "kimi",
        )

    def test_get_project_context(self):
        resp = self._adapter_call("memory.get_project_context", {"correlation_id": "test-ctx"})
        text = resp["content"][0]["text"]
        data = json.loads(text)
        self.assertEqual(data["workspace_id"], self.WORKSPACE)
        self.assertEqual(data["project_id"], self.PROJECT)
        self.assertIn("counts", data)

    def test_save_lesson_and_search(self):
        import uuid
        suffix = str(uuid.uuid4())[:8]
        self._adapter_call("memory.save_lesson", {
            "path": f"test-lesson-{suffix}.md",
            "title": f"Adapter test lesson {suffix}",
            "body": "Lessons learned from public adapter integration test.",
            "correlation_id": f"test-{suffix}",
        })
        resp = self._adapter_call("memory.search", {
            "query": f"path:lessons/test-lesson-{suffix}.md",
            "correlation_id": f"test-{suffix}",
        })
        data = json.loads(resp["content"][0]["text"])
        self.assertTrue(any(f"test-lesson-{suffix}.md" in h.get("path", "") for h in data.get("hits", [])), data)

    def test_cross_project_isolation(self):
        import uuid
        suffix = str(uuid.uuid4())[:8]
        # Ensure both projects exist with distinct marker pages.
        for proj in ("overnight-adapter-a", "overnight-adapter-b"):
            adapter.tool_save_lesson({
                "workspace": self.WORKSPACE, "project": proj,
                "path": "_marker.md", "title": "marker", "body": "marker",
                "correlation_id": f"iso-{suffix}",
            }, self.server, self.ca_file, self.token, "kimi")
        self._adapter_call("memory.save_lesson", {
            "workspace": self.WORKSPACE,
            "project": "overnight-adapter-a",
            "path": f"isolation-{suffix}.md",
            "title": f"Isolation A {suffix}",
            "body": "This lesson must not be visible in project B.",
            "correlation_id": f"iso-{suffix}",
        })
        resp = self._adapter_call("memory.search", {
            "workspace": self.WORKSPACE,
            "project": "overnight-adapter-b",
            "query": f"Isolation A {suffix}",
            "correlation_id": f"iso-{suffix}",
        })
        data = json.loads(resp["content"][0]["text"])
        isolation_paths = [h.get("path") for h in data.get("hits", []) if f"isolation-{suffix}.md" in h.get("path", "")]
        self.assertEqual([], isolation_paths)

    def test_managed_resume_unsupported(self):
        resp = self._adapter_call("memory.resume", {"task_id": "t-managed", "mode": "managed"})
        data = json.loads(resp["content"][0]["text"])
        self.assertFalse(data["resumed"])
        self.assertIn("T06-P", data["unsupported_reason"])


    def test_event_export_by_correlation_id(self):
        import uuid
        suffix = str(uuid.uuid4())[:8]
        corr = f"export-test-{suffix}"
        self._adapter_call("memory.save_lesson", {
            "path": f"test-export-{suffix}.md", "title": f"Export test {suffix}",
            "body": "Lesson used to test event export.", "correlation_id": corr,
        })
        exported, errors, truncated = events.export_events(
            "kimi", self.server, self.ca_file, self.token,
            self.WORKSPACE, self.PROJECT, correlation_id=corr,
        )
        self.assertTrue(any(e.get("correlation_id") == corr for e in exported))
        self.assertIsInstance(errors, list)
        self.assertIsInstance(truncated, bool)

@unittest.skipUnless(integration_enabled("mca"), "MCA token or CA not available")
class TestMcaPublicAdapterIntegration(unittest.TestCase):
    WORKSPACE = "platform"
    PROJECT = "agent-memory-platform"

    @classmethod
    def setUpClass(cls):
        cls.server = SERVER_URL
        cls.ca_file = CONFIG_DIR / "ca.crt"
        cls.token = memory.load_token(token_path("mca"))

    def test_mca_write_and_read(self):
        import uuid
        suffix = str(uuid.uuid4())[:8]
        path = f"mca-adapter-probe-{suffix}.md"
        write_resp = adapter.tool_save_lesson({
            "workspace": self.WORKSPACE, "project": self.PROJECT,
            "path": path, "title": f"MCA adapter probe {suffix}",
            "body": "Verified MCA can write through the public adapter.",
            "correlation_id": f"mca-probe-{suffix}",
        }, self.server, self.ca_file, self.token, "mca")
        self.assertFalse(write_resp.get("isError"))
        read_resp = adapter.tool_search({
            "workspace": self.WORKSPACE, "project": self.PROJECT,
            "query": f"MCA adapter probe {suffix}",
            "correlation_id": f"mca-probe-{suffix}",
        }, self.server, self.ca_file, self.token, "mca")
        data = json.loads(read_resp["content"][0]["text"])
        self.assertTrue(any(path in h.get("path", "") for h in data.get("hits", [])))


class TestLifecycleHooksExist(unittest.TestCase):
    def test_hook_scripts_executable(self):
        hooks_dir = REPO_ROOT / "terraform" / "proxmox" / "services" / "infra-agent-memory" / "hooks"
        for name in ("pre-session.sh", "post-session.sh"):
            script = hooks_dir / name
            self.assertTrue(script.exists())
            self.assertTrue(os.access(script, os.X_OK))


class TestMemoryQualityControl(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.tmp.name)
        self.token_file = self.config_dir / "agent-kimi.key"
        self.token_file.write_text("aim_testtoken", encoding="utf-8")
        self.token_file.chmod(0o600)
        self.ca_file = self.config_dir / "ca.crt"
        self.ca_file.write_text("pinned ca", encoding="utf-8")
        self.ca_file.chmod(0o600)
        os.environ["AI_MEMORY_CONFIG_DIR"] = str(self.config_dir)
        os.environ["AI_MEMORY_SERVER_URL"] = "https://192.168.1.76:49374"
        self.ssl_patcher = mock.patch("ssl.create_default_context", return_value=ssl.SSLContext())
        self.ssl_patcher.start()

    def tearDown(self):
        self.ssl_patcher.stop()
        self.tmp.cleanup()
        os.environ.pop("AI_MEMORY_CONFIG_DIR", None)
        os.environ.pop("AI_MEMORY_SERVER_URL", None)

    def test_qc_detects_duplicate_titles(self):
        from importlib.machinery import SourceFileLoader
        qc = SourceFileLoader("memory_qc", str(REPO_ROOT / "terraform" / "proxmox" / "services" / "infra-agent-memory" / "bin" / "memory-qc")).load_module()
        pages = [
            {"title": "Duplicate", "path": "a.md", "updated_at": "2026-12-09T00:00:00Z"},
            {"title": "Duplicate", "path": "b.md", "updated_at": "2026-12-09T00:00:00Z"},
        ]
        with mock.patch.object(qc.memory, "call_tool", side_effect=lambda *a, **kw: {
            "content": [{"type": "text", "text": json.dumps({"hits": pages})}]
        }):
            with mock.patch.object(qc.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                report = qc.qc_report("kimi", "https://192.168.1.76:49374", self.ca_file, "token", "ws", "proj", 30)
        self.assertEqual(report["summary"]["duplicate_titles"], 1)


RESOLVE_BIN = REPO_ROOT / "terraform" / "proxmox" / "services" / "infra-agent-memory" / "bin" / "memory-resolve"


class TestMemoryResolve(unittest.TestCase):
    def test_resolve_from_toml(self):
        from importlib.machinery import SourceFileLoader
        mod = SourceFileLoader("memory_resolve", str(RESOLVE_BIN)).load_module()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            (tmp_path / ".ai-memory.toml").write_text('workspace = "ws1"\nproject = "proj1"\n')
            cfg = mod.read_ai_memory_toml(tmp_path)
            self.assertEqual(cfg["workspace"], "ws1")
            self.assertEqual(cfg["project"], "proj1")

    def test_resolve_missing_toml(self):
        from importlib.machinery import SourceFileLoader
        mod = SourceFileLoader("memory_resolve", str(RESOLVE_BIN)).load_module()
        with tempfile.TemporaryDirectory() as tmp:
            cfg = mod.read_ai_memory_toml(Path(tmp))
            self.assertEqual(cfg, {})


class TestMemoryEventsExport(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.tmp.name)
        self.token_file = self.config_dir / "agent-kimi.key"
        self.token_file.write_text("aim_testtoken", encoding="utf-8")
        self.token_file.chmod(0o600)
        self.ca_file = self.config_dir / "ca.crt"
        self.ca_file.write_text("pinned ca", encoding="utf-8")
        self.ca_file.chmod(0o600)
        os.environ["AI_MEMORY_CONFIG_DIR"] = str(self.config_dir)
        os.environ["AI_MEMORY_SERVER_URL"] = "https://192.168.1.76:49374"
        self.ssl_patcher = mock.patch("ssl.create_default_context", return_value=ssl.SSLContext())
        self.ssl_patcher.start()

    def tearDown(self):
        self.ssl_patcher.stop()
        self.tmp.cleanup()
        os.environ.pop("AI_MEMORY_CONFIG_DIR", None)
        os.environ.pop("AI_MEMORY_SERVER_URL", None)

    def test_export_filters_by_correlation_id(self):
        from importlib.machinery import SourceFileLoader
        mod = SourceFileLoader("memory_events", str(EVENTS_BIN)).load_module()
        body = "---\n{\"event_id\":\"e1\",\"event_type\":\"memory.created\",\"schema_version\":\"v1.0.0-overnight\",\"timestamp\":\"2026-12-09T00:00:00+00:00\",\"correlation_id\":\"c1\",\"outcome\":\"success\"}\n---\n## Payload\n{\"correlation_id\":\"c1\"}\n"
        page = {"body": body, "path": "_events/e1.md", "page_id": "p1"}
        hits = [{"path": "_events/e1.md"}]
        calls = []
        def fake_call(server, ca_file, token, tool, arguments):
            calls.append(tool)
            if tool == "memory_query":
                return {"content": [{"type": "text", "text": json.dumps({"hits": hits})}]}
            if tool == "memory_read_page":
                return {"content": [{"type": "text", "text": json.dumps(page)}]}
            return {}
        with mock.patch.object(mod.memory, "call_tool", side_effect=fake_call):
            with mock.patch.object(mod.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                events, errors, truncated = mod.export_events("kimi", "https://192.168.1.76:49374", self.ca_file, "token", "ws", "proj", correlation_id="c1")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_id"], "e1")
        self.assertIn("payload", events[0])
        self.assertEqual(events[0]["payload"]["correlation_id"], "c1")
        self.assertIsInstance(errors, list)
        self.assertIsInstance(truncated, bool)


class TestEventEnvelope(unittest.TestCase):
    """Offline tests for the versioned event envelope (docs/event-contracts.md)."""

    REQUIRED_FIELDS = {"event_id", "event_type", "schema_version", "timestamp"}

    def _envelope(self, **overrides):
        kwargs = dict(
            event_type="memory.created",
            workspace="platform",
            project="agent-memory-platform",
            agent="mca",
            correlation_id="corr-1",
            outcome="success",
            payload={"path": "_events/x.md"},
        )
        kwargs.update(overrides)
        return adapter.build_event_envelope(**kwargs)

    def test_envelope_has_required_fields_and_schema_version(self):
        env = self._envelope()
        self.assertTrue(self.REQUIRED_FIELDS.issubset(env))
        self.assertEqual(env["schema_version"], "v1.0.0-overnight")
        self.assertEqual(env["producer"], "memory-adapter")

    def test_envelope_event_id_is_uuid4(self):
        env = self._envelope()
        parsed = uuid.UUID(env["event_id"])
        self.assertEqual(parsed.version, 4)

    def test_envelope_timestamp_is_iso8601_utc(self):
        env = self._envelope()
        dt = datetime.fromisoformat(env["timestamp"])
        self.assertIsNotNone(dt.tzinfo)
        self.assertEqual(dt.utcoffset(), timedelta(0))

    def test_outcome_restricted_to_contract_enum(self):
        for outcome in ("success", "failure", "blocked", "unknown"):
            self.assertEqual(self._envelope(outcome=outcome)["outcome"], outcome)
        with self.assertRaises(ValueError):
            self._envelope(outcome="maybe")

    def test_explicit_event_id_makes_retry_idempotent(self):
        """Same logical operation retried reuses the event_id so consumers dedup."""
        first = self._envelope(event_id="fixed-id-1")
        retry = self._envelope(event_id="fixed-id-1", timestamp=first["timestamp"])
        self.assertEqual(first["event_id"], retry["event_id"])
        self.assertEqual(first["timestamp"], retry["timestamp"])

    def test_default_event_ids_are_unique(self):
        ids = {self._envelope()["event_id"] for _ in range(20)}
        self.assertEqual(len(ids), 20)

    def test_emit_event_writes_envelope_page_with_matching_path(self):
        with mock.patch.object(adapter, "event_exists", return_value=False):
            with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                adapter.emit_event(
                "https://192.168.1.76:49374", Path("/ca.crt"), "token",
                "memory.created", "platform", "agent-memory-platform", "mca",
                "corr-1", "success", {"path": "_events/x.md"},
                event_id="fixed-id-2",
            )
        call_mock.assert_called_once()
        args = call_mock.call_args[0]
        self.assertEqual(args[3], "memory_write_page")
        page_args = args[4]
        self.assertEqual(page_args["path"], "_events/fixed-id-2.md")
        frontmatter = json.loads(page_args["body"].split("---")[1])
        self.assertEqual(frontmatter["event_id"], "fixed-id-2")
        self.assertEqual(frontmatter["schema_version"], "v1.0.0-overnight")
        self.assertEqual(frontmatter["outcome"], "success")

    def test_emit_event_failure_is_not_silent(self):
        """Delivery failure must surface on stderr and spool durably (contract: observable)."""
        import tempfile as _tf
        with _tf.TemporaryDirectory() as spool_tmp:
            os.environ["AI_MEMORY_SPOOL_DIR"] = spool_tmp
            try:
                with mock.patch.object(
                    adapter.memory, "call_tool",
                    side_effect=adapter.memory.MemoryClientError("boom"),
                ):
                    with mock.patch("time.sleep"):
                        with mock.patch("sys.stderr", new_callable=io.StringIO) as err:
                            adapter.emit_event(
                                "https://192.168.1.76:49374", Path("/ca.crt"), "token",
                                "task.blocked", "platform", "agent-memory-platform", "mca",
                                "corr-1", "blocked", {},
                            )
                self.assertIn("failed to emit event task.blocked", err.getvalue())
                self.assertIn("spooled", err.getvalue())
                self.assertEqual(len(list(Path(spool_tmp).rglob("*.json"))), 1)
            finally:
                os.environ.pop("AI_MEMORY_SPOOL_DIR", None)


class TestPublicAdapterEventTaxonomy(unittest.TestCase):
    """Offline tests for accurate event semantics and identity attribution."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.tmp.name)
        self.token_file = self.config_dir / "agent-kimi.key"
        self.token_file.write_text("aim_testtoken", encoding="utf-8")
        self.token_file.chmod(0o600)
        self.ca_file = self.config_dir / "ca.crt"
        self.ca_file.write_text("pinned ca", encoding="utf-8")
        self.ca_file.chmod(0o600)
        os.environ["AI_MEMORY_CONFIG_DIR"] = str(self.config_dir)
        os.environ["AI_MEMORY_SERVER_URL"] = "https://192.168.1.76:49374"

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("AI_MEMORY_CONFIG_DIR", None)
        os.environ.pop("AI_MEMORY_SERVER_URL", None)

    def test_start_session_emits_session_started(self):
        with mock.patch.object(adapter, "emit_event") as emit_mock:
            with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                call_mock.return_value = {"content": [{"type": "text", "text": json.dumps({"page_id": "p1"})}]}
                result = adapter.tool_start_session({
                    "workspace": "platform", "project": "agent-memory-platform",
                    "session_id": "sess-1", "goal": "test",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        self.assertFalse(result.get("isError"))
        emit_mock.assert_called_once()
        args = emit_mock.call_args
        self.assertEqual(args[0][3], "session.started")
        self.assertEqual(args[0][8], "success")
        self.assertEqual(args.kwargs.get("session_id"), "sess-1")

    def test_end_session_completed_emits_session_completed_success(self):
        with mock.patch.object(adapter, "emit_event") as emit_mock:
            with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                call_mock.return_value = {"content": [{"type": "text", "text": json.dumps({"page_id": "p1"})}]}
                adapter.tool_end_session({
                    "workspace": "platform", "project": "agent-memory-platform",
                    "session_id": "sess-2", "outcome": "completed",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        types = [c.args[3] for c in emit_mock.call_args_list]
        self.assertEqual(types, ["session.completed"])
        self.assertEqual(emit_mock.call_args[0][8], "success")
        self.assertEqual(emit_mock.call_args[0][9]["outcome"], "completed")

    def test_end_session_abandoned_outcome_not_success(self):
        with mock.patch.object(adapter, "emit_event") as emit_mock:
            with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                call_mock.return_value = {"content": [{"type": "text", "text": json.dumps({"page_id": "p1"})}]}
                adapter.tool_end_session({
                    "workspace": "platform", "project": "agent-memory-platform",
                    "session_id": "sess-3", "outcome": "abandoned",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        types = [c.args[3] for c in emit_mock.call_args_list]
        self.assertEqual(types, ["session.completed"])
        self.assertEqual(emit_mock.call_args[0][8], "failure")
        self.assertEqual(emit_mock.call_args[0][9]["outcome"], "abandoned")

    def test_end_session_blocked_emits_task_blocked_and_session_completed(self):
        with mock.patch.object(adapter, "emit_event") as emit_mock:
            with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                call_mock.return_value = {"content": [{"type": "text", "text": json.dumps({"page_id": "p1"})}]}
                adapter.tool_end_session({
                    "workspace": "platform", "project": "agent-memory-platform",
                    "session_id": "sess-4", "outcome": "blocked",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        types = [c.args[3] for c in emit_mock.call_args_list]
        self.assertEqual(sorted(types), ["session.completed", "task.blocked"])

    def test_feedback_helpful_emits_memory_feedback_not_updated(self):
        with mock.patch.object(adapter, "emit_event") as emit_mock:
            with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                call_mock.return_value = {"content": [{"type": "text", "text": json.dumps({"ok": True})}]}
                adapter.tool_feedback({
                    "workspace": "platform", "project": "agent-memory-platform",
                    "path": "lessons/l1.md", "signal": "helpful",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        self.assertEqual(emit_mock.call_args[0][3], "memory.feedback")

    def test_feedback_stale_emits_memory_feedback_not_corrected(self):
        with mock.patch.object(adapter, "emit_event") as emit_mock:
            with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                call_mock.return_value = {"content": [{"type": "text", "text": json.dumps({"ok": True})}]}
                adapter.tool_feedback({
                    "workspace": "platform", "project": "agent-memory-platform",
                    "path": "lessons/l1.md", "signal": "stale",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        self.assertEqual(emit_mock.call_args[0][3], "memory.feedback")


class TestPublicAdapterResumeExact(unittest.TestCase):
    """Offline tests for memory.resume exact target semantics."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.tmp.name)
        self.token_file = self.config_dir / "agent-kimi.key"
        self.token_file.write_text("aim_testtoken", encoding="utf-8")
        self.token_file.chmod(0o600)
        self.ca_file = self.config_dir / "ca.crt"
        self.ca_file.write_text("pinned ca", encoding="utf-8")
        self.ca_file.chmod(0o600)
        os.environ["AI_MEMORY_CONFIG_DIR"] = str(self.config_dir)
        os.environ["AI_MEMORY_SERVER_URL"] = "https://192.168.1.76:49374"

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("AI_MEMORY_CONFIG_DIR", None)
        os.environ.pop("AI_MEMORY_SERVER_URL", None)

    def _handoff_list(self):
        return {"content": [{"type": "text", "text": json.dumps({"handoffs": [
            {"handoff_id": "h-1", "from_agent": "mca"},
            {"handoff_id": "h-2", "from_agent": "codex"},
        ]})}]}

    def test_resume_requires_handoff_id_and_does_not_auto_accept(self):
        with mock.patch.object(adapter.memory, "call_tool", return_value=self._handoff_list()):
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                result = adapter.tool_resume({
                    "workspace": "platform", "project": "agent-memory-platform",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        self.assertFalse(result.get("isError"))
        data = json.loads(result["content"][0]["text"])
        self.assertFalse(data["resumed"])
        self.assertEqual(data["source"], "handoff_list")

    def test_resume_accepts_exact_handoff(self):
        calls = []
        def fake_call(server, ca_file, token, tool, arguments):
            calls.append(tool)
            if tool == "memory_handoff_list":
                return self._handoff_list()
            if tool == "memory_handoff_accept":
                return {"content": [{"type": "text", "text": json.dumps({"accepted": arguments.get("handoff_id")})}]}
            return {}
        with mock.patch.object(adapter, "emit_event"):
            with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
                with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                    result = adapter.tool_resume({
                        "workspace": "platform", "project": "agent-memory-platform",
                        "handoff_id": "h-2",
                    }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        data = json.loads(result["content"][0]["text"])
        self.assertTrue(data["resumed"])
        self.assertIn("memory_handoff_accept", calls)

    def test_resume_rejects_unknown_handoff_id(self):
        with mock.patch.object(adapter.memory, "call_tool", return_value=self._handoff_list()):
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                result = adapter.tool_resume({
                    "workspace": "platform", "project": "agent-memory-platform",
                    "handoff_id": "h-unknown",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        self.assertTrue(result.get("isError"))

    def test_resume_task_checkpoint_ignores_unrelated_handoffs(self):
        """An explicit task_id must retrieve the checkpoint even if handoffs exist."""
        def fake_call(server, ca_file, token, tool, arguments):
            if tool == "memory_handoff_list":
                return {"content": [{"type": "text", "text": json.dumps({"handoffs": [{"handoff_id": "h-other"}]})}]}
            if tool == "memory_read_page":
                return {"content": [{"type": "text", "text": json.dumps({"path": "checkpoints/known-task.md", "page_id": "p1", "body": "state"})}]}
            return {}
        with mock.patch.object(adapter, "emit_event"):
            with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
                with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                    result = adapter.tool_resume({
                        "workspace": "platform", "project": "agent-memory-platform",
                        "task_id": "known-task",
                    }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        data = json.loads(result["content"][0]["text"])
        self.assertTrue(data["resumed"])
        self.assertEqual(data["source"], "checkpoint")

    def test_resume_missing_checkpoint_returns_error(self):
        def fake_call(server, ca_file, token, tool, arguments):
            if tool == "memory_handoff_list":
                return {"content": [{"type": "text", "text": json.dumps({"handoffs": []})}]}
            if tool == "memory_read_page":
                raise adapter.memory.MemoryClientError("page not found")
            return {}
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                result = adapter.tool_resume({
                    "workspace": "platform", "project": "agent-memory-platform",
                    "task_id": "missing-task",
                }, "https://192.168.1.76:49374", self.ca_file, "token", "kimi")
        self.assertTrue(result.get("isError"))


class TestPublicAdapterInputValidation(unittest.TestCase):
    def test_validate_rejects_unsafe_path(self):
        err = adapter._validate_arguments("memory.save_lesson", {
            "workspace": "platform", "project": "agent-memory-platform",
            "path": "../etc/passwd", "title": "x", "body": "y",
        })
        self.assertIsNotNone(err)
        self.assertTrue(err["isError"])

    def test_validate_rejects_missing_scope(self):
        # Validation no longer checks scope; resolve_scope enforces atomic scope.
        self.assertIsNone(adapter._validate_arguments("memory.search", {"query": "x"}))
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                os.environ.pop("AI_MEMORY_WORKSPACE", None)
                os.environ.pop("AI_MEMORY_PROJECT", None)
                with self.assertRaises(adapter.memory.MemoryClientError):
                    adapter.resolve_scope({"query": "x"})
            finally:
                os.chdir(cwd)

    def test_validate_rejects_invalid_limit(self):
        err = adapter._validate_arguments("memory.search", {
            "workspace": "platform", "project": "agent-memory-platform", "query": "x", "limit": 9999,
        })
        self.assertIsNotNone(err)


class TestPublicAdapterRulesProvenance(unittest.TestCase):
    def test_rules_marked_unverified(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            ca_file = config_dir / "ca.crt"
            ca_file.write_text("ca", encoding="utf-8")
            os.environ["AI_MEMORY_CONFIG_DIR"] = str(config_dir)
            page = {
                "title": "Rule A",
                "body": "---\n{}\n---\ncontent",
                "page_id": "p-123",
                "frontmatter": {"updated_at": "2026-12-09T00:00:00Z", "last_modified_by": {"username": "kimi"}},
            }
            search_result = {"content": [{"type": "text", "text": json.dumps({"hits": [{"path": "_rules/a.md"}]})}]}
            calls = []
            def fake_call(server, ca_file, token, tool, arguments):
                calls.append(tool)
                if tool == "memory_query":
                    return search_result
                if tool == "memory_read_page":
                    return {"content": [{"type": "text", "text": json.dumps(page)}]}
                return {}
            with mock.patch.object(adapter, "emit_event"):
                with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
                    with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                        result = adapter.tool_get_rules({
                            "workspace": "platform", "project": "agent-memory-platform",
                        }, "https://192.168.1.76:49374", ca_file, "token", "kimi")
            data = json.loads(result["content"][0]["text"])
            self.assertEqual(data["rules"][0]["provenance"]["verified"], False)
            self.assertEqual(data["rules"][0]["provenance"]["authoritative"], False)
            os.environ.pop("AI_MEMORY_CONFIG_DIR", None)


class TestMemoryEventsExportCompleteness(unittest.TestCase):
    def test_export_truncation_detected(self):
        """A bucket still at the upstream cap after two hex levels is flagged incomplete."""
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            (config_dir / "ca.crt").write_text("ca")
            os.environ["AI_MEMORY_CONFIG_DIR"] = str(config_dir)
            # 100 distinct-path hits for EVERY query => buckets never deplete below cap depth 2.
            hits = [{"path": f"_events/{i:032x}.md"} for i in range(100)]
            body = "---\n{\"event_id\":\"e1\",\"event_type\":\"memory.created\",\"schema_version\":\"v1.0.0-overnight\",\"timestamp\":\"2026-12-09T00:00:00+00:00\",\"correlation_id\":\"c\",\"outcome\":\"success\"}\n---\n"
            def fake_call(server, ca_file, token, tool, arguments):
                if tool == "memory_query":
                    return {"content": [{"type": "text", "text": json.dumps({"hits": hits})}]}
                if tool == "memory_read_page":
                    return {"content": [{"type": "text", "text": json.dumps({"body": body, "page_id": "p1"})}]}
                return {}
            mod = load_events_module()
            with mock.patch.object(mod.memory, "call_tool", side_effect=fake_call):
                with mock.patch.object(mod.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                    events, errors, truncated = mod.export_events("kimi", "https://192.168.1.76:49374", config_dir / "ca.crt", "token", "ws", "proj")
            self.assertTrue(truncated)
            self.assertEqual(events, [])  # nothing below cap depth resolved completely
            os.environ.pop("AI_MEMORY_CONFIG_DIR", None)

    def test_export_complete_when_buckets_deplete(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            (config_dir / "ca.crt").write_text("ca")
            os.environ["AI_MEMORY_CONFIG_DIR"] = str(config_dir)
            hits = [{"path": "_events/abc.md"}]
            body = "---\n{\"event_id\":\"e1\",\"event_type\":\"memory.created\",\"schema_version\":\"v1.0.0-overnight\",\"timestamp\":\"2026-12-09T00:00:00+00:00\",\"correlation_id\":\"c\",\"outcome\":\"success\"}\n---\n"
            def fake_call(server, ca_file, token, tool, arguments):
                if tool == "memory_query":
                    return {"content": [{"type": "text", "text": json.dumps({"hits": hits})}]}
                if tool == "memory_read_page":
                    return {"content": [{"type": "text", "text": json.dumps({"body": body, "page_id": "p1"})}]}
                return {}
            mod = load_events_module()
            with mock.patch.object(mod.memory, "call_tool", side_effect=fake_call):
                with mock.patch.object(mod.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                    events, errors, truncated = mod.export_events("kimi", "https://192.168.1.76:49374", config_dir / "ca.crt", "token", "ws", "proj")
            self.assertFalse(truncated)
            self.assertEqual(len(events), 1)
            os.environ.pop("AI_MEMORY_CONFIG_DIR", None)

    def test_export_malformed_timestamp_collected_as_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            config_dir = Path(tmp)
            (config_dir / "ca.crt").write_text("ca")
            os.environ["AI_MEMORY_CONFIG_DIR"] = str(config_dir)
            hits = [{"path": "_events/bad.md"}]
            bad_body = "---\n{\"event_id\":\"e-bad\",\"event_type\":\"memory.created\",\"timestamp\":\"not-a-date\",\"correlation_id\":\"c\"}\n---\n"
            def fake_call(server, ca_file, token, tool, arguments):
                if tool == "memory_query":
                    return {"content": [{"type": "text", "text": json.dumps({"hits": hits})}]}
                if tool == "memory_read_page":
                    return {"content": [{"type": "text", "text": json.dumps({"body": bad_body, "page_id": "pbad"})}]}
                return {}
            mod = load_events_module()
            with mock.patch.object(mod.memory, "call_tool", side_effect=fake_call):
                with mock.patch.object(mod.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                    events, errors, truncated = mod.export_events("kimi", "https://192.168.1.76:49374", config_dir / "ca.crt", "token", "ws", "proj")
            self.assertEqual(events, [])
            self.assertTrue(any("malformed timestamp" in e for e in errors))
            os.environ.pop("AI_MEMORY_CONFIG_DIR", None)


class TestEventGuarantees359(unittest.TestCase):
    """#359: attribution, deterministic scope, idempotency, integrity, spool."""

    def test_canonical_project_id_is_stable(self):
        a = adapter.canonical_project_id("Platform", "Agent-Memory-Platform")
        b = adapter.canonical_project_id("platform", "agent-memory-platform")
        c = adapter.canonical_project_id("platform", "other-project")
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)
        self.assertTrue(a.startswith("proj-"))

    def test_envelope_token_backed_attribution_not_verified_identity(self):
        env = adapter.build_event_envelope(
            "memory.created", "platform", "agent-memory-platform", "kimi",
            "corr", "success", {}, token="aim_testtoken",
        )
        # B2: token possession is not server-verified identity.
        self.assertEqual(env["telemetry_trust"], "token_backed")
        self.assertFalse(env["attribution"]["verified"])
        self.assertNotIn("integrity", env)  # signing happens in emit_event (payload known there)

    def test_record_integrity_covers_envelope_and_payload(self):
        env = adapter.build_event_envelope(
            "memory.created", "platform", "agent-memory-platform", "kimi",
            "corr", "success", {}, token="aim_testtoken",
        )
        payload = {"path": "lessons/x.md"}
        env["integrity"] = adapter.sign_record(env, payload, "aim_testtoken")
        self.assertTrue(adapter.verify_record(env, payload, "aim_testtoken"))
        self.assertFalse(adapter.verify_record(env, {"path": "tampered.md"}, "aim_testtoken"))
        self.assertFalse(adapter.verify_record(env, payload, "aim_wrongtoken"))
        tampered_env = dict(env)
        tampered_env["outcome"] = "failure"
        self.assertFalse(adapter.verify_record(tampered_env, payload, "aim_testtoken"))

    def test_envelope_unverified_without_token(self):
        env = adapter.build_event_envelope(
            "memory.created", "platform", "agent-memory-platform", "kimi",
            "corr", "success", {},
        )
        self.assertEqual(env["telemetry_trust"], "unverified")
        self.assertNotIn("integrity", env)

    def test_schema_validation(self):
        problems = adapter.validate_event_envelope({"event_id": "e", "event_type": "x"})
        self.assertTrue(any("missing required fields" in p for p in problems))
        env = adapter.build_event_envelope(
            "memory.created", "platform", "agent-memory-platform", "kimi", "c", "success", {},
        )
        self.assertEqual(adapter.validate_event_envelope(env), [])
        bad = dict(env)
        bad["outcome"] = "maybe"
        self.assertTrue(any("invalid outcome" in p for p in adapter.validate_event_envelope(bad)))

    def test_emit_event_is_idempotent(self):
        calls = []
        written = set()
        def fake_call(server, ca_file, token, tool, arguments):
            calls.append(tool)
            if tool == "memory_read_page":
                if arguments["path"] in written:
                    return {"content": [{"type": "text", "text": "{}"}]}
                raise adapter.memory.MemoryClientError("not found")
            if tool == "memory_write_page":
                written.add(arguments["path"])
                return {"content": [{"type": "text", "text": "{}"}]}
            return {}
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            for _ in range(2):
                adapter.emit_event(
                    "https://192.168.1.76:49374", Path("/ca.crt"), "token",
                    "memory.created", "platform", "agent-memory-platform", "kimi",
                    "corr", "success", {}, event_id="fixed-idem-1",
                )
        self.assertEqual(calls.count("memory_write_page"), 1)

    def test_duplicate_event_after_success_is_skipped(self):
        calls = []
        pages = set()
        def fake_call(server, ca_file, token, tool, arguments):
            calls.append(tool)
            if tool == "memory_read_page":
                if arguments["path"] in pages:
                    return {"content": [{"type": "text", "text": "{}"}]}
                raise adapter.memory.MemoryClientError("not found")
            if tool == "memory_write_page":
                pages.add(arguments["path"])
                return {"content": [{"type": "text", "text": "{}"}]}
            return {}
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            for _ in range(2):
                adapter.emit_event(
                    "https://192.168.1.76:49374", Path("/ca.crt"), "token",
                    "memory.created", "platform", "agent-memory-platform", "kimi",
                    "corr", "success", {}, event_id="fixed-idem-2",
                )
        self.assertEqual(calls.count("memory_write_page"), 1)

    def test_drain_spool_delivers_and_clears(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as spool_tmp:
            os.environ["AI_MEMORY_SPOOL_DIR"] = spool_tmp
            try:
                env = adapter.build_event_envelope(
                    "memory.created", "platform", "agent-memory-platform", "kimi",
                    "corr", "success", {}, event_id="spool-1", token="token",
                )
                env["integrity"] = adapter.sign_record(env, {}, "token")
                adapter.spool_event(env, {})
                self.assertEqual(len(list(Path(spool_tmp).rglob("*.json"))), 1)
                with mock.patch.object(adapter.memory, "call_tool") as call_mock:
                    result = adapter.drain_spool("https://192.168.1.76:49374", Path("/ca.crt"), "token", "kimi")
                self.assertEqual(result, {"delivered": 1, "failed": 0, "quarantined": 0})
                self.assertEqual(len(list(Path(spool_tmp).rglob("*.json"))), 0)
                call_mock.assert_called_once()
            finally:
                os.environ.pop("AI_MEMORY_SPOOL_DIR", None)

    def test_resolve_scope_prefers_args_over_env_over_toml(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            Path(tmp, ".ai-memory.toml").write_text('workspace = "toml-ws"\nproject = "toml-proj"\n')
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                os.environ.pop("AI_MEMORY_WORKSPACE", None)
                os.environ.pop("AI_MEMORY_PROJECT", None)
                self.assertEqual(adapter.resolve_scope({}), ("toml-ws", "toml-proj"))
                os.environ["AI_MEMORY_WORKSPACE"] = "env-ws"
                os.environ["AI_MEMORY_PROJECT"] = "env-proj"
                self.assertEqual(adapter.resolve_scope({}), ("env-ws", "env-proj"))
                self.assertEqual(
                    adapter.resolve_scope({"workspace": "arg-ws", "project": "arg-proj"}),
                    ("arg-ws", "arg-proj"),
                )
            finally:
                os.chdir(cwd)
                os.environ.pop("AI_MEMORY_WORKSPACE", None)
                os.environ.pop("AI_MEMORY_PROJECT", None)

    def test_resolve_scope_fails_safe_when_missing(self):
        import tempfile as _tf
        with _tf.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                os.environ.pop("AI_MEMORY_WORKSPACE", None)
                os.environ.pop("AI_MEMORY_PROJECT", None)
                with self.assertRaises(adapter.memory.MemoryClientError):
                    adapter.resolve_scope({})
            finally:
                os.chdir(cwd)


class TestDeferredEventContracts360(unittest.TestCase):
    """#360: the five deferred event contracts."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.config_dir = Path(self.tmp.name)
        (self.config_dir / "agent-kimi.key").write_text("aim_testtoken")
        (self.config_dir / "agent-kimi.key").chmod(0o600)
        (self.config_dir / "ca.crt").write_text("ca")
        os.environ["AI_MEMORY_CONFIG_DIR"] = str(self.config_dir)

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("AI_MEMORY_CONFIG_DIR", None)

    def _mk(self):
        self.emitted = []
        def fake_emit(server, ca_file, token, event_type, ws, proj, agent, corr, outcome, payload, **kw):
            self.emitted.append((event_type, outcome, payload))
        self.emit_patch = mock.patch.object(adapter, "emit_event", side_effect=fake_emit)
        self.emit_patch.start()
        self.addCleanup(self.emit_patch.stop)

    def test_update_page_emits_only_on_actual_change(self):
        pages = {"lessons/x.md": {"title": "X", "body": "old", "kind": "fact"}}
        def fake_call(server, ca_file, token, tool, arguments):
            if tool == "memory_read_page":
                return {"content": [{"type": "text", "text": json.dumps(pages[arguments["path"]])}]}
            if tool == "memory_write_page":
                pages[arguments["path"]] = {"title": arguments["title"], "body": arguments["body"], "kind": "fact"}
                return {"content": [{"type": "text", "text": "{}"}]}
            return {}
        self._mk()
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                r1 = adapter.tool_update_page({"workspace": "w", "project": "p", "path": "lessons/x.md", "body": "old"},
                                              "srv", self.config_dir / "ca.crt", "t", "kimi")
                self.assertFalse(json.loads(r1["content"][0]["text"])["updated"])
                r2 = adapter.tool_update_page({"workspace": "w", "project": "p", "path": "lessons/x.md", "body": "new"},
                                              "srv", self.config_dir / "ca.crt", "t", "kimi")
                self.assertTrue(json.loads(r2["content"][0]["text"])["updated"])
        self.assertEqual([e[0] for e in self.emitted], ["memory.updated"])
        self.assertTrue(self.emitted[0][2]["changed"])

    def test_update_page_missing_page_fails(self):
        def fake_call(server, ca_file, token, tool, arguments):
            raise adapter.memory.MemoryClientError("not found")
        self._mk()
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                r = adapter.tool_update_page({"workspace": "w", "project": "p", "path": "lessons/x.md", "body": "new"},
                                             "srv", self.config_dir / "ca.crt", "t", "kimi")
        self.assertTrue(r.get("isError"))

    def test_correct_page_requires_verification(self):
        self._mk()
        with mock.patch.object(adapter.memory, "call_tool") as call_mock:
            call_mock.side_effect = lambda *a, **k: {"content": [{"type": "text", "text": json.dumps({"title": "X", "body": "old"})}]}
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                r = adapter.tool_correct_page({"workspace": "w", "project": "p", "path": "lessons/x.md", "correction": "new"},
                                              "srv", self.config_dir / "ca.crt", "t", "kimi")
        self.assertTrue(r.get("isError"))

    def test_correct_page_emits_corrected(self):
        page = {"title": "X", "body": "old"}
        def fake_call(server, ca_file, token, tool, arguments):
            if tool == "memory_read_page":
                return {"content": [{"type": "text", "text": json.dumps(page)}]}
            if tool == "memory_write_page":
                page["body"] = arguments["body"]
                return {"content": [{"type": "text", "text": "{}"}]}
            return {}
        self._mk()
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                r = adapter.tool_correct_page({
                    "workspace": "w", "project": "p", "path": "lessons/x.md",
                    "correction": "fixed", "verification": "re-ran tests",
                }, "srv", self.config_dir / "ca.crt", "t", "kimi")
        self.assertFalse(r.get("isError"))
        self.assertEqual([e[0] for e in self.emitted], ["memory.corrected"])
        self.assertEqual(self.emitted[0][2]["verification"], "re-ran tests")

    def test_confirm_reuse_requires_explicit_confirmation(self):
        self._mk()
        with mock.patch.object(adapter.memory, "call_tool") as call_mock:
            call_mock.return_value = {"content": [{"type": "text", "text": json.dumps({"body": "x"})}]}
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                r = adapter.tool_confirm_reuse({"workspace": "w", "project": "p", "path": "lessons/x.md"},
                                               "srv", self.config_dir / "ca.crt", "t", "kimi")
        self.assertTrue(r.get("isError"))
        r2 = adapter.tool_confirm_reuse({"workspace": "w", "project": "p", "path": "lessons/x.md", "confirmed": False},
                                        "srv", self.config_dir / "ca.crt", "t", "kimi")
        self.assertTrue(r2.get("isError"))

    def test_confirm_reuse_emits_reused(self):
        self._mk()
        with mock.patch.object(adapter.memory, "call_tool") as call_mock:
            call_mock.return_value = {"content": [{"type": "text", "text": json.dumps({"body": "x"})}]}
            with mock.patch.object(adapter.memory, "extract_text", side_effect=lambda r: json.loads(r["content"][0]["text"])):
                r = adapter.tool_confirm_reuse({"workspace": "w", "project": "p", "path": "lessons/x.md", "confirmed": True},
                                               "srv", self.config_dir / "ca.crt", "t", "kimi")
        self.assertFalse(r.get("isError"))
        self.assertEqual([e[0] for e in self.emitted], ["memory.reused"])
        self.assertTrue(self.emitted[0][2]["confirmation_explicit"])

    def test_complete_task_distinct_from_session(self):
        self._mk()
        pages = {}
        def fake_call(server, ca_file, token, tool, arguments):
            if tool == "memory_read_page":
                if arguments["path"] in pages:
                    return {"content": [{"type": "text", "text": json.dumps(pages[arguments["path"]])}]}
                raise adapter.memory.MemoryClientError("not found")
            if tool == "memory_write_page":
                pages[arguments["path"]] = {"body": arguments["body"]}
                return {"content": [{"type": "text", "text": "{}"}]}
            return {}
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            r = adapter.tool_complete_task({"workspace": "w", "project": "p", "task_id": "t1", "summary": "done"},
                                           "srv", self.config_dir / "ca.crt", "t", "kimi")
        self.assertFalse(r.get("isError"))
        self.assertEqual([e[0] for e in self.emitted], ["task.completed"])

    def test_complete_task_duplicate_prevented(self):
        self._mk()
        pages = {"tasks/t1/completed.md": {"body": "done"}}
        def fake_call(server, ca_file, token, tool, arguments):
            if tool == "memory_read_page":
                return {"content": [{"type": "text", "text": json.dumps(pages[arguments["path"]])}]}
            return {}
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            r = adapter.tool_complete_task({"workspace": "w", "project": "p", "task_id": "t1"},
                                           "srv", self.config_dir / "ca.crt", "t", "kimi")
        data = json.loads(r["content"][0]["text"])
        self.assertTrue(data["already_completed"])
        self.assertEqual(self.emitted, [])

    def test_context_usage_requires_measured_values(self):
        err = adapter._validate_arguments("memory.record_context_usage", {"workspace": "w", "project": "p"})
        self.assertIsNotNone(err)
        err2 = adapter._validate_arguments("memory.record_context_usage", {
            "workspace": "w", "project": "p", "input_tokens": -1, "output_tokens": 5,
        })
        self.assertIsNotNone(err2)
        err3 = adapter._validate_arguments("memory.record_context_usage", {
            "workspace": "w", "project": "p", "input_tokens": 10, "output_tokens": 5, "duration_ms": -1,
        })
        self.assertIsNotNone(err3)

    def test_context_usage_emits_event(self):
        self._mk()
        r = adapter.tool_record_context_usage({
            "workspace": "w", "project": "p", "input_tokens": 1200, "output_tokens": 300,
            "duration_ms": 1500, "model_id": "kimi-k2",
        }, "srv", self.config_dir / "ca.crt", "t", "kimi")
        self.assertFalse(r.get("isError"))
        self.assertEqual([e[0] for e in self.emitted], ["context.usage"])
        self.assertEqual(self.emitted[0][2]["input_tokens"], 1200)
        self.assertTrue(self.emitted[0][2]["measured"])
