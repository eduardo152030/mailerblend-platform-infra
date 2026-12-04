import importlib.util
import json
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "services/infra-sistenovo-qa/resize-profile-b.py"
spec = importlib.util.spec_from_file_location("ct637_profile_b", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class CT637ProfileBTests(unittest.TestCase):
    def test_backup_receipt_is_mandatory_and_complete(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            path.write_text("{}")
            with self.assertRaisesRegex(ValueError, "Gate B"):
                module.receipt_valid(path)
            path.write_text(json.dumps({"result": "PASS", "ct_id": 637,
                "full_archive_verified": True, "restore_files_verified": True, "off_host_verified": True}))
            self.assertEqual(module.receipt_valid(path)["ct_id"], 637)

    def test_execute_requires_exact_no_shrink_ack_before_any_live_read(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "receipt.json"
            path.write_text(json.dumps({"result": "PASS", "ct_id": 637,
                "full_archive_verified": True, "restore_files_verified": True, "off_host_verified": True}))
            argv = [str(SCRIPT), "--execute", "--backup-receipt", str(path)]
            with patch("sys.argv", argv), patch.object(module, "call") as call:
                with self.assertRaisesRegex(ValueError, "acknowledgment"):
                    module.main()
                call.assert_not_called()

    def test_resize_is_guarded_by_execute_and_preservation(self):
        text = SCRIPT.read_text()
        self.assertIn('if args.execute and before == 15 * 2**30:', text)
        self.assertIn('"Stable QA differs from the reviewed preservation manifest"', text)
        self.assertNotIn("rootfs\", \"15G\"", text)


    def test_filesystem_size_and_uuid_are_verified(self):
        output = "Filesystem UUID: test-uuid\nFilesystem features: has_journal resize_inode\nBlock count: 3932160\nBlock size: 4096\n"
        with patch.object(module, "call", return_value=output) as call:
            identity = module.filesystem_identity()
        self.assertEqual(identity, {"bytes": 15 * 2**30, "uuid": "test-uuid"})
        call.assert_called_once_with("dumpe2fs", "-h", "/dev/pve/vm-637-disk-0")
        with patch.object(module, "call", return_value=output.replace("resize_inode", "extents")):
            with self.assertRaisesRegex(ValueError, "online growth"):
                module.filesystem_identity()

    def test_lv_filesystem_mismatch_fails_closed(self):
        source = SCRIPT.read_text()
        self.assertIn('filesystem_before["bytes"] != before', source)
        self.assertIn('filesystem_after["bytes"] != after', source)
        self.assertIn('filesystem_after["uuid"] != filesystem_before["uuid"]', source)


    def test_static_manifest_does_not_pin_pre_resource_start_times(self):
        source = SCRIPT.read_text()
        expected_block = source.split("expected = ", 1)[1].split("if actual != expected", 1)[0]
        self.assertNotIn('row["started_at"]', expected_block)
        self.assertIn('container_identity() != stable_before', source)


    def test_container_identity_parses_docker_id_lines(self):
        ids = [f"id{i}" for i in range(11)]
        rows = [{"Name": f"/c{i}", "Id": f"id{i}",
                 "State": {"StartedAt": "synthetic"}, "Image": f"image{i}"} for i in range(11)]
        with patch.object(module, "call", side_effect=["\n".join(ids), json.dumps(rows)]):
            result = module.container_identity()
        self.assertEqual(len(result), 11)
        self.assertEqual(result["c0"], {"id": "id0", "started_at": "synthetic", "image": "image0"})
        with patch.object(module, "call", return_value="one\ntwo"):
            with self.assertRaisesRegex(ValueError, "exactly 11"):
                module.container_identity()


if __name__ == "__main__":
    unittest.main()
