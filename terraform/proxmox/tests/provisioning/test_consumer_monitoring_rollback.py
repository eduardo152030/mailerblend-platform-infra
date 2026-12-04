"""Exercise the standard monitoring rollback for a disposable CT639 catalogue."""

import importlib.util
import json
import io
from datetime import datetime, timezone
from pathlib import Path
import sys
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("failure", ["rollback", "blackbox", "inventory", "replay"])
def test_ct639_activation_transaction(tmp_path, monkeypatch, failure):
    script = Path(__file__).resolve().parents[2] / "scripts/activate-lxc-monitoring.py"
    monkeypatch.syspath_prepend(str(script.parent))
    spec = importlib.util.spec_from_file_location("ct639_activation", script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    deployed, candidate = (tmp_path / name for name in ("config", "candidate"))
    prior = {"targets": ["192.0.2.10:9100"], "labels": {"vmid": "630", "service": "existing"}}
    original = json.dumps([prior]).encode()
    for root in (deployed, candidate):
        (root / "targets").mkdir(parents=True)
        (root / "rules").mkdir()
    for filename, port in (("node-exporter.json", 9100), ("cadvisor.json", 8085), ("blackbox.json", None)):
        (deployed / "targets" / filename).write_bytes(original)
        rows = []
        if port:
            rows.append({
                "targets": [f"192.0.2.39:{port}"],
                "labels": {"vmid": "639", "service": "infra-auth", "cpu_contract": "lxc_cgroup_v1"},
            })
        (candidate / "targets" / filename).write_text(json.dumps(rows))

    rule = "rules/ct639-inventory.yml"
    (candidate / rule).write_text("groups: []\n")
    timestamp = datetime.now(timezone.utc).isoformat()
    receipt = {
        "attempt": "fixture", "bundle": "fixture", "observed_at_utc": timestamp,
        "result": "PASS", "ct_id": 639, "service": "infra-auth", "cpu_source": "cgroup_v2_textfile",
        "ssh_operator_access": {
            "result": "PASS", "ct_id": 639, "hostname": "infra-auth",
            "direct_public_key": "PASS", "alias_public_key": "PASS",
            "station": "fixture", "ip": "192.0.2.39", "key_fingerprint": "fixture",
            "host_pins_sha256": "fixture", "observed_at_utc": timestamp,
        },
    }
    challenge = "a" * 64
    request = {
        "challenge": challenge,
        "receipt": receipt,
        "targets": {name: module.catalogue_digest(json.loads((candidate / "targets" / name).read_bytes()))
                    for name in module.TARGET_FILES},
        "rule": module.digest((candidate / rule).read_bytes()),
    }
    if failure == "blackbox":
        (candidate / "targets/blackbox.json").write_text(json.dumps([{
            "targets": ["https://changed.invalid"],
            "labels": {"vmid": "639", "service": "infra-auth"},
        }]))
    if failure == "inventory":
        (candidate / rule).write_text("groups: [{name: changed}]\n")
    # Replay an entire previously accepted request into a new receiver.
    monkeypatch.setattr(module.secrets, "token_hex", lambda _: "b" * 64 if failure == "replay" else challenge)
    original_read = Path.read_text

    def read_text(path, *args, **kwargs):
        if path == Path("/etc/hostname"):
            return "infra-prom\n"
        return original_read(path, *args, **kwargs)

    existing = ("node_exporter", "existing", "192.0.2.10:9100")
    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(sys, "argv", [str(script), str(candidate), "-", "--ct", "639", "--docker"])
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(request)))
    monkeypatch.setattr(module, "ROOT", deployed)
    monkeypatch.setattr(module, "accepted", lambda *_: True)
    monkeypatch.setattr(module.activation, "health", Mock(side_effect=[{existing: "up"}, {existing: "down"}]))
    validate = Mock()
    reload_config = Mock()
    monkeypatch.setattr(module.activation, "promtool", validate)
    monkeypatch.setattr(module.activation, "reload", reload_config)

    if failure == "rollback":
        with pytest.raises(AssertionError):
            module.main()
        assert validate.call_count == reload_config.call_count == 2
    else:
        errors = {
            "blackbox": "VERIFICATION_CATALOGUE_MISMATCH: blackbox.json",
            "inventory": "VERIFICATION_INVENTORY_RULE_MISMATCH",
            "replay": "INVALID_PROM_SESSION",
        }
        with pytest.raises(ValueError, match=errors[failure]):
            module.main()
        module.activation.health.assert_not_called()
        validate.assert_not_called()
        reload_config.assert_not_called()
    assert not (deployed / rule).exists()
    assert all(path.read_bytes() == original for path in (deployed / "targets").iterdir())
