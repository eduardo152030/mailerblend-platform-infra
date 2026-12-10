#!/usr/bin/env python3
"""Scope resolution through actual MCP client entry points (stdio JSON-RPC).

Verifies atomic-scope behavior end-to-end via mcp_bridge, not just helper tests.
"""
from __future__ import annotations

import io
import json
import os
import unittest
from unittest import mock

from test_mcp_native import ADAPTER_BIN, load_adapter_module

adapter = load_adapter_module()
SERVER = "https://192.168.1.76:49374"


def _bridge_call(request: dict, env: dict) -> dict:
    import tempfile
    proc_out = io.StringIO()
    old_env = dict(os.environ)
    old_cwd = os.getcwd()
    tmp = tempfile.mkdtemp()  # no .ai-memory.toml: isolates env/args-only scope sources
    os.chdir(tmp)
    os.environ.update(env)
    try:
        line = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": request}) + "\n"
        with mock.patch("sys.stdin", io.StringIO(line)), mock.patch("sys.stdout", proc_out):
            adapter.mcp_bridge("kimi", SERVER, __import__("pathlib").Path("/ca.crt"), "token")
    finally:
        os.chdir(old_cwd)
        os.environ.clear()
        os.environ.update(old_env)
    return json.loads(proc_out.getvalue().strip())


class TestScopeViaMcpEntry(unittest.TestCase):
    def test_mixed_sources_rejected_at_entrypoint(self):
        """workspace from arguments + project from environment => conflicting scope error."""
        resp = _bridge_call(
            {"name": "memory.search", "arguments": {"workspace": "arg-ws", "query": "x"}},
            {"AI_MEMORY_PROJECT": "env-proj"},
        )
        self.assertIn("result", resp)
        result = resp["result"]
        self.assertTrue(result.get("isError"))
        text = result["content"][0]["text"]
        self.assertIn("conflicting scope", text)

    def test_partial_config_rejected_at_entrypoint(self):
        resp = _bridge_call(
            {"name": "memory.search", "arguments": {"query": "x"}},
            {"AI_MEMORY_WORKSPACE": "only-ws"},
        )
        result = resp["result"]
        self.assertTrue(result.get("isError"))
        self.assertIn("atomic scope", result["content"][0]["text"])

    def test_atomic_args_scope_accepted_at_entrypoint(self):
        """Both components from arguments => no scope error (fails later on transport mock)."""
        with mock.patch.object(adapter.memory, "call_tool", side_effect=adapter.memory.MemoryClientError("timeout simulated")):
            resp = _bridge_call(
                {"name": "memory.search", "arguments": {"workspace": "w", "project": "p", "query": "x"}},
                {},
            )
        result = resp["result"]
        # transport failure surfaces as tool error, NOT a scope configuration error
        self.assertTrue(result.get("isError"))
        self.assertNotIn("conflicting scope", result["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
