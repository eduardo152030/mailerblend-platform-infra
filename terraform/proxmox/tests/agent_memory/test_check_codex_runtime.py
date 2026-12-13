"""Unit tests for scripts/check-codex-runtime.py (D-090)."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check-codex-runtime.py"
loader = importlib.machinery.SourceFileLoader("check_codex_runtime", str(SCRIPT))
spec = importlib.util.spec_from_loader("check_codex_runtime", loader)
checker = importlib.util.module_from_spec(spec)
loader.exec_module(checker)


class TestCodexRuntimeCheck(unittest.TestCase):
    def test_parse_version(self):
        self.assertEqual(checker.parse_version("codex-cli 0.177.4\n"), (0, 177, 4))
        self.assertEqual(checker.parse_version("0.180.0-beta.1"), (0, 180, 0))
        self.assertIsNone(checker.parse_version("unknown"))

    def test_read_configured_model_ignores_sections(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.toml"
            cfg.write_text('model = "gpt-6.3-astra"\n\n[projects."/tmp"]\nmodel = "other"\n', encoding="utf-8")
            self.assertEqual(checker.read_configured_model(cfg), "gpt-6.3-astra")
            self.assertIsNone(checker.read_configured_model(Path(tmp) / "missing.toml"))

    def test_main_accepts_reference_runtime(self):
        proc = subprocess.CompletedProcess(args=[], returncode=0, stdout="codex-cli 0.177.4\n", stderr="")
        with mock.patch.object(checker.shutil, "which", return_value="/usr/bin/codex"), \
             mock.patch.object(checker.subprocess, "run", return_value=proc), \
             mock.patch.object(checker, "read_configured_model", return_value="gpt-6.3-astra"):
            self.assertEqual(checker.main([]), 0)
            self.assertEqual(checker.main(["--exact"]), 0)

    def test_main_rejects_old_cli_and_wrong_model(self):
        old = subprocess.CompletedProcess(args=[], returncode=0, stdout="codex-cli 0.166.0\n", stderr="")
        with mock.patch.object(checker.shutil, "which", return_value="/usr/bin/codex"), \
             mock.patch.object(checker.subprocess, "run", return_value=old), \
             mock.patch.object(checker, "read_configured_model", return_value="gpt-6.3-astra"):
            self.assertEqual(checker.main([]), 1)

        new = subprocess.CompletedProcess(args=[], returncode=0, stdout="codex-cli 0.177.4\n", stderr="")
        with mock.patch.object(checker.shutil, "which", return_value="/usr/bin/codex"), \
             mock.patch.object(checker.subprocess, "run", return_value=new), \
             mock.patch.object(checker, "read_configured_model", return_value="gpt-6.2-astra"):
            self.assertEqual(checker.main([]), 1)

    def test_main_exact_rejects_newer_minor_when_pinned(self):
        newer = subprocess.CompletedProcess(args=[], returncode=0, stdout="codex-cli 0.178.0\n", stderr="")
        with mock.patch.object(checker.shutil, "which", return_value="/usr/bin/codex"), \
             mock.patch.object(checker.subprocess, "run", return_value=newer), \
             mock.patch.object(checker, "read_configured_model", return_value="gpt-6.3-astra"):
            self.assertEqual(checker.main([]), 0)
            self.assertEqual(checker.main(["--exact"]), 1)

    def test_missing_binary_returns_error(self):
        with mock.patch.object(checker.shutil, "which", return_value=None):
            self.assertEqual(checker.main(["--codex-bin", "missing-codex"]), 2)


if __name__ == "__main__":
    unittest.main()
