import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("lss_on_demand", ROOT / "scripts/lss-ct630-on-demand.py")
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class DeployPlanTests(unittest.TestCase):
    def test_dry_run_has_strict_ssh_and_no_network(self):
        with patch.object(module.subprocess, "run") as run, patch.object(sys, "argv", ["deploy"]):
            with patch("sys.stdout", new=io.StringIO()) as output:
                self.assertEqual(module.main(), 0)
        run.assert_not_called()
        plan = json.loads(output.getvalue())
        self.assertEqual(plan["mutations"], "NONE")
        self.assertIn("StrictHostKeyChecking=yes", plan["ssh"])
        self.assertIn("BatchMode=yes", plan["ssh"])
        self.assertTrue(any("UserKnownHostsFile=" in item and item.endswith("/.ssh/known_hosts")
                            for item in plan["ssh"]))

    def test_payload_and_remote_program_compile(self):
        payload = module.build_payload("stage")
        self.assertIn("on-demand/shared_ingress_server.py", payload["map"]["ct630"])
        compile(module.remote_program("stage"), "<ct630-stage>", "exec")
        self.assertGreater(module.MIN_AVAILABLE_KIB, 20_000_000)


if __name__ == "__main__":
    unittest.main()
