import contextlib
import hashlib
import importlib.util
import io
import json
import os
import stat
import tempfile
from pathlib import Path
from unittest import TestCase, main
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
MODULE = ROOT / "services/infra-sistenovo-qa/lss/apply_research_workflow.py"


def load():
    spec = importlib.util.spec_from_file_location("lss_apply_research_workflow", MODULE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


WORKFLOW = {
    "name": "LSS — Commercial Discovery and Research",
    "nodes": [{"name": "Start"}],
    "connections": {},
    "settings": {},
    "active": False,
}

PREVIOUS = {
    "name": "LSS — Commercial Discovery and Research",
    "nodes": [{"name": "Old Start"}],
    "connections": {},
    "settings": {},
    "active": False,
}

MUTATED = {
    "name": "LSS — Commercial Discovery and Research",
    "nodes": [{"name": "Mutated Start"}],
    "connections": {},
    "settings": {},
    "active": False,
}


class ReconcileTest(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load()

    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.backup_dir = Path(self._tmpdir.name) / "backups"
        self.addCleanup(self._tmpdir.cleanup)

    def test_create_inactive_when_no_previous_and_apply(self):
        with patch.object(self.module, "current", return_value=None), \
             patch.object(self.module, "import_graph") as mock_import:
            result = self.module.reconcile(WORKFLOW, self.backup_dir, True)

        self.assertEqual(result, "CREATED_INACTIVE")
        mock_import.assert_called_once_with(WORKFLOW)
        self.assertFalse(self.backup_dir.exists())
        self.assertFalse(list(Path(self._tmpdir.name).glob("*.json")))

    def test_noop_when_current_equals_workflow_and_apply(self):
        with patch.object(self.module, "current", return_value=WORKFLOW), \
             patch.object(self.module, "import_graph") as mock_import:
            result = self.module.reconcile(WORKFLOW, self.backup_dir, True)

        self.assertEqual(result, "UNCHANGED")
        mock_import.assert_not_called()
        self.assertFalse(self.backup_dir.exists())

    def test_dry_run_create_inactive_when_no_previous(self):
        with patch.object(self.module, "current", return_value=None), \
             patch.object(self.module, "import_graph") as mock_import:
            result = self.module.reconcile(WORKFLOW, self.backup_dir, False)

        self.assertEqual(result, "CREATE_INACTIVE")
        mock_import.assert_not_called()
        self.assertFalse(self.backup_dir.exists())

    def test_dry_run_update_inactive_when_previous_differs(self):
        with patch.object(self.module, "current", return_value=PREVIOUS), \
             patch.object(self.module, "import_graph") as mock_import:
            result = self.module.reconcile(WORKFLOW, self.backup_dir, False)

        self.assertEqual(result, "UPDATE_INACTIVE")
        mock_import.assert_not_called()
        self.assertFalse(self.backup_dir.exists())

    def test_update_inactive_creates_backup_and_imports(self):
        with patch.object(self.module, "current", return_value=PREVIOUS), \
             patch.object(self.module, "import_graph") as mock_import:
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                result = self.module.reconcile(WORKFLOW, self.backup_dir, True)

        self.assertEqual(result, "UPDATED_INACTIVE")
        self.assertTrue(self.backup_dir.exists())
        self.assertEqual(stat.S_IMODE(os.stat(self.backup_dir).st_mode), 0o700)

        backup_files = list(self.backup_dir.glob("LssResearch416v1-*.json"))
        self.assertEqual(len(backup_files), 1)
        backup_path = backup_files[0]
        self.assertTrue(backup_path.name.startswith("LssResearch416v1-"))
        self.assertTrue(backup_path.name.endswith(".json"))

        with open(backup_path, "r") as f:
            backup_content = json.load(f)
        self.assertEqual(backup_content, PREVIOUS)

        output_lines = stdout.getvalue().strip().split("\n")
        self.assertEqual(len(output_lines), 1)
        parts = output_lines[0].split()
        self.assertEqual(parts[0], "BACKUP")
        self.assertEqual(parts[1], str(backup_path))
        expected_sha256 = hashlib.sha256(backup_path.read_bytes()).hexdigest()
        self.assertEqual(parts[2], expected_sha256)

        mock_import.assert_called_once_with(WORKFLOW)

    def test_update_failure_restores_previous(self):
        with patch.object(self.module, "current", side_effect=[PREVIOUS, MUTATED]), \
             patch.object(self.module, "import_graph", side_effect=[SystemExit("Import or readback failed"), None]) as mock_import:
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                with self.assertRaises(SystemExit):
                    self.module.reconcile(WORKFLOW, self.backup_dir, True)

        self.assertEqual(mock_import.call_count, 2)
        mock_import.assert_any_call(WORKFLOW)
        mock_import.assert_any_call(PREVIOUS)

        backup_files = list(self.backup_dir.glob("LssResearch416v1-*.json"))
        self.assertEqual(len(backup_files), 1)
        with open(backup_files[0], "r") as f:
            backup_content = json.load(f)
        self.assertEqual(backup_content, PREVIOUS)

    def test_update_failure_no_restore_when_current_unchanged(self):
        with patch.object(self.module, "current", side_effect=[PREVIOUS, PREVIOUS]), \
             patch.object(self.module, "import_graph", side_effect=SystemExit("Import or readback failed")) as mock_import:
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                with self.assertRaises(SystemExit):
                    self.module.reconcile(WORKFLOW, self.backup_dir, True)

        mock_import.assert_called_once_with(WORKFLOW)

    def test_identity_change_preserves_failure_and_stops_restore(self):
        failure = SystemExit("readback failed")
        with patch.object(self.module, "current", side_effect=[PREVIOUS, SystemExit("active")]), \
             patch.object(self.module, "import_graph", side_effect=failure) as write, \
             contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaisesRegex(SystemExit, "Unsafe target") as result:
                self.module.reconcile(WORKFLOW, self.backup_dir, True)
        self.assertIs(result.exception.__cause__, failure)
        write.assert_called_once_with(WORKFLOW)

    def test_create_failure_no_restore(self):
        with patch.object(self.module, "current", return_value=None), \
             patch.object(self.module, "import_graph", side_effect=SystemExit("Import or readback failed")) as mock_import:
            with self.assertRaises(SystemExit):
                self.module.reconcile(WORKFLOW, self.backup_dir, True)

        mock_import.assert_called_once_with(WORKFLOW)


class ProviderTests(TestCase):
    def test_release_files_and_profiles(self):
        module = load()
        manifest = json.loads((MODULE.parent / "research-release.json").read_text())
        for path, digest in manifest["sha256"].items():
            self.assertEqual(hashlib.sha256((ROOT / path).read_bytes()).hexdigest(), digest)
        source = json.loads((MODULE.parent / "workflows/commercial-discovery-research.json").read_text())
        profile = dict(module.QA, ENVIRONMENT="PRODUCTION", SOURCE="AUTHORIZED",
                       ANALYSIS_MODE="LOCAL_INFERENCE", MODEL="review-model", PLACES_PROVIDER="PLACES",
                       CRM_ORIGIN="https://crm.example.test", PLACES_URL="https://places.example.test",
                       INFERENCE_URL="https://inference.example.test", DISCOVERY_URL="https://search.example.test")
        packs = "GUARDIAN,MOTOR,FORTALEZA"
        commercial = module.render(source, profile, packs)
        isolated = module.render(source, module.QA, packs)
        self.assertEqual(commercial["connections"], isolated["connections"])
        self.assertEqual(commercial["name"], isolated["name"])
        self.assertFalse(commercial["active"])
        self.assertNotIn("mock-providers:", json.dumps(commercial))
        self.assertNotIn("research-mock-v1", json.dumps(commercial))
        for origin in ("http://crm.example.test", "https://.", "https://host:badport", "https://host:65536"):
            with self.subTest(origin=origin), self.assertRaises(SystemExit):
                module.render(source, dict(profile, CRM_ORIGIN=origin), packs)

    def test_qa_e4b_accepts_all_packs_and_matches_qa_graph(self):
        module = load()
        source = json.loads((MODULE.parent / "workflows/commercial-discovery-research.json").read_text())
        packs = "GUARDIAN,MOTOR,FORTALEZA"
        qa_result = module.render(source, module.QA, packs)
        e4b_result = module.render(source, module.QA_E4B, packs)
        self.assertEqual(qa_result["connections"], e4b_result["connections"])
        self.assertEqual(qa_result["name"], e4b_result["name"])
        self.assertFalse(e4b_result["active"])
        self.assertIn("gemma-4-e4b", json.dumps(e4b_result))
        self.assertNotIn("research-mock-v1", json.dumps(e4b_result))

    def test_qa_e4b_rejects_invalid_pack_selection(self):
        module = load()
        source = json.loads((MODULE.parent / "workflows/commercial-discovery-research.json").read_text())
        for bad_packs in ("UNKNOWN", "GUARDIAN,GUARDIAN", ""):
            with self.subTest(packs=bad_packs), self.assertRaises(SystemExit):
                module.render(source, module.QA_E4B, bad_packs)


if __name__ == "__main__":
    main()
