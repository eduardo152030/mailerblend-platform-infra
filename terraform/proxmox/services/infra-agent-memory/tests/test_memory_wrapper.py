#!/usr/bin/env python3
"""Focused regression tests for the WSL memory wrapper."""
from __future__ import annotations

import importlib.util
import io
import json
import os
import ssl
import stat
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[5]
MEMORY_BIN = REPO_ROOT / "terraform" / "proxmox" / "services" / "infra-agent-memory" / "bin" / "memory"


def load_memory_module():
    from importlib.machinery import SourceFileLoader
    module = SourceFileLoader("memory_client", str(MEMORY_BIN)).load_module()
    return module


memory = load_memory_module()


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


class TestURLAndCredentialGuards(unittest.TestCase):
    def test_approved_url_accepts_default(self):
        self.assertTrue(memory.is_approved_url("https://192.168.1.76:49374"))

    def test_http_rejected(self):
        self.assertFalse(memory.is_approved_url("http://192.168.1.76:49374"))

    def test_other_host_rejected(self):
        self.assertFalse(memory.is_approved_url("https://192.168.1.77:49374"))

    def test_other_port_rejected(self):
        self.assertFalse(memory.is_approved_url("https://192.168.1.76:49375"))

    def test_unknown_agent_rejected(self):
        with self.assertRaises(memory.MemoryClientError):
            memory.normalize_agent("attacker")

    def test_kim_alias_normalized(self):
        self.assertEqual(memory.normalize_agent("kim"), "kimi")

    def test_token_must_have_aim_prefix(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".key", delete=False) as f:
            f.write("not_an_api_key")
            path = Path(f.name)
        try:
            os.chmod(path, 0o600)
            with self.assertRaises(memory.MemoryClientError):
                memory.load_token(path)
        finally:
            path.unlink()

    def test_token_permissions_checked(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".key", delete=False) as f:
            f.write("aim_testtoken")
            path = Path(f.name)
        try:
            os.chmod(path, 0o644)
            with self.assertRaises(memory.MemoryClientError):
                memory.load_token(path)
        finally:
            path.unlink()

    def test_token_0444_rejected(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".key", delete=False) as f:
            f.write("aim_testtoken")
            path = Path(f.name)
        try:
            os.chmod(path, 0o444)
            with self.assertRaises(memory.MemoryClientError):
                memory.load_token(path)
        finally:
            path.unlink()

    def test_token_0440_rejected(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".key", delete=False) as f:
            f.write("aim_testtoken")
            path = Path(f.name)
        try:
            os.chmod(path, 0o440)
            with self.assertRaises(memory.MemoryClientError):
                memory.load_token(path)
        finally:
            path.unlink()

    def test_empty_token_file_rejected(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".key", delete=False) as f:
            f.write("")
            path = Path(f.name)
        try:
            os.chmod(path, 0o600)
            with self.assertRaises(memory.MemoryClientError) as ctx:
                memory.load_token(path)
            self.assertIn("empty", str(ctx.exception).lower())
        finally:
            path.unlink()

    def test_token_symlink_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            real = Path(d) / "real.key"
            real.write_text("aim_testtoken", encoding="utf-8")
            os.chmod(real, 0o600)
            link = Path(d) / "link.key"
            link.symlink_to(real)
            with self.assertRaises(memory.MemoryClientError):
                memory.load_token(link)


class TestMainWithMockedTransport(unittest.TestCase):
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

    def _run(self, argv, open_mock) -> tuple[int, str, str]:
        with mock.patch("sys.argv", ["memory"] + argv):
            stdout, stderr = io.StringIO(), io.StringIO()
            with mock.patch("sys.stdout", stdout), mock.patch("sys.stderr", stderr):
                rc = memory.main()
        return rc, stdout.getvalue(), stderr.getvalue()

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_search_success(self, open_mock):
        open_mock.return_value = FakeResponse(json.dumps({
            "jsonrpc": "2.0",
            "id": "fixed-id",
            "result": {"content": [{"type": "text", "text": "{\"hits\": []}"}], "isError": False},
        }).encode())
        with mock.patch.object(memory, "uuid4", return_value="fixed-id"):
            rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 0)
        self.assertIn("No results", out)
        req = open_mock.call_args[0][0]
        self.assertEqual(req.get_full_url(), "https://192.168.1.76:49374/mcp")
        self.assertEqual(req.headers.get("Authorization"), "Bearer aim_testtoken")

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_http_server_url_rejected_before_request(self, open_mock):
        os.environ["AI_MEMORY_SERVER_URL"] = "http://192.168.1.76:49374"
        rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 2)
        self.assertFalse(open_mock.called)
        self.assertIn("not the approved HTTPS origin", err)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_unapproved_server_rejected_before_request(self, open_mock):
        os.environ["AI_MEMORY_SERVER_URL"] = "https://evil.example:49374"
        rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 2)
        self.assertFalse(open_mock.called)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_redirect_rejected(self, open_mock):
        def raise_redirect(req, timeout=None):
            raise urllib.error.HTTPError(req.get_full_url(), 302, "redirect rejected", {}, io.BytesIO(b""))
        open_mock.side_effect = raise_redirect
        rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 1)
        self.assertIn("HTTP 302", err)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_json_rpc_error_returns_nonzero(self, open_mock):
        open_mock.return_value = FakeResponse(json.dumps({
            "jsonrpc": "2.0",
            "id": "fixed-id",
            "error": {"code": -32600, "message": "bad request"},
        }).encode())
        with mock.patch.object(memory, "uuid4", return_value="fixed-id"):
            rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 1)
        self.assertIn("JSON-RPC error", err)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_tool_is_error_returns_nonzero(self, open_mock):
        open_mock.return_value = FakeResponse(json.dumps({
            "jsonrpc": "2.0",
            "id": "fixed-id",
            "result": {"content": [{"type": "text", "text": "broken"}], "isError": True},
        }).encode())
        with mock.patch.object(memory, "uuid4", return_value="fixed-id"):
            rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 1)
        self.assertIn("tool reported failure", err)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_response_id_mismatch_returns_nonzero(self, open_mock):
        open_mock.return_value = FakeResponse(json.dumps({
            "jsonrpc": "2.0",
            "id": "wrong-id",
            "result": {"content": [], "isError": False},
        }).encode())
        with mock.patch.object(memory, "uuid4", return_value="fixed-id"):
            rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 1)
        self.assertIn("response ID mismatch", err)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_malformed_json_returns_nonzero(self, open_mock):
        open_mock.return_value = FakeResponse(b"not json")
        with mock.patch.object(memory, "uuid4", return_value="fixed-id"):
            rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 1)
        self.assertIn("invalid JSON", err)

    @mock.patch("urllib.request.OpenerDirector.open")
    def test_jsonrpc_version_mismatch_returns_nonzero(self, open_mock):
        open_mock.return_value = FakeResponse(json.dumps({
            "jsonrpc": "1.0",
            "id": "fixed-id",
            "result": {"content": [], "isError": False},
        }).encode())
        with mock.patch.object(memory, "uuid4", return_value="fixed-id"):
            rc, out, err = self._run(["--agent", "kimi", "search", "test"], open_mock)
        self.assertEqual(rc, 1)
        self.assertIn("JSON-RPC version mismatch", err)


if __name__ == "__main__":
    unittest.main()
