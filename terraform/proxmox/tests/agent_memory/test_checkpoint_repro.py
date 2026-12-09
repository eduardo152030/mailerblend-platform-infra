"""Regression test for the upstream checkpoint-gap reproducer."""
import re
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "docs" / "roadmap" / "evidence" / "infra-agent-memory" / "checkpoint-gap-repro.sh"


class CheckpointGapReproTests(unittest.TestCase):
    def test_script_runs_and_reproduces_404(self):
        """The reproducer uses a valid port, starts the pinned image and returns 404."""
        result = subprocess.run(
            ["sh", str(SCRIPT)],
            capture_output=True, text=True, timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("REPRODUCED", result.stdout)
        self.assertIn("404", result.stdout)
        # No impossible port literal remains in the script.
        script_text = SCRIPT.read_text()
        self.assertFalse(re.search(r'\b1\d{5,}\b', script_text), "script contains an invalid port number")


if __name__ == "__main__":
    unittest.main()
