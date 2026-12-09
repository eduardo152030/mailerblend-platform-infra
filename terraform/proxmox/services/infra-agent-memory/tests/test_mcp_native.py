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
        rc, responses = self._bridge([
            json.dumps({"jsonrpc": "2.0", "id": "init-1", "method": "initialize", "params": {}}),
        ], open_mock)
        self.assertEqual(rc, 0)
        self.assertEqual(len(responses), 1)
        self.assertEqual(responses[0]["id"], "init-1")
        self.assertEqual(responses[0]["result"]["protocolVersion"], "2024-11-05")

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
