"""Both GoTrue profiles must probe only the verified internal Compose network."""
import ast
import ipaddress
import json
from pathlib import Path
import runpy
import stat
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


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


class CutoverAuthorityTest(unittest.TestCase):
    def test_ct639_finds_existing_operator_with_other_users(self):
        path = Path(__file__).resolve().parents[2] / "services/infra-composable-crm/compose/crm-auth/bootstrap.py"
        lookup = runpy.run_path(str(path))["operator_accounts"]
        batch = [{"id": "probe", "email": "probe@example.test"}, {"id": "owner", "email": "owner@example.test"}]
        with patch.dict(lookup.__globals__, {"request": Mock(return_value={"users": batch})}):
            self.assertEqual(lookup("http://172.20.0.2:9999", "owner@example.test", "synthetic"), [batch[1]])
            with self.assertRaises(SystemExit):
                lookup("http://172.20.0.2:9999", "missing@example.test", "synthetic")

    def test_release_authority_modes_and_marker_permissions(self):
        path = Path(__file__).resolve().parents[2] / "services/infra-composable-crm/compose/crm-notifications/release.py"
        function = next(node for node in ast.parse(path.read_text()).body
                        if isinstance(node, ast.FunctionDef) and node.name == "read_auth_authority")
        namespace = {"stat": stat}
        exec(compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"), namespace)
        read = namespace["read_auth_authority"]
        marker = Mock()
        marker.lstat.side_effect = FileNotFoundError
        with self.assertRaises(FileNotFoundError):
            read(marker)
        marker.lstat.side_effect = None
        marker.lstat.return_value = SimpleNamespace(st_mode=stat.S_IFREG | 0o600, st_uid=0)
        marker.read_text.return_value = "ct639"
        self.assertEqual(read(marker), "ct639")
        for value in ("ct618", "frozen"):
            marker.read_text.return_value = value
            with self.assertRaises(ValueError):
                read(marker)
        marker.lstat.return_value = SimpleNamespace(st_mode=stat.S_IFREG | 0o644, st_uid=0)
        with self.assertRaises(ValueError):
            read(marker)


if __name__ == "__main__":
    unittest.main()
