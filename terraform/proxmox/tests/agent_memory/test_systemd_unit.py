"""Regression tests for the infra-agent-memory systemd unit."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UNIT = ROOT / "services" / "infra-agent-memory" / "systemd" / "infra-agent-memory.service"


class SystemdUnitTests(unittest.TestCase):
    def test_unit_uses_deploy_lifecycle(self):
        text = UNIT.read_text()
        self.assertIn("ExecStart=/opt/infra-agent-memory/deploy.sh", text)
        self.assertNotIn("docker compose -f compose.yml up -d --wait", text.split("ExecStart=")[1])
        # No unconditional removal of stopped containers.
        self.assertNotRegex(text, re.compile(r"ExecStartPre.*docker compose.*rm -f"))

    def test_unit_bootstraps_secrets_and_tls(self):
        text = UNIT.read_text()
        self.assertIn("ExecStartPre=/opt/infra-agent-memory/setup-secrets.sh", text)
        self.assertIn("ExecStartPre=/opt/infra-agent-memory/setup-tls.sh", text)


if __name__ == "__main__":
    unittest.main()
