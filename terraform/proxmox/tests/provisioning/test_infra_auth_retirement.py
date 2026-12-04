"""Verify the exact legacy container is the only container eligible for removal."""

import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


RETIREMENT = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/infra-auth/retire-189.py"))


class RetirementTest(unittest.TestCase):
    def test_running_container_is_refused(self):
        inspection = [{
            "Name": "/crm-auth-auth-1", "Image": RETIREMENT["IMAGE"],
            "Config": {"Labels": {"com.docker.compose.project": "crm-auth", "com.docker.compose.service": "auth"}},
            "HostConfig": {"RestartPolicy": {"Name": "no"}},
            "State": {"Status": "running"},
        }]
        def docker(*args):
            return json.dumps(inspection) if args[0] == "inspect" else "known-container\n"

        check = RETIREMENT["inspect_stopped"]
        with patch.dict(check.__globals__, {"docker": docker}):
            with self.assertRaises(RuntimeError):
                check()
            inspection[0]["State"]["Status"] = "exited"
            self.assertEqual(check(), "known-container")

    def test_retirement_archives_files_and_is_repeatable_without_volume_flags(self):
        retire = RETIREMENT["retire"]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "recovery-189"
            archive.mkdir(mode=0o700)
            for name in RETIREMENT["FILES"]:
                (root / name).write_text(name)
            calls = []
            remaining = ["known-container"]

            def docker(*args):
                calls.append(args)
                if args[0] == "rm":
                    remaining.clear()
                return "protected-volume\n"

            def stopped():
                return remaining[0] if remaining else None

            with patch.dict(retire.__globals__, {
                "ROOT": root, "HISTORY": archive, "docker": docker, "inspect_stopped": stopped, "verify": stopped,
            }), patch.object(Path, "lstat", autospec=True) as inspect_archive:
                info = archive.stat()
                inspect_archive.return_value = type("Stat", (), {"st_mode": info.st_mode, "st_uid": 0})()
                retire()
                retire()
            self.assertEqual([call for call in calls if call[0] == "rm"], [("rm", "known-container")])
            self.assertTrue(all((archive / name).read_text() == name for name in RETIREMENT["FILES"]))
            self.assertTrue(all(not (root / name).exists() for name in RETIREMENT["FILES"]))


if __name__ == "__main__":
    unittest.main()
