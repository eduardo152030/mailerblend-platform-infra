"""Regression tests for roadmap reconciliation.

PR #310 review found that CURRENT-STATUS.md, DECISIONS.md and ROADMAP.md
contained duplicated historical content after reconciliation. These tests
ensure each heading is unique and the Agent Memory section appears exactly
once.
"""
import os
import re
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
ROADMAP_DIR = os.path.join(REPO_ROOT, "docs", "roadmap")

FILES = [
    "CURRENT-STATUS.md",
    "DECISIONS.md",
    "ROADMAP.md",
]

AGENT_MEMORY_HEADING_RE = re.compile(r"^## .*Agent Memory.*", re.IGNORECASE)
HEADING_RE = re.compile(r"^## +")


class ReconciliationDuplicateTests(unittest.TestCase):
    def test_files_exist_and_have_agent_memory_section(self):
        for name in FILES:
            path = os.path.join(ROADMAP_DIR, name)
            self.assertTrue(os.path.isfile(path), f"{path} is missing")
            with open(path, "r", encoding="utf-8") as fh:
                content = fh.read()
            headings = [line for line in content.splitlines() if HEADING_RE.match(line)]
            agent_headings = [h for h in headings if AGENT_MEMORY_HEADING_RE.match(h)]
            self.assertEqual(
                len(agent_headings), 1,
                f"{name}: expected exactly one Agent Memory heading, found {len(agent_headings)}"
            )

    def test_no_duplicate_headings(self):
        for name in FILES:
            path = os.path.join(ROADMAP_DIR, name)
            with open(path, "r", encoding="utf-8") as fh:
                headings = [line.rstrip("\n") for line in fh if HEADING_RE.match(line)]
            seen = {}
            for h in headings:
                seen[h] = seen.get(h, 0) + 1
            duplicates = {h: c for h, c in seen.items() if c > 1}
            self.assertEqual(
                duplicates, {},
                f"{name}: duplicate headings found: {duplicates}"
            )


if __name__ == "__main__":
    unittest.main()
