from concurrent.futures import ThreadPoolExecutor
import contextlib
import importlib.util
import io
import json
import os
import re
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

    def test_concurrent_retry_and_modified_candidate(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            result = list(pool.map(self.publish, [1, 1]))
        self.assertEqual([p.returncode for p in result], [0, 0])
        (self.release(1) / "code").write_text("changed")
        retry = self.publish(1)
        self.assertNotEqual(retry.returncode, 0)
        self.assertIn(b"integrity", retry.stderr)

    def test_twenty_publications_with_consecutive_failed_deployments(self):
        for index in (1, 2):
            self.assertEqual(self.publish(index).returncode, 0)
        storage.point(self.root, "active", self.release(2))
        storage.point(self.root, "previous", self.release(1))
        for index in range(3, 25):
            sha = self.release(index).name
            archive_input = type("Input", (), {"buffer": io.BytesIO(self.archive.getvalue())})()
            pins = {str(self.release(i)) for i in (1, 2, index - 1)}

            def extract(args, **kwargs):
                if args[0] == "tar":
                    kwargs["input"] = archive_input.buffer.read()
                return actual_run(args, **kwargs)

            actual_run = subprocess.run
            with patch.object(storage, "references", return_value=pins), \
                    patch.object(storage.subprocess, "run", side_effect=extract), \
                    patch.dict(os.environ, {"IAC_MIN_FREE_MIB": "1", "IAC_MIN_FREE_PERCENT": "1"}):
                with storage.locked(self.root) as releases:
                    storage.publish(self.root, releases, sha, len(self.archive.getvalue()), 2, False, ["true"])
                # Active workload remains healthy, the new deployment itself fails.
                with self.assertRaises(subprocess.CalledProcessError):
                    storage.retain(self.root, self.releases, 2, False, ["false"], self.release(index))
            self.assertLessEqual(len(list(self.releases.iterdir())), 6)
        self.assertEqual((self.root / "active").resolve(), self.release(2))
        self.assertEqual((self.root / "previous").resolve(), self.release(1))

    def test_abandoned_staging_recovered_only_with_ownership_and_health(self):
        stage = self.releases / ".iac-upload"
        stage.mkdir()
        (stage / "partial").write_text("partial")
        with self.assertRaisesRegex(ValueError, "Unverified"):
            storage.publish(self.root, self.releases, self.release(1).name, 0, health=["true"])
        (self.releases / ".iac-upload.owner").write_text("release-storage v1\n")
        with patch.object(storage, "references", return_value={str(stage)}):
            with self.assertRaisesRegex(ValueError, "still referenced"):
                storage.publish(self.root, self.releases, self.release(1).name, 0, health=["true"])
        self.assertTrue(stage.is_dir())
        actual_run = subprocess.run

        def extract(args, **kwargs):
            if args[0] == "tar":
                kwargs["input"] = self.archive.getvalue()
            return actual_run(args, **kwargs)

        with patch.object(storage, "references", return_value=set()), \
                patch.object(storage.subprocess, "run", side_effect=extract), \
                patch.dict(os.environ, {"IAC_MIN_FREE_MIB": "1", "IAC_MIN_FREE_PERCENT": "1"}):
            storage.publish(self.root, self.releases, self.release(1).name, 0, health=["true"])
        self.assertFalse(stage.exists())
        self.assertTrue(storage.intact(self.release(1)))

    def test_historical_manifest_dry_run_drift_and_repeat(self):
        old = self.release(1)
        old.mkdir()
        (old / "payload").write_text("disposable")
        tmp = self.root / "tmp"
        tmp.mkdir()
        lockfile = tmp / "lss-qa-heavy.lock"
        lockfile.touch()
        manifest = self.root / "manifest.json"
        real_output = subprocess.check_output

        def command(args, **kwargs):
            if args == ["hostname"]:
                return "infra-sistenovo-qa"
            return real_output(args, **kwargs)

        def mapped_path(name):
            return {"/opt/agent-notifications-qa": self.root, "/tmp": tmp}.get(str(name), Path(name))

        with patch.object(storage, "Path", side_effect=mapped_path), \
                patch.object(storage, "references", return_value=set()), \
                patch.object(storage.subprocess, "check_output", side_effect=command):
            real_run = subprocess.run

            def run(args, **kwargs):
                if args[0] in ("docker", "journalctl"):
                    return None
                return real_run(args, **kwargs)

            with patch.object(storage.subprocess, "run", side_effect=run):
                output = io.StringIO()
                with contextlib.redirect_stdout(output):
                    storage.historical(self.root, self.releases, None, True, None, True)
                rows = [json.loads(line) for line in output.getvalue().splitlines()]
                row = next(item for item in rows if item.get("path") == str(old))
                manifest.write_text(json.dumps([{**row, "classification": "disposable", "evidence": "test fixture"}]))
                with contextlib.redirect_stdout(io.StringIO()) as plan:
                    storage.historical(self.root, self.releases, manifest, True, None, True)
                self.assertIn("would-remove-approved", plan.getvalue())
                self.assertTrue(old.exists())
                manifest_contents = manifest.read_text()
                manifest.write_text(manifest_contents.replace(row["fingerprint"], "0" * 64))
                with self.assertRaisesRegex(ValueError, "does not authorize"):
                    storage.historical(self.root, self.releases, manifest, True, ["true"], False)
                self.assertTrue(old.exists())
                manifest.write_text(manifest_contents)
                storage.historical(self.root, self.releases, manifest, True, ["true"], False)
                storage.historical(self.root, self.releases, manifest, True, ["true"], False)
                self.assertFalse(old.exists())
                self.assertTrue(lockfile.exists())

    def test_tmpdir_is_removed_after_failure(self):
        result = subprocess.run(
            [str(ROOT / "scripts/with-iac-tmp"), "bash", "-c", 'echo "$TMPDIR"; exit 4'],
            env={**os.environ, "IAC_TMP_ROOT": str(self.root)}, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 4)
        self.assertFalse(Path(result.stdout.strip()).exists())


class FleetAndCacheTests(unittest.TestCase):
    def test_inventory_and_rendered_profiles(self):
        inventory = json.loads((ROOT / "inventory/disk-hygiene.json").read_text())
        declared = inventory["services"]
        service_files = list((ROOT / "inventory/services").glob("*.yml"))
        self.assertEqual(set(declared), {path.stem for path in service_files})
        for path in service_files:
            self.assertEqual(declared[path.stem]["ct"], int(re.search(r"(?m)^  vmid: (\d+)", path.read_text())[1]))
        for profile in inventory["profiles"]:
            guest = subprocess.check_output(
                [str(ROOT / "scripts/install-ct-disk-hygiene.sh"), "--render", profile, "true"]
            )
            subprocess.run(["bash", "-n"], input=guest, check=True)

    def test_cache_keeps_lockfiles_and_symlinks_and_blocks_when_unsafe(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            cache, work = root / "cache", root / "work"
            cache.mkdir()
            work.mkdir()
            data = work / ".terraform"
            (data / "providers").mkdir(parents=True)
            helper = ROOT / "scripts/terraform-cached"
            terraform = root / "terraform"
            terraform.write_text("#!/bin/sh\nexit 0\n")
            terraform.chmod(0o755)
            env = {**os.environ, "PATH": f"{root}:{os.environ['PATH']}", "TF_PLUGIN_CACHE_DIR": str(cache),
                   "IAC_TF_CACHE_MAX_MIB": "1", "IAC_TF_INIT_HEADROOM_MIB": "0", "IAC_TF_CACHE_PRUNE": "exclusive",
                   "TF_DATA_DIR": str(data)}
            def run():
                return subprocess.run([str(helper), "init"], cwd=work, env=env, capture_output=True)
            self.assertEqual(run().returncode, 0)
            versions = []
            for version in ("1.0.0", "2.0.0", "3.0.0"):
                path = cache / "registry.terraform.io/hashicorp/test" / version
                path.mkdir(parents=True)
                (path / "plugin").write_bytes(b"x" * 450_000)
                versions.append(path)
            (data / "providers/current").symlink_to(versions[1])
            (work / ".terraform.lock.hcl").write_text(
                'provider "registry.terraform.io/hashicorp/test" {\n  version = "1.0.0"\n}\n'
            )
            self.assertEqual(run().returncode, 0)
            self.assertEqual([p.exists() for p in versions], [True, True, False])
            (versions[0] / "plugin").write_bytes(b"y" * 1_000_000)
            result = run()
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(b"cache blocked", result.stderr)
            self.assertTrue(versions[0].is_dir())
            self.assertTrue(versions[1].is_dir())


if __name__ == "__main__":
    unittest.main()
