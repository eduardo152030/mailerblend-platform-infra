import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class RootSessionHardening(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = Path(self.tmp.name)
        self.repo = base / "repo"
        (self.repo / "scripts").mkdir(parents=True)
        (self.repo / "inventory" / "services").mkdir(parents=True)
        shutil.copy2(ROOT / "scripts/new-lxc-root-session.sh", self.repo / "scripts/new-lxc-root-session.sh")

        service_yml = """service:
  name: example-native
  vmid: 9991
  ip: 192.168.1.199/24
monitoring:
  docker: true
provisioning:
  unprivileged: true
  ssh:
    enabled: true
"""
        (self.repo / "inventory/services/example-native.yml").write_text(service_yml)
        self.bundle = base / "bundle"
        (self.bundle / "terraform").mkdir(parents=True)
        (self.bundle / "manifest.json").write_text(json.dumps({
            "service_key": "example-native",
            "ct_id": 9991,
            "declared": {"service": {"ip": "192.168.1.199/24"}},
            "fixture": False,
        }))
        (self.bundle / "validation.json").write_text('{"result": "PASS"}')
        (self.bundle / "terraform/ssh-bootstrap.auto.tfvars.json").write_text(
            '{"lxc_ssh_bootstrap_configs":{"example-native":"bootstrap.json"}}'
        )
        self.state = base / "state.tfstate"
        self.state.write_text("{}")
        self.vars = base / "vars.tfvars"
        self.vars.write_text("")
        self.ssh_log = base / "ssh.log"
        self.tf_log = base / "tf.log"

        stub_bin = base / "bin"
        stub_bin.mkdir()
        ssh_stub = stub_bin / "ssh"
        ssh_stub.write_text("""#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$SSH_LOG"
count_file="${SSH_LOG}.fpcount"
case "$*" in
  *passwd\\ -S\\ root*)
    n=$(cat "$count_file" 2>/dev/null || echo 0); n=$((n+1)); echo "$n" > "$count_file"
    if [[ "${MOCK_ROOT_MODE:-ok}" == "baseline_fail" ]]; then exit 1; fi
    if [[ "${MOCK_ROOT_MODE:-ok}" == "post_unavailable" && "$n" -gt 1 ]]; then exit 1; fi
    echo "root P 2026-12-09 0 99999 7 -1"
    if [[ -f "${SSH_LOG}.mutated" || ( "${MOCK_ROOT_MODE:-ok}" == "changed" && "$n" -gt 1 ) ]]; then
      echo "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    else
      echo "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    fi
    ;;
  *pvesh*) exit 0 ;;
  *pve-root-ca.pem*) echo "dummy-ca" ;;
  *assemble_ticket*) printf 'PVE:root@pam::dummy-ticket\\ndummy-csrf\\n' ;;
  *) echo "unexpected ssh command: $*" >&2; exit 9 ;;
esac
""")
        ssh_stub.chmod(0o755)

        tf_stub = self.repo / "scripts/terraform-cached"
        tf_stub.write_text("""#!/usr/bin/env bash
printf '%s\\n' "$*" >> "$MOCK_TF_CALLS_LOG"
cmd=$1
if [[ "$cmd" == "plan" ]]; then
  if [[ "${MOCK_TF_FAIL:-}" == "plan" ]]; then echo "Error: 401 Unauthorized" >&2; exit 1; fi
  for arg in "$@"; do [[ "$arg" == -out=* ]] && touch "${arg#-out=}"; done
elif [[ "$cmd" == "show" ]]; then
  cat <<'JSON'
{"variables":{"proxmox_api_token":{"value":null},"proxmox_tls_insecure":{"value":false},"proxmox_username":{"value":"root@pam"},"lxc_ssh_bootstrap_configs":{"value":{"example-native":"bootstrap.json"}}},"resource_changes":[{"address":"proxmox_virtual_environment_container.svc[\\"example-native\\"]","change":{"actions":["create"],"after":{"vm_id":9991,"node_name":"pve","unprivileged":true,"features":[{"keyctl":true,"nesting":true}]}}}]}
JSON
elif [[ "$cmd" == "apply" ]]; then
  if [[ "${MOCK_TF_FAIL:-}" == "apply" ]]; then echo "Error: 403 Forbidden" >&2; exit 1; fi
  if [[ "${MOCK_CHANGE_SHADOW_ON_APPLY:-}" == "1" ]]; then touch "${SSH_LOG}.mutated"; fi
fi
exit 0
""")
        tf_stub.chmod(0o755)
        self.env = {
            **os.environ,
            "PATH": f"{stub_bin}:{os.environ['PATH']}",
            "SSH_LOG": str(self.ssh_log),
            "MOCK_TF_CALLS_LOG": str(self.tf_log),
        }


    def run_script(self):
        return subprocess.run(
            ["bash", str(self.repo / "scripts/new-lxc-root-session.sh"), "--approved-create",
             "example-native", str(self.state), str(self.vars), str(self.bundle)],
            cwd=self.repo, env=self.env, capture_output=True, text=True,
        )

    def test_happy_path_passes_explicit_root_username_and_checks_integrity(self):
        res = self.run_script()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Apply completo", res.stdout)
        overrides = list(self.bundle.glob("root-session.*/auth-override.tfvars.json"))
        self.assertEqual(len(overrides), 1)
        self.assertEqual(json.loads(overrides[0].read_text())["proxmox_username"], "root@pam")
        self.assertEqual(len(self.ssh_log.read_text().splitlines()), 6)
        tf_calls = self.tf_log.read_text().splitlines()
        self.assertEqual([c.split()[0] for c in tf_calls], ["plan", "show", "apply"])

    def test_failed_baseline_aborts_before_ticket_or_plan(self):
        self.env["MOCK_ROOT_MODE"] = "baseline_fail"
        res = self.run_script()
        self.assertEqual(res.returncode, 3)
        self.assertIn("P0 (#362)", res.stderr)
        self.assertFalse(self.tf_log.exists())
        self.assertNotIn("assemble_ticket", self.ssh_log.read_text())

    def test_changed_shadow_after_apply_aborts_without_leaking_hash(self):
        self.env["MOCK_CHANGE_SHADOW_ON_APPLY"] = "1"
        res = self.run_script()
        self.assertEqual(res.returncode, 3)
        self.assertIn("P0 (#362)", res.stderr)
        self.assertNotIn("bbbbbbbb", res.stdout + res.stderr)
        self.assertNotIn("aaaaaaaa", res.stdout + res.stderr)

    def test_unavailable_post_check_aborts_p0(self):
        self.env["MOCK_ROOT_MODE"] = "post_unavailable"
        res = self.run_script()
        self.assertEqual(res.returncode, 3)
        self.assertIn("P0 (#362)", res.stderr)

    def test_plan_401_stops_without_retry_or_account_mutation(self):
        self.env["MOCK_TF_FAIL"] = "plan"
        res = self.run_script()
        self.assertEqual(res.returncode, 1)
        self.assertIn("STOP", res.stderr)
        tf_calls = self.tf_log.read_text().splitlines()
        self.assertEqual([c.split()[0] for c in tf_calls], ["plan"])
        self.assertNotIn("pveum", self.ssh_log.read_text())

    def test_apply_403_stops_without_retry(self):
        self.env["MOCK_TF_FAIL"] = "apply"
        res = self.run_script()
        self.assertEqual(res.returncode, 1)
        self.assertIn("STOP", res.stderr)
        tf_calls = self.tf_log.read_text().splitlines()
        self.assertEqual([c.split()[0] for c in tf_calls], ["plan", "show", "apply"])

    def test_provider_username_defaults_to_null(self):
        self.assertIn("username  = var.proxmox_username", (ROOT / "main.tf").read_text())
        variables = (ROOT / "variables.tf").read_text()
        self.assertIn('variable "proxmox_username"', variables)
        self.assertIn("default     = null", variables)


if __name__ == "__main__":
    unittest.main()
