import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / "scripts/release-storage.py"
spec = importlib.util.spec_from_file_location("storage", HELPER)
storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)


class StorageTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "service"
        self.releases = self.root / "releases"
        self.releases.mkdir(parents=True)
        self.archive = io.BytesIO()
        with tarfile.open(fileobj=self.archive, mode="w") as archive:
            file = tarfile.TarInfo("code")
            file.size = 4
            archive.addfile(file, io.BytesIO(b"code"))

    def publish(self, index, **options):
        sha = f"{index:040x}"
        return subprocess.run(
            ["python3", str(HELPER), str(self.root), "publish", sha, str(len(self.archive.getvalue()))],
            input=self.archive.getvalue(), capture_output=True,
            env={**os.environ, "IAC_MIN_FREE_MIB": "1", "IAC_MIN_FREE_PERCENT": "1", **options},
        )

    def release(self, index):
        return self.releases / f"{index:040x}"

    def test_retention_pins_and_preserves_modified_and_unmanaged_trees(self):
        for index in range(1, 8):
            result = self.publish(index)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.release(8).mkdir()
        (self.release(2) / "untracked-data").write_text("preserve")
        storage.point(self.root, "active", self.release(1))
        storage.point(self.root, "rollback-pin", self.release(3))
        pins = {str(self.release(i)) for i in (1, 3, 7)}
        with patch.object(storage, "references", return_value=pins) as references:
            storage.retain(self.root, self.releases, 2, False, ["true"])
            self.assertGreaterEqual(references.call_count, 2)
        self.assertEqual(list(sorted(self.releases.iterdir())), [self.release(i) for i in (1, 2, 3, 5, 6, 7, 8)])

    def test_referenced_bind_and_process_paths(self):
        self.assertTrue(storage.protected(self.release(1), {str(self.release(1) / "data")}))
        self.assertFalse(storage.protected(self.release(1), {str(self.release(1)) + "-other"}))

    def test_failed_health_and_disk_never_change_active_release(self):
        for index in range(1, 4):
            self.assertEqual(self.publish(index).returncode, 0)
        storage.point(self.root, "active", self.release(1))
        with self.assertRaises(subprocess.CalledProcessError):
            storage.retain(self.root, self.releases, 1, False, ["false"], self.release(3))
        self.assertNotEqual(self.publish(4, IAC_MIN_FREE_MIB="1000000000").returncode, 0)
        self.assertEqual((self.root / "active").resolve(), self.release(1))
        self.assertEqual((self.root / "source").resolve(), self.release(3))
        self.assertEqual(len(list(self.releases.iterdir())), 3)

    def test_cli_retry_activation_and_post_health_failure(self):
        for index in range(1, 5):
            self.assertEqual(self.publish(index).returncode, 0)
        self.assertEqual(self.publish(4).returncode, 0)
        count = self.root / "health-count"
        storage.point(self.root, "active", self.release(1))
        with patch.object(storage, "references", side_effect=lambda *args: {
            str(self.release(1)), str(self.release(4)),
        }):
            with self.assertRaises(subprocess.CalledProcessError):
                storage.retain(
                    self.root, self.releases, 1, False,
                    ["bash", "-c", 'if test -e "$1"; then exit 1; fi; touch "$1"', "test", str(count)],
                    self.release(4),
                )
        self.assertEqual((self.root / "active").resolve(), self.release(4))
        self.assertEqual((self.root / "previous").resolve(), self.release(1))
        self.assertFalse(self.release(2).exists())
        self.assertTrue(self.release(3).exists())

    def test_cli_accepts_health_command_and_flags(self):
        self.assertEqual(self.publish(1).returncode, 0)
        arguments = [str(HELPER), str(self.root), "retain", "--keep", "2",
                     "--activate", str(self.release(1)), "--", "true"]
        with patch("sys.argv", arguments), patch.object(storage, "references", return_value=set()):
            storage.main()
        self.assertEqual((self.root / "active").resolve(), self.release(1))

    def test_docker_references_include_stopped_containers_and_unused_named_volumes(self):
        self.release(1).mkdir()
        storage.point(self.root, "source", self.release(1))
        container = {
            "Mounts": [{"Source": str(self.release(2) / "bind")}],
            "Config": {"Labels": {"com.docker.compose.project.working_dir": str(self.release(3))}},
        }
        volume = {"Mountpoint": "/var/lib/docker/volumes/test/_data",
                  "Options": {"device": str(self.release(4) / "data")}}
        responses = ["stopped-container", json.dumps([container]), "unused-volume", json.dumps([volume])]
        with patch.dict(os.environ, {"DOCKER_HOST": "", "DOCKER_CONTEXT": ""}), \
                patch.object(Path, "iterdir", autospec=True, side_effect=lambda path:
                             iter(()) if path == Path("/proc") else iter(path.glob("*"))), \
                patch.object(storage.subprocess, "check_output", side_effect=responses) as docker:
            paths = storage.references(self.root, True)
        self.assertIn("stopped-container", docker.call_args_list[1].args[0])
        for index in range(1, 5):
            self.assertTrue(storage.protected(self.release(index), paths))

    def test_tmpdir_is_removed_after_failure(self):
        result = subprocess.run(
            [str(ROOT / "scripts/with-iac-tmp"), "bash", "-c", 'echo "$TMPDIR"; exit 4'],
            env={**os.environ, "IAC_TMP_ROOT": str(self.root)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 4)
        self.assertFalse(Path(result.stdout.strip()).exists())


if __name__ == "__main__":
    unittest.main()
