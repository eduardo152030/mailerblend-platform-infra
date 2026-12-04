"""Both GoTrue profiles must probe only the verified internal Compose network."""
import ipaddress
import json
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


PROBE = runpy.run_path(str(Path(__file__).resolve().parents[2] / "services/infra-auth/monitoring/probe.py"))
ADDRESS = PROBE["private_probe_address"]
INTERNAL = "infra-auth_default"
SMTP = "infra-auth_cutover_smtp"


class PrivateCutoverProbeTest(unittest.TestCase):
    def validate(self, mode, networks, bindings, internal=True):
        container = {
            "Config": {"Labels": {
                "com.docker.compose.project": "infra-auth",
                "com.docker.compose.service": "auth",
            }},
            "NetworkSettings": {"Networks": networks},
            "HostConfig": {"PortBindings": bindings},
        }
        def inspect(*args):
            self.assertEqual(args, ("network", "inspect", INTERNAL))
            return json.dumps([{"Internal": internal}]).encode()

        with patch.dict("os.environ", {"INFRA_AUTH_PROBE_PROFILE": mode}), \
             patch.dict(ADDRESS.__globals__, {"docker": inspect}), patch("subprocess.run"):
            return ADDRESS(container)

    def test_isolated_profile_still_accepts_internal_address_only(self):
        self.assertEqual(
            self.validate("isolated", {INTERNAL: {"IPAddress": "172.20.0.2"}}, {}),
            ipaddress.ip_address("172.20.0.2"),
        )

    def test_production_probe_still_uses_internal_address(self):
        networks = {INTERNAL: {"IPAddress": "172.20.0.2"}, SMTP: {"IPAddress": "172.21.0.2"}}
        self.assertEqual(
            self.validate("cutover", networks, {"9999/tcp": [{"HostIp": "192.168.1.75", "HostPort": "18090"}]}),
            ipaddress.ip_address("172.20.0.2"),
        )
        with self.assertRaises(ValueError):
            self.validate("cutover", networks, {"9999/tcp": [{"HostIp": "0.0.0.0", "HostPort": "18090"}]})
        with self.assertRaises(ValueError):
            self.validate("cutover", networks, {"9999/tcp": [{"HostIp": "192.168.1.75", "HostPort": "18090"}]}, False)


if __name__ == "__main__":
    unittest.main()
