#!/usr/bin/env python3
"""Unit tests for memory-qc review-candidate detection (mocked call_tool)."""
from __future__ import annotations

import json
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

QC_BIN = Path(__file__).resolve().parents[1] / "bin" / "memory-qc"


def load_qc_module():
    from importlib.machinery import SourceFileLoader
    return SourceFileLoader("memory_qc", str(QC_BIN)).load_module()


qc = load_qc_module()


def tool_result(payload) -> dict:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return {"content": [{"type": "text", "text": text}]}


def page_body(fm: dict | None = None, body: str = "content") -> str:
    if fm is not None:
        return "---\n" + json.dumps(fm) + "\n---\n\n" + body
    return body


class QCTestBase(unittest.TestCase):
    def run_qc(self, hits: list[dict], pages: dict[str, dict]):
        """Run qc_report with mocked call_tool.

        hits: memory_recent hits; pages maps path -> {"body": ..., "kind": ...}.
        Returns (report, write_args) where write_args is the memory_write_page payload.
        """
        def fake_call_tool(server, ca_file, token, tool, arguments):
            if tool == "memory_recent":
                return tool_result({"hits": hits})
            if tool == "memory_read_page":
                entry = pages.get(arguments["path"], {})
                return tool_result({
                    "body": entry.get("body", ""),
                    "kind": entry.get("kind", ""),
                    "page_id": entry.get("page_id", "pid-" + arguments["path"]),
                })
            if tool == "memory_write_page":
                self.write_args = arguments
                return tool_result({"ok": True})
            raise AssertionError(f"unexpected tool {tool}")

        with mock.patch.object(qc.memory, "call_tool", side_effect=fake_call_tool):
            report = qc.qc_report("tester", "https://server", Path("/ca"), "aim_x", "ws", "proj", 30)
        return report, self.write_args


class TestDuplicateDetection(QCTestBase):
    def test_duplicate_titles_still_detected(self):
        hits = [
            {"title": "Same Title", "path": "a.md", "updated_at": datetime.now(timezone.utc).isoformat()},
            {"title": "Same Title", "path": "b.md", "updated_at": datetime.now(timezone.utc).isoformat()},
        ]
        pages = {
            "a.md": {"body": page_body({"author": "kim"}, "alpha"), "kind": "fact"},
            "b.md": {"body": page_body({"author": "kim"}, "beta"), "kind": "fact"},
        }
        report, _ = self.run_qc(hits, pages)
        self.assertEqual(report["duplicates"], {"Same Title": ["a.md", "b.md"]})
        self.assertEqual(report["summary"]["duplicate_titles"], 1)


class TestConflictingDetection(QCTestBase):
    def test_conflicting_same_normalized_title_different_bodies(self):
        hits = [
            {"title": "Deploy Plan", "path": "plan-1.md", "updated_at": datetime.now(timezone.utc).isoformat()},
            {"title": "deploy   plan", "path": "plan-2.md", "updated_at": datetime.now(timezone.utc).isoformat()},
        ]
        pages = {
            "plan-1.md": {"body": page_body({"author": "kim"}, "use blue-green"), "kind": "fact"},
            "plan-2.md": {"body": page_body({"author": "kim"}, "use rolling update"), "kind": "fact"},
        }
        report, _ = self.run_qc(hits, pages)
        self.assertEqual(len(report["conflicting"]), 1)
        self.assertEqual(report["conflicting"][0]["normalized_title"], "deploy plan")
        self.assertEqual(sorted(report["conflicting"][0]["paths"]), ["plan-1.md", "plan-2.md"])
        self.assertEqual(report["summary"]["conflicting_count"], 1)

    def test_same_normalized_title_same_body_not_conflicting(self):
        hits = [
            {"title": "Deploy Plan", "path": "plan-1.md", "updated_at": datetime.now(timezone.utc).isoformat()},
            {"title": "deploy plan", "path": "plan-2.md", "updated_at": datetime.now(timezone.utc).isoformat()},
        ]
        body = page_body({"author": "kim"}, "identical content")
        pages = {
            "plan-1.md": {"body": body, "kind": "fact"},
            "plan-2.md": {"body": body, "kind": "fact"},
        }
        report, _ = self.run_qc(hits, pages)
        self.assertEqual(report["conflicting"], [])
        self.assertEqual(report["summary"]["conflicting_count"], 0)


class TestUnverifiedSolutions(QCTestBase):
    def test_decision_without_evidence_flagged(self):
        hits = [
            {"title": "Chosen DB", "path": "db.md", "updated_at": datetime.now(timezone.utc).isoformat()},
        ]
        pages = {
            "db.md": {"body": page_body({"author": "kim"}, "We chose Postgres."), "kind": "decision"},
        }
        report, _ = self.run_qc(hits, pages)
        self.assertEqual(report["unverified_solutions"], [{"path": "db.md", "title": "Chosen DB"}])
        self.assertEqual(report["summary"]["unverified_solutions_count"], 1)

    def test_decision_with_evidence_section_or_reference_not_flagged(self):
        hits = [
            {"title": "With Section", "path": "s1.md", "updated_at": datetime.now(timezone.utc).isoformat()},
            {"title": "With Ref", "path": "s2.md", "updated_at": datetime.now(timezone.utc).isoformat()},
        ]
        pages = {
            "s1.md": {"body": page_body({"author": "kim"}, "Decision.\n\n## Evidence\nBenchmarks in runbook."), "kind": "decision"},
            "s2.md": {"body": page_body({"author": "kim", "evidence_reference": "docs/runbook.md"}, "Decision."), "kind": "decision"},
        }
        report, _ = self.run_qc(hits, pages)
        self.assertEqual(report["unverified_solutions"], [])
        self.assertEqual(report["summary"]["unverified_solutions_count"], 0)


class TestStaleDetection(QCTestBase):
    def test_stale_pages_detected(self):
        old = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat()
        fresh = datetime.now(timezone.utc).isoformat()
        hits = [
            {"title": "Old", "path": "old.md", "updated_at": old},
            {"title": "New", "path": "new.md", "updated_at": fresh},
        ]
        pages = {
            "old.md": {"body": page_body({"author": "kim"}, "x"), "kind": "fact"},
            "new.md": {"body": page_body({"author": "kim"}, "y"), "kind": "fact"},
        }
        report, _ = self.run_qc(hits, pages)
        self.assertEqual([s["path"] for s in report["stale"]], ["old.md"])
        self.assertEqual(report["summary"]["stale_pages"], 1)


class TestReviewCandidatesSection(QCTestBase):
    def test_review_candidates_section_in_written_report(self):
        hits = [
            {"title": "Plan", "path": "p1.md", "updated_at": datetime.now(timezone.utc).isoformat()},
            {"title": "Plan", "path": "p2.md", "updated_at": datetime.now(timezone.utc).isoformat()},
            {"title": "Choice", "path": "c1.md", "updated_at": datetime.now(timezone.utc).isoformat()},
        ]
        pages = {
            "p1.md": {"body": page_body({"author": "kim"}, "body one"), "kind": "fact"},
            "p2.md": {"body": page_body({"author": "kim"}, "body two"), "kind": "fact"},
            "c1.md": {"body": page_body({"author": "kim"}, "no evidence here"), "kind": "decision"},
        }
        report, write_args = self.run_qc(hits, pages)
        self.assertIn("## Review candidates (human approval required)", write_args["body"])
        section = write_args["body"].split("## Review candidates (human approval required)", 1)[1]
        payload = json.loads(section.strip())
        self.assertEqual(len(payload["conflicting"]), 1)
        self.assertEqual([u["path"] for u in payload["unverified_solutions"]], ["c1.md"])


if __name__ == "__main__":
    unittest.main()
