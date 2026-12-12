#!/usr/bin/env python3
"""Regression tests for drain_spool per-record validation (Part of #399).

Covers the defect found in Codex's review of PR #407: the per-record
signature/scope validation, quarantine and delivery block was dedented out of
``for record_file in records:``, so only the last record of the last non-empty
scope was processed, and an empty scope directory raised UnboundLocalError.

All transport is mocked; no live service is touched.
"""
from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_mcp_native import load_adapter_module

adapter = load_adapter_module()

SERVER = "https://192.168.1.76:49374"
TOKEN = "aim_testtoken"


def _signed_record(event_id: str, agent: str = "kimi", workspace: str = "w", project: str = "p") -> dict:
    envelope = adapter.build_event_envelope(
        "memory.created", workspace, project, agent, f"corr-{event_id}", "success", {},
        event_id=event_id, token=TOKEN,
    )
    payload = {}
    envelope["integrity"] = adapter.sign_record(envelope, payload, TOKEN)
    return {"envelope": envelope, "payload": payload}


def _write_record(scope_dir: Path, record: dict) -> Path:
    target = scope_dir / f"{record['envelope']['event_id']}.json"
    target.write_text(json.dumps(record))
    return target


class TestDrainSpoolPerRecord(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.spool = Path(self._tmp.name) / "spool"
        os.environ["AI_MEMORY_SPOOL_DIR"] = str(self.spool)
        self.addCleanup(self._tmp.cleanup)
        self.addCleanup(os.environ.pop, "AI_MEMORY_SPOOL_DIR", None)

    def _drain(self, fake_call):
        with mock.patch.object(adapter.memory, "call_tool", side_effect=fake_call):
            with mock.patch("sys.stderr", new_callable=io.StringIO):
                return adapter.drain_spool(SERVER, Path("/ca.crt"), TOKEN, "kimi")

    def test_multi_record_scope_all_delivered(self):
        scope = adapter.spool_dir("kimi", "w", "p")
        for n in range(3):
            _write_record(scope, _signed_record(f"multi-{n}"))
        written = []

        def fake_call(server, ca_file, token, tool, arguments):
            written.append(arguments["path"])
            return {"content": [{"type": "text", "text": "{}"}]}

        result = self._drain(fake_call)
        self.assertEqual(result, {"delivered": 3, "failed": 0, "quarantined": 0})
        self.assertEqual(len(written), 3)
        self.assertEqual(list(scope.glob("*.json")), [])

    def test_empty_scope_directory_no_unbound_error(self):
        adapter.spool_dir("kimi", "empty-scope")  # exists but holds no *.json
        scope = adapter.spool_dir("kimi", "w", "p")
        _write_record(scope, _signed_record("after-empty"))
        written = []

        def fake_call(server, ca_file, token, tool, arguments):
            written.append(arguments["path"])
            return {"content": [{"type": "text", "text": "{}"}]}

        result = self._drain(fake_call)  # must not raise UnboundLocalError
        self.assertEqual(result, {"delivered": 1, "failed": 0, "quarantined": 0})
        self.assertEqual(written, ["_events/after-empty.md"])

    def test_mixed_scope_quarantines_bad_records(self):
        scope = adapter.spool_dir("kimi", "w", "p")
        (scope / "malformed.json").write_text("{not json")
        bad_sig = _signed_record("bad-sig")
        bad_sig["envelope"]["integrity"]["value"] = "0" * 64
        _write_record(scope, bad_sig)
        _write_record(scope, _signed_record("valid"))

        written = []

        def fake_call(server, ca_file, token, tool, arguments):
            written.append(arguments["path"])
            return {"content": [{"type": "text", "text": "{}"}]}

        result = self._drain(fake_call)
        self.assertEqual(result, {"delivered": 1, "failed": 0, "quarantined": 2})
        self.assertEqual(written, ["_events/valid.md"])
        quarantined = sorted(p.name for p in (scope / "quarantine").glob("*.json"))
        self.assertEqual(quarantined, ["bad-sig.json", "malformed.json"])
        self.assertEqual(list(scope.glob("*.json")), [])


if __name__ == "__main__":
    unittest.main()
