from __future__ import annotations

import json
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
AGENTS = ROOT / ".github" / "agents"
SKILLS = ROOT / ".github" / "skills"
PROMPTS = ROOT / ".github" / "prompts"
LOCAL_TOOLS = {
    "read/readFile", "search/textSearch", "search/fileSearch", "search/listDirectory",
    "search/changes", "edit/editFiles", "edit/createFile", "edit/createDirectory",
    "execute/runInTerminal", "execute/getTerminalOutput", "execute/testFailure",
}


def frontmatter(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if lines[0] != "---":
        raise AssertionError(f"{path}: missing YAML frontmatter")
    end = lines.index("---", 1)
    return yaml.safe_load("\n".join(lines[1:end])), "\n".join(lines[end + 1:])


class CustomizationFileTests(unittest.TestCase):
    def test_agent_frontmatter_tools_and_handoffs(self):
        files = sorted(AGENTS.glob("*.agent.md"))
        self.assertEqual(len(files), 5)
        names = set()
        handoffs = []
        allowed_fields = {"name", "description", "argument-hint", "target", "tools", "agents", "hooks", "handoffs"}
        for path in files:
            with self.subTest(agent=path.name):
                metadata, body = frontmatter(path)
                self.assertLessEqual(set(metadata), allowed_fields)
                self.assertEqual(metadata["target"], "vscode")
                self.assertTrue(metadata["description"])
                self.assertLessEqual(len(body.splitlines()), 60)
                self.assertIn("ai-memory", body)
                self.assertIn("MEMORY: UNAVAILABLE — not queried", body)
                self.assertLessEqual(set(metadata["tools"]), LOCAL_TOOLS)
                self.assertNotIn("*", metadata["tools"])
                self.assertEqual(metadata["agents"], [])
                names.add(metadata["name"])
                handoffs.extend(metadata.get("handoffs", []))
                for event, actions in metadata.get("hooks", {}).items():
                    self.assertEqual(event, "PreToolUse")
                    for action in actions:
                        self.assertEqual(action["type"], "command")
                        self.assertIn("mca_pre_tool.py", action["command"])
                        self.assertIsInstance(action["timeout"], int)
        self.assertEqual(names, {"mca-planner", "mca-implementer", "mca-reviewer", "content-agent", "agent-notifier"})
        self.assertTrue(handoffs)
        for handoff in handoffs:
            self.assertIn(handoff["agent"], names)
            self.assertEqual(set(handoff), {"label", "agent", "prompt", "send"})
            self.assertFalse(handoff["send"])

    def test_skill_names_and_descriptions(self):
        files = sorted(SKILLS.glob("*/SKILL.md"))
        self.assertEqual(len(files), 7)
        for path in files:
            with self.subTest(skill=path.parent.name):
                metadata, body = frontmatter(path)
                self.assertEqual(set(metadata), {"name", "description"})
                self.assertEqual(metadata["name"], path.parent.name)
                self.assertRegex(metadata["name"], r"^[a-z0-9-]{1,64}$")
                self.assertLessEqual(len(metadata["description"]), 1024)
                self.assertTrue(body.strip())

    def test_prompt_agents_exist_and_tools_are_not_overridden(self):
        agent_names = {frontmatter(path)[0]["name"] for path in AGENTS.glob("*.agent.md")}
        files = sorted(PROMPTS.glob("*.prompt.md"))
        self.assertEqual(len(files), 5)
        for path in files:
            with self.subTest(prompt=path.name):
                metadata, _ = frontmatter(path)
                self.assertEqual(set(metadata), {"name", "description", "argument-hint", "agent"})
                self.assertIn(metadata["agent"], agent_names)
                self.assertNotIn("tools", metadata)

    def test_local_hook_schema_and_commands(self):
        config = json.loads((ROOT / ".github" / "hooks" / "mca-guardrails.json").read_text(encoding="utf-8"))
        self.assertEqual(set(config), {"hooks"})
        self.assertEqual(set(config["hooks"]), {"PreToolUse", "PostToolUse"})
        for event, actions in config["hooks"].items():
            for action in actions:
                self.assertEqual(set(action), {"type", "command", "timeout"})
                self.assertEqual(action["type"], "command")
                self.assertIn("python3 .github/hooks/scripts/mca_", action["command"])
                self.assertGreater(action["timeout"], 0)

    def test_workspace_settings_and_memory_placeholders(self):
        settings = json.loads((ROOT / ".vscode" / "settings.json").read_text(encoding="utf-8"))
        self.assertIs(settings["chat.useHooks"], True)
        self.assertEqual(settings["chat.agentFilesLocations"], {".github/agents": True})
        mcp = json.loads((ROOT / ".vscode" / "mcp.json").read_text(encoding="utf-8"))
        self.assertEqual(set(mcp["servers"]), {"ai-memory"})
        memory = mcp["servers"]["ai-memory"]
        self.assertEqual(memory["type"], "http")
        self.assertEqual(memory["url"], "${env:MCA_AI_MEMORY_URL}")
        self.assertEqual(memory["headers"]["Authorization"], "Bearer ${env:MCA_AI_MEMORY_TOKEN}")


if __name__ == "__main__":
    unittest.main()
