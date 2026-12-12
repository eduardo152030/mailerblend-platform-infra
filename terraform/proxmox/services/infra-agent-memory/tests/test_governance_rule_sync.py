#!/usr/bin/env python3
"""Verify Rule 21 canonical file, AGENTS.md reference, and inline sync."""
from __future__ import annotations

import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[5]
CLINERULES_DIR = REPO_ROOT / "terraform" / "proxmox" / ".clinerules"
AGENTS_MD = REPO_ROOT / "AGENTS.md"
INSTRUCTIONS_MD = (
    REPO_ROOT
    / "terraform"
    / "proxmox"
    / ".github"
    / "instructions"
    / "engineering-governance.instructions.md"
)

RULE21_FILENAME = "21-agent-workstream-coordination.md"
RULE21_PATH = CLINERULES_DIR / RULE21_FILENAME


class TestGovernanceRuleSync(unittest.TestCase):
    def test_rule21_file_exists(self):
        self.assertTrue(RULE21_PATH.is_file(), f"{RULE21_PATH} does not exist")

    def test_agents_md_references_rule21(self):
        text = AGENTS_MD.read_text(encoding="utf-8")
        self.assertIn(
            RULE21_FILENAME,
            text,
            "AGENTS.md does not reference 21-agent-workstream-coordination.md",
        )

    def test_inline_rule21_section_exists(self):
        text = INSTRUCTIONS_MD.read_text(encoding="utf-8")
        self.assertIn(
            "## Rule 21 — Agent Workstream Coordination & Merge Governance",
            text,
            "Inline Rule 21 section header not found in instructions file",
        )

    def test_inline_rule21_body_matches_canonical(self):
        canonical = RULE21_PATH.read_text(encoding="utf-8")
        # Strip the H1 title line (first line) and any leading blank lines
        canonical_lines = canonical.splitlines(keepends=True)
        body_lines: list[str] = []
        past_h1 = False
        for line in canonical_lines:
            if not past_h1:
                if line.startswith("# "):
                    past_h1 = True
                continue
            body_lines.append(line)
        # Drop leading blank lines from the body
        while body_lines and body_lines[0].strip() == "":
            body_lines.pop(0)
        canonical_body = "".join(body_lines).rstrip("\n")

        instructions = INSTRUCTIONS_MD.read_text(encoding="utf-8")
        # Extract the inline Rule 21 section (from its H2 header to the next ---)
        pattern = r"(## Rule 21 — Agent Workstream Coordination & Merge Governance\n)(.*?)(\n---\n)"
        match = re.search(pattern, instructions, re.DOTALL)
        self.assertIsNotNone(match, "Could not extract inline Rule 21 section")
        inline_body = match.group(2).strip("\n")

        self.assertEqual(
            canonical_body,
            inline_body,
            "Inline Rule 21 body does not match canonical rule body verbatim",
        )

    def test_existing_rules_01_to_18_intact(self):
        text = INSTRUCTIONS_MD.read_text(encoding="utf-8")
        for num in range(1, 19):
            header = f"## Rule {num:02d}"
            self.assertIn(
                header,
                text,
                f"Rule {num:02d} section header missing from instructions file",
            )


if __name__ == "__main__":
    unittest.main()