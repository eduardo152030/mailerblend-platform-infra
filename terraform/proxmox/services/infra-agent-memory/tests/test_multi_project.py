#!/usr/bin/env python3
"""Multi-project acceptance environment (live CT640, synthetic projects only).

Projects: synth-mailerblend, synth-sistenovo, synth-gestifix. No real
business-project data is migrated or modified.
"""
from __future__ import annotations

import json
import os
import unittest
import uuid
from pathlib import Path

from test_mcp_native import load_adapter_module, load_memory_module, token_path, CONFIG_DIR, SERVER_URL

adapter = load_adapter_module()
memory = load_memory_module()

KIMI_OK = token_path("kimi").exists() and (CONFIG_DIR / "ca.crt").exists()
MCA_OK = token_path("mca").exists() and (CONFIG_DIR / "ca.crt").exists()

WORKSPACE = "synth-overnight"
PROJECTS = ["synth-mailerblend", "synth-sistenovo", "synth-gestifix"]


@unittest.skipUnless(KIMI_OK, "Kimi token or CA not available")
class TestMultiProjectAcceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = SERVER_URL
        cls.ca = CONFIG_DIR / "ca.crt"
        cls.token = memory.load_token(token_path("kimi"))
        cls.suffix = uuid.uuid4().hex[:8]
        # Ensure all synthetic projects exist with distinct markers.
        for project in PROJECTS:
            memory.call_tool(cls.server, cls.ca, cls.token, "memory_write_page", {
                "workspace": WORKSPACE, "project": project,
                "path": "_test/marker.md", "title": f"Marker {project}",
                "body": f"Synthetic acceptance project {project}. Not business data.",
                "kind": "fact",
            })

    def _call(self, tool, args):
        return memory.call_tool(self.server, self.ca, self.token, tool, args)

    def _adapter(self, tool, args, agent="kimi"):
        tok = memory.load_token(token_path(agent))
        return adapter.TOOL_HANDLERS[tool](
            {"workspace": WORKSPACE, **args}, self.server, self.ca, tok, agent,
        )

    def test_independent_memories_identical_paths(self):
        """Identical memory paths in different projects stay independent."""
        marker_a = f"identical-path-probe {self.suffix}"
        self._call("memory_write_page", {
            "workspace": WORKSPACE, "project": PROJECTS[0],
            "path": "shared/path/probe.md", "title": marker_a,
            "body": f"Project A content {self.suffix}", "kind": "fact",
        })
        self._call("memory_write_page", {
            "workspace": WORKSPACE, "project": PROJECTS[1],
            "path": "shared/path/probe.md", "title": f"Project B probe {self.suffix}",
            "body": f"Project B content {self.suffix}", "kind": "fact",
        })
        res = self._call("memory_query", {
            "workspace": WORKSPACE, "project": PROJECTS[1],
            "query": marker_a, "limit": 10,
        })
        data = memory.extract_text(res)
        hits = [h for h in data.get("hits", []) if marker_a in (h.get("title") or "")]
        self.assertEqual(hits, [])

    def test_project_specific_rules_isolated(self):
        self._call("memory_write_page", {
            "workspace": WORKSPACE, "project": PROJECTS[0],
            "path": "_rules/only-mailerblend.md", "title": f"Rule A {self.suffix}",
            "body": f"Mailerblend-specific rule {self.suffix}", "kind": "fact",
        })
        res = self._call("memory_query", {
            "workspace": WORKSPACE, "project": PROJECTS[2],
            "query": f"Rule A {self.suffix}", "limit": 10,
        })
        data = memory.extract_text(res)
        self.assertFalse(any("only-mailerblend" in (h.get("path") or "") for h in data.get("hits", [])))

    def test_project_specific_event_attribution(self):
        corr = f"mp-attr-{self.suffix}"
        resp = self._adapter("memory.save_lesson", {
            "project": PROJECTS[0],
            "path": f"attr/{corr}.md", "title": f"Attr {corr}", "body": "attribution probe",
            "correlation_id": corr,
        })
        self.assertFalse(resp.get("isError"))
        # export events for that project only; event must attribute the right project
        evs, errors, truncated = self._export(PROJECTS[0], corr)
        created = [e for e in evs if e.get("event_type") == "memory.created" and e.get("correlation_id") == corr]
        self.assertEqual(len(created), 1)
        self.assertEqual(created[0]["project_id"], PROJECTS[0])
        self.assertEqual(created[0]["workspace_id"], WORKSPACE)

    def _export(self, project, corr):
        from test_mcp_native import load_events_module
        events = load_events_module()
        return events.export_events("kimi", self.server, self.ca, self.token, WORKSPACE, project, correlation_id=corr)

    def test_portfolio_export_no_cross_project_disclosure(self):
        """Events exported from project A must not contain project B payloads."""
        corr_b = f"mp-iso-{self.suffix}"
        self._adapter("memory.save_lesson", {
            "project": PROJECTS[1],
            "path": f"iso/{corr_b}.md", "title": f"Iso {corr_b}", "body": f"secret B {self.suffix}",
            "correlation_id": corr_b,
        })
        evs_a, _, _ = self._export(PROJECTS[0], corr_b)
        self.assertEqual([e for e in evs_a if e.get("correlation_id") == corr_b], [])

    def test_conflicting_project_configuration_last_explicit_wins(self):
        os.environ["AI_MEMORY_PROJECT"] = PROJECTS[2]
        try:
            ws, proj = adapter.resolve_scope({"workspace": WORKSPACE, "project": PROJECTS[0]})
            self.assertEqual(proj, PROJECTS[0])
        finally:
            os.environ.pop("AI_MEMORY_PROJECT", None)


@unittest.skipUnless(MCA_OK and KIMI_OK, "Both agent tokens required")
class TestNegativeAuthorizationShared(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = SERVER_URL
        cls.ca = CONFIG_DIR / "ca.crt"
        cls.kimi = memory.load_token(token_path("kimi"))
        cls.mca = memory.load_token(token_path("mca"))

    def test_mca_cannot_write_unauthorized_project(self):
        """agent-mca has no grant on synthetic projects: write must be rejected."""
        with self.assertRaises(memory.MemoryClientError):
            memory.call_tool(self.server, self.ca, self.mca, "memory_write_page", {
                "workspace": WORKSPACE, "project": "synth-mailerblend",
                "path": "_test/negative.md", "title": "negative probe",
                "body": "must fail", "kind": "fact",
            })

    def test_both_agents_share_authorized_project(self):
        """The jointly authorized project remains accessible to both agents."""
        for agent, tok in (("kimi", self.kimi), ("mca", self.mca)):
            res = memory.call_tool(self.server, self.ca, tok, "memory_query", {
                "workspace": "platform", "project": "agent-memory-platform",
                "query": "MCP", "limit": 1,
            })
            self.assertIn("hits", memory.extract_text(res))


if __name__ == "__main__":
    unittest.main()
