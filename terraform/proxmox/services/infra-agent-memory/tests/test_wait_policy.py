#!/usr/bin/env python3
"""Synthetic regression suite for the interim deterministic agent wait policy."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
import yaml
from importlib.machinery import SourceFileLoader
from pathlib import Path
from unittest import mock

SVC_DIR = Path(__file__).resolve().parent.parent
BIN_DIR = SVC_DIR / "bin"
wpl = SourceFileLoader("wait_policy_lib", str(BIN_DIR / "wait-policy-lib")).load_module()
CANARY = "sk-canary-PHASE7-DO-NOT-LEAK-9f8e7d6c5b4a"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class WaitPolicyTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._old_umask = os.umask(0o077)
        self.tmp = Path(tempfile.mkdtemp(prefix="wait-test-")).resolve()
        self.tmp.chmod(0o700)
        self.runs_root = self.tmp / "runs"
        self.state_dir = self.tmp / "state"
        self.addCleanup(self._cleanup)

    def _cleanup(self) -> None:
        os.umask(self._old_umask)
        shutil.rmtree(self.tmp, ignore_errors=True)

    def make_run(self, task_id: str = "task-1", pid: int | None = None, ticks: int | None = None,
                 policy: dict | None = None, log_text: str = "") -> tuple[Path, str]:
        policy = policy or wpl.REPO_DEFAULTS
        run_id = f"run-{time.monotonic_ns()}"
        run_dir = self.runs_root / task_id / run_id
        run_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        (run_dir / "policy.json").write_text(json.dumps({
            "policy": policy, "policy_hash": wpl.compute_policy_hash(policy),
            "policy_source": "canonical_repository",
        }))
        (run_dir / "agent.log").write_text(log_text)
        meta = {
            "task_id": task_id, "run_id": run_id, "pid": pid, "proc_start_ticks": ticks,
            "started_epoch": time.time(), "policy_hash": wpl.compute_policy_hash(policy),
        }
        (run_dir / "TASK.json").write_text(json.dumps(meta))
        return run_dir, run_id

    def run_wait(self, task_id: str, run_dir: Path, *extra: str, env: dict | None = None,
                 check_json: bool = True) -> tuple[int, dict | None, str, str]:
        proc = subprocess.run(
            [sys.executable, str(BIN_DIR / "wait-agent"), task_id, "--run-dir", str(run_dir),
             "--state-dir", str(self.state_dir), *extra],
            capture_output=True, text=True, timeout=30, env=env,
        )
        data = None
        if check_json:
            lines = proc.stdout.splitlines()
            self.assertEqual(len(lines), 1, f"expected 1 JSON line, got {proc.stdout!r} stderr={proc.stderr!r}")
            data = json.loads(lines[0])
            self.assertNotIn(CANARY, proc.stdout)
            self.assertNotIn(CANARY, proc.stderr)
        return proc.returncode, data, proc.stdout, proc.stderr


class PolicyResolverTests(WaitPolicyTestCase):
    def test_canonical_policy_validates_and_hashes(self) -> None:
        policy, source, _ = wpl.resolve_policy()
        self.assertEqual(source, "canonical_repository")
        self.assertEqual(policy["status"], "PROPOSED")
        self.assertEqual(len(wpl.compute_policy_hash(policy)), 64)

    def test_invalid_and_oversized_numeric_config_rejected(self) -> None:
        for bad in (0, -5, True, 99999999999999999999, 1.5, "30", None):
            with self.subTest(bad=bad):
                policy = copy.deepcopy(wpl.REPO_DEFAULTS)
                policy["monitor"]["completion_poll_seconds"] = bad
                path = self.tmp / "bad.yaml"
                path.write_text(yaml.safe_dump(policy))
                path.chmod(0o600)
                with self.assertRaises(wpl.PolicyError):
                    wpl.resolve_policy(path, state_dir=self.state_dir)

    def test_unknown_keys_and_invalid_regex_rejected(self) -> None:
        policy = copy.deepcopy(wpl.REPO_DEFAULTS)
        policy["unknown_feature"] = True
        with self.assertRaises(wpl.PolicyError):
            wpl.validate_policy(policy)
        policy["monitor"]["action_pattern"] = "[unclosed"
        with self.assertRaises(wpl.PolicyError):
            wpl.validate_policy(policy)

    def test_no_unauthorized_commercial_fallback_or_termination(self) -> None:
        for flag in ("allow_commercial_fallback", "allow_process_termination"):
            policy = copy.deepcopy(wpl.REPO_DEFAULTS)
            policy["escalation"][flag] = True
            with self.assertRaises(wpl.PolicyError):
                wpl.validate_policy(policy)

    def test_missing_config_uses_defaults_and_approved_uses_lkg(self) -> None:
        missing = self.tmp / "absent.yaml"
        defaults, source, _ = wpl.resolve_policy(missing, state_dir=self.state_dir)
        self.assertEqual(source, "defaults")
        approved = copy.deepcopy(wpl.REPO_DEFAULTS)
        approved.update({"status": "APPROVED", "policy_version": "1.0.0-approved"})
        approved_path = self.tmp / "approved.yaml"
        approved_path.write_text(yaml.safe_dump(approved))
        approved_path.chmod(0o600)
        _, source, _ = wpl.resolve_policy(approved_path, state_dir=self.state_dir)
        self.assertEqual(source, "canonical_repository")
        approved_path.unlink()
        lkg, source, _ = wpl.resolve_policy(missing, state_dir=self.state_dir)
        self.assertEqual(source, "last_known_good")
        self.assertEqual(lkg["policy_version"], "1.0.0-approved")

    def test_tampered_lkg_and_malformed_canonical_fail_safely(self) -> None:
        wpl.save_lkg(self.state_dir, wpl.REPO_DEFAULTS)
        lkg_file = self.state_dir / "wait-policy.last-good.json"
        snap = json.loads(lkg_file.read_text())
        snap["policy"]["monitor"]["blocking_wait_seconds"] = 999
        lkg_file.write_text(json.dumps(snap))
        policy, source, _ = wpl.resolve_policy(self.tmp / "absent.yaml", state_dir=self.state_dir)
        self.assertEqual(source, "defaults")
        bad_yaml = self.tmp / "bad.yaml"
        bad_yaml.write_text("monitor: [unclosed\n")
        bad_yaml.chmod(0o600)
        with self.assertRaises(wpl.PolicyError):
            wpl.resolve_policy(bad_yaml, state_dir=self.state_dir)


class MonitorContractTests(WaitPolicyTestCase):
    def test_exit_zero_and_nonzero_preserve_exit_code_without_success_claim(self) -> None:
        for code in (0, 1, 42):
            run_dir, run_id = self.make_run(f"exit-{code}")
            (run_dir / f"{run_id}.exit").write_text(f"{code}\n")
            rc, data, _, _ = self.run_wait(f"exit-{code}", run_dir)
            self.assertEqual(rc, 0)
            self.assertEqual(data["state"], "EXITED")
            self.assertEqual(data["agent_exit_code"], code)
            self.assertEqual(data["task_outcome"], "NONE")

    def test_invalid_exit_code_formats(self) -> None:
        for idx, bad in enumerate(("", "   ", "12a", "abc", "999999999999999", "1\n2", "-999")):
            run_dir, run_id = self.make_run(f"bad-exit-{idx}")
            (run_dir / f"{run_id}.exit").write_text(bad)
            rc, data, _, _ = self.run_wait(f"bad-exit-{idx}", run_dir)
            self.assertEqual(rc, 6)
            self.assertEqual(data["state"], "INVALID_EXIT")

    def test_stale_exit_status_rejected(self) -> None:
        run_dir, run_id = self.make_run("stale-exit")
        meta = json.loads((run_dir / "TASK.json").read_text())
        exit_file = run_dir / f"{run_id}.exit"
        exit_file.write_text("0\n")
        old = meta["started_epoch"] - 3600
        os.utime(exit_file, (old, old))
        rc, data, _, _ = self.run_wait("stale-exit", run_dir)
        self.assertEqual(rc, 6)
        self.assertEqual(data["reason_code"], "STALE_EXIT_FILE")

    def test_distinct_runs_sharing_task_id(self) -> None:
        r1, id1 = self.make_run("shared-task", log_text="$ echo one\n" * 5)
        r2, id2 = self.make_run("shared-task", log_text="$ echo two\n")
        (r1 / f"{id1}.exit").write_text("1\n")
        (r2 / f"{id2}.exit").write_text("0\n")
        rc1, d1, _, _ = self.run_wait("shared-task", r1)
        rc2, d2, _, _ = self.run_wait("shared-task", r2)
        self.assertEqual((rc1, d1["agent_exit_code"]), (0, 1))
        self.assertEqual((rc2, d2["agent_exit_code"]), (0, 0))
        self.assertNotEqual(d1["run_id"], d2["run_id"])

    def test_missing_telemetry_is_monitor_error_not_idle(self) -> None:
        run_dir, _ = self.make_run("no-log")
        (run_dir / "agent.log").unlink()
        rc, data, _, _ = self.run_wait("no-log", run_dir, "2", "1")
        self.assertEqual(rc, 7)
        self.assertEqual(data["state"], "MONITOR_ERROR")
        self.assertEqual(data["telemetry_status"], "UNAVAILABLE")
        self.assertNotEqual(data["state"], "IDLE")

    def test_path_traversal_and_unsafe_env_overrides_rejected(self) -> None:
        run_dir, _ = self.make_run("safe-task")
        (run_dir / "agent.log").write_text(CANARY)
        rc, data, out, err = self.run_wait("../escape", run_dir)
        self.assertEqual(rc, 2)
        env = dict(os.environ, MCA_LOG="/etc/passwd")
        rc, data, out, err = self.run_wait("safe-task", run_dir, env=env)
        self.assertEqual(rc, 2)
        self.assertNotIn(CANARY, out + err)

    def test_symlink_escape_and_unsafe_permissions_rejected(self) -> None:
        outside = self.tmp / "outside"
        outside.mkdir(mode=0o700)
        (outside / "secret.log").write_text(CANARY)
        run_dir, run_id = self.make_run("symlink-task")
        (run_dir / "agent.log").unlink()
        (run_dir / "agent.log").symlink_to(outside / "secret.log")
        rc, data, out, err = self.run_wait("symlink-task", run_dir)
        self.assertIn(rc, (2, 7))
        self.assertNotIn(CANARY, out + err)
        (run_dir / "agent.log").unlink()
        (run_dir / "agent.log").write_text("ok")
        run_dir.chmod(0o755)
        rc, _, _, _ = self.run_wait("symlink-task", run_dir)
        self.assertEqual(rc, 2)
        run_dir.chmod(0o700)
        link_parent = self.tmp / "linked"
        link_parent.symlink_to(self.runs_root / "symlink-task")
        rc, _, _, _ = self.run_wait("symlink-task", link_parent / run_id)
        self.assertEqual(rc, 2)

    def test_bounded_log_reads_and_no_artifact_mutation(self) -> None:
        big = ("normal output line\n" * 40000) + "$ " + CANARY + "\n" + "$ echo hi\n" * 4
        run_dir, run_id = self.make_run("big-log", log_text=big)
        (run_dir / f"{run_id}.exit").write_text("0\n")
        log_path = run_dir / "agent.log"
        before = (sha256_file(log_path), log_path.stat().st_mtime_ns)
        rc, data, out, err = self.run_wait("big-log", run_dir)
        after = (sha256_file(log_path), log_path.stat().st_mtime_ns)
        self.assertEqual(rc, 0)
        self.assertEqual(before, after)
        self.assertNotIn(CANARY, out + err)
        self.assertGreaterEqual(data["observations"]["repeats"], 4)



class ProcessAndLatencyTests(WaitPolicyTestCase):
    def launch_synthetic(self, task_id: str, command: str) -> tuple[Path, str, dict]:
        proc = subprocess.run(
            [str(BIN_DIR / "launch-mca-run.sh"), "--task-id", task_id,
             "--runs-root", str(self.runs_root), "--dry-run-command", command],
            capture_output=True, text=True, timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        info = json.loads(proc.stdout)
        return Path(info["run_dir"]), info["run_id"], info

    def test_short_medium_long_executions_complete_within_latency_target(self) -> None:
        for label, duration in (("short", 0.2), ("medium", 6.0), ("long", 12.0)):
            with self.subTest(execution=label):
                run_dir, run_id, info = self.launch_synthetic(
                    f"exec-{label}", f"sleep {duration}; echo finished"
                )
                rc, data, _, _ = self.run_wait(f"exec-{label}", run_dir)
                self.assertEqual(rc, 0)
                self.assertEqual(data["state"], "EXITED")
                self.assertEqual(data["agent_exit_code"], 0)
                self.assertGreaterEqual(data["elapsed_seconds"], duration - 0.5)
                latency = data["observations"]["completion_detection_latency_ms"]
                self.assertIsNotNone(latency)
                self.assertLessEqual(latency, 5000, "detection latency target is <= 5s")
                self.assertLess(latency, 1000, "pidfd event-driven detection should be <1s")
                self.assertLessEqual(data["elapsed_seconds"], duration + 2.0)

    def test_slow_but_active_and_silent_generation_do_not_false_fail(self) -> None:
        policy = copy.deepcopy(wpl.REPO_DEFAULTS)
        policy["monitor"].update({
            "completion_poll_seconds": 1, "diagnostic_interval_seconds": 1,
            "blocking_wait_seconds": 10, "idle_threshold_seconds": 2,
        })
        run_dir, run_id = self.make_run("active-run", policy=policy)
        # Simulate active log writes over 3.5s then exit 0.
        script = f'for i in 1 2 3 4 5 6 7; do echo "step $i"; sleep 0.5; done; echo 0 > "{run_id}.exit"'
        with (run_dir / "agent.log").open("a") as log_fh:
            child = subprocess.Popen(["bash", "-c", script], cwd=run_dir, stdout=log_fh)
        meta = json.loads((run_dir / "TASK.json").read_text())
        meta["pid"] = child.pid
        (run_dir / "TASK.json").write_text(json.dumps(meta))
        rc, data, _, _ = self.run_wait("active-run", run_dir)
        self.assertEqual((rc, data["state"]), (0, "EXITED"))
        self.assertGreaterEqual(data["observations"]["diagnostic_checks"], 2)

        # Silent generation: no output for 3s with idle=2s and escalate_on_idle=false -> keeps waiting.
        run_dir2, run_id2 = self.make_run("silent-run", policy=policy)
        script2 = f'sleep 3; echo 0 > "{run_id2}.exit"'
        child2 = subprocess.Popen(["bash", "-c", script2], cwd=run_dir2)
        meta2 = json.loads((run_dir2 / "TASK.json").read_text())
        meta2["pid"] = child2.pid
        (run_dir2 / "TASK.json").write_text(json.dumps(meta2))
        rc, data, _, _ = self.run_wait("silent-run", run_dir2)
        self.assertEqual((rc, data["state"]), (0, "EXITED"))
        self.assertGreaterEqual(data["observations"]["idle_seconds"], 2.0)

    def test_legitimate_repetition_observed_without_escalation(self) -> None:
        policy = copy.deepcopy(wpl.REPO_DEFAULTS)
        policy["monitor"].update({"completion_poll_seconds": 1, "diagnostic_interval_seconds": 1})
        run_dir, run_id = self.make_run(
            "repeat-ok", policy=policy, log_text=("$ git status\n" * 5) + CANARY
        )
        child = subprocess.Popen(["bash", "-c", f'sleep 2.5; echo 0 > "{run_id}.exit"'], cwd=run_dir)
        meta = json.loads((run_dir / "TASK.json").read_text())
        meta["pid"] = child.pid
        (run_dir / "TASK.json").write_text(json.dumps(meta))
        rc, data, out, err = self.run_wait("repeat-ok", run_dir)
        self.assertEqual((rc, data["state"]), (0, "EXITED"))
        self.assertGreaterEqual(data["observations"]["repeats"], 4)
        child.wait(timeout=5)

    def test_explicit_idle_and_repetition_escalation_codes(self) -> None:
        policy = copy.deepcopy(wpl.REPO_DEFAULTS)
        policy["monitor"].update({"completion_poll_seconds": 1, "diagnostic_interval_seconds": 1})
        policy["escalation"]["escalate_on_repetition"] = True
        run_dir, run_id = self.make_run("loop-obs", policy=policy, log_text="$ make test\n" * 4)
        rc, data, out, err = self.run_wait("loop-obs", run_dir)
        self.assertEqual((rc, data["state"]), (3, "REPETITION_OBSERVED"))
        self.assertNotIn("make test", out + err)

        policy["escalation"]["escalate_on_repetition"] = False
        policy["escalation"]["escalate_on_idle"] = True
        policy["monitor"]["idle_threshold_seconds"] = 2
        run_dir2, run_id2 = self.make_run("idle-obs", policy=policy)
        rc, data, _, _ = self.run_wait("idle-obs", run_dir2, "5", "2")
        self.assertEqual((rc, data["state"]), (4, "IDLE"))


    def test_monitor_timeout_and_interrupt_never_kill_or_duplicate_agent(self) -> None:
        run_dir, run_id = self.make_run("timeout-run")
        marker = run_dir / "child.pid"
        child = subprocess.Popen(["bash", "-c", f"echo $$ > '{marker}'; sleep 8"], cwd=run_dir)
        meta = json.loads((run_dir / "TASK.json").read_text())
        meta["pid"] = child.pid
        (run_dir / "TASK.json").write_text(json.dumps(meta))

        # 1) Budget exhaustion returns STILL_RUNNING (5) without terminating the child.
        rc, data, _, _ = self.run_wait("timeout-run", run_dir, "1")
        self.assertEqual((rc, data["state"]), (5, "STILL_RUNNING"))
        self.assertEqual(child.poll(), None)

        # 2) SIGTERM to the monitor returns STILL_RUNNING (5) without killing or duplicating the child.
        monitor = subprocess.Popen(
            [sys.executable, str(BIN_DIR / "wait-agent"), "timeout-run",
             "--run-dir", str(run_dir), "--state-dir", str(self.state_dir), "5"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        time.sleep(0.3)
        monitor.send_signal(signal.SIGTERM)
        out, err = monitor.communicate(timeout=5)
        self.assertEqual(monitor.returncode, 5)
        self.assertEqual(json.loads(out)["reason_code"], "MONITOR_INTERRUPTED")
        self.assertEqual(child.poll(), None)
        self.assertEqual(len(list(run_dir.parent.iterdir())), 1, "no duplicate execution")
        child.terminate()
        child.wait(timeout=5)

    def test_wall_clock_changes_do_not_affect_monotonic_wait(self) -> None:
        wait_mod = SourceFileLoader("wait_agent_mod", str(BIN_DIR / "wait-agent")).load_module()
        run_dir, run_id = self.make_run("clock-run")
        (run_dir / f"{run_id}.exit").write_text("0\n")
        real_time = time.time
        fake_now = [real_time() + 86400]
        with mock.patch.object(wait_mod.time, "time", side_effect=lambda: fake_now[0]):
            rc = wait_mod.main(["clock-run", "--run-dir", str(run_dir), "--state-dir", str(self.state_dir)])
            self.assertEqual(rc, 0)
            fake_now[0] -= 7200
            rc = wait_mod.main(["clock-run", "--run-dir", str(run_dir), "--state-dir", str(self.state_dir)])
            self.assertEqual(rc, 0)

    def test_frozen_policy_snapshot_stability_and_mismatch_rejected(self) -> None:
        custom = copy.deepcopy(wpl.REPO_DEFAULTS)
        custom["monitor"]["blocking_wait_seconds"] = 45
        run_dir, run_id = self.make_run("frozen-run", policy=custom)
        (run_dir / "agent.log").write_text("working\n")
        child = subprocess.Popen(["bash", "-c", f'sleep 1; echo 0 > "{run_id}.exit"'], cwd=run_dir)
        meta = json.loads((run_dir / "TASK.json").read_text())
        meta["pid"] = child.pid
        (run_dir / "TASK.json").write_text(json.dumps(meta))
        rc, data, _, _ = self.run_wait("frozen-run", run_dir, "--policy", str(self.tmp / "missing.yaml"))
        self.assertEqual(rc, 0, "frozen 45s snapshot allows normal completion")
        self.assertEqual(data["policy_version"], custom["policy_version"])

        snap = json.loads((run_dir / "policy.json").read_text())
        snap["policy"]["monitor"]["blocking_wait_seconds"] = 999
        (run_dir / "policy.json").write_text(json.dumps(snap))
        rc, data, _, _ = self.run_wait("frozen-run", run_dir)
        self.assertEqual((rc, data["state"]), (2, "USAGE"))
        self.assertEqual(data["reason_code"], "POLICY_HASH_MISMATCH")
        child.wait(timeout=5)

    def test_memory_report_never_blocks_or_fabricates_tokens(self) -> None:
        run_dir, run_id = self.make_run("mem-run")
        (run_dir / f"{run_id}.exit").write_text("0\n")
        result_file = run_dir / "result.json"
        meta = json.loads((run_dir / "TASK.json").read_text())
        result_file.write_text(json.dumps({
            "state": "EXITED", "agent_exit_code": 0, "run_id": run_id,
            "policy_version": "1.0.0-interim", "policy_hash": meta["policy_hash"], "elapsed_seconds": 1.0,
            "observations": {"monitor_checks": 2},
        }))
        env = dict(os.environ, AI_MEMORY_WORKSPACE="ws", AI_MEMORY_PROJECT="proj",
                   AI_MEMORY_SPOOL_DIR=str(self.tmp / "spool"))
        bad_url = subprocess.run(
            [sys.executable, str(BIN_DIR / "wait-memory-report"), "--run-dir", str(run_dir),
             "--result-file", str(result_file), "--server", "https://127.0.0.1:1"],
            capture_output=True, text=True, timeout=10, env=env,
        )
        self.assertEqual(bad_url.returncode, 2)
        mod = SourceFileLoader("wait_mem_down", str(BIN_DIR / "wait-memory-report")).load_module()
        with mock.patch.dict(os.environ, {"AI_MEMORY_WORKSPACE": "ws", "AI_MEMORY_PROJECT": "proj"}), \
             mock.patch.object(mod.memory, "load_token", return_value="aim_test"), \
             mock.patch.object(mod.adapter, "emit_event", side_effect=mod.memory.MemoryClientError("simulated timeout")):
            rc = mod.main(["--run-dir", str(run_dir), "--result-file", str(result_file)])
        self.assertEqual(rc, 0)


class ReviewFindingsRegressionTests(WaitPolicyTestCase):
    def test_unreadable_files_emit_one_json_without_traceback(self) -> None:
        for target in ("TASK.json", "policy.json", "exit"):
            run_dir, run_id = self.make_run(f"perm-{target}")
            (run_dir / f"{run_id}.exit").write_text("0\n")
            path = run_dir / (f"{run_id}.exit" if target == "exit" else target)
            path.chmod(0o200)
            proc = subprocess.run(
                [sys.executable, str(BIN_DIR / "wait-agent"), f"perm-{target}",
                 "--run-dir", str(run_dir), "--state-dir", str(self.state_dir)],
                capture_output=True, text=True, timeout=10,
            )
            self.assertIn(proc.returncode, (2, 7), proc.stderr)
            self.assertEqual(len(proc.stdout.splitlines()), 1, proc.stdout)
            self.assertNotIn("Traceback", proc.stderr)
            self.assertIn("policy_status", json.loads(proc.stdout))

    def test_launcher_allows_0755_ancestors_and_validates_args_before_mkdir(self) -> None:
        parent = self.tmp / "shared-0755"
        parent.mkdir(mode=0o755)
        parent.chmod(0o755)
        runs = parent / "runs"
        proc = subprocess.run(
            [str(BIN_DIR / "launch-mca-run.sh"), "--task-id", "ok-0755",
             "--runs-root", str(runs), "--dry-run-command", "exit 0"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        missing = subprocess.run(
            [str(BIN_DIR / "launch-mca-run.sh"), "--task-id", "no-cmd",
             "--runs-root", str(parent / "unused-runs")],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(missing.returncode, 2)
        self.assertFalse((parent / "unused-runs").exists())

    def test_lkg_never_leaks_project_overrides(self) -> None:
        base = copy.deepcopy(wpl.REPO_DEFAULTS)
        base["status"] = "APPROVED"
        base["overrides"] = [{
            "match": {"project": "alpha"}, "set": {"blocking_wait_seconds": 120},
            "audit_reason": "alpha only",
        }]
        path = self.tmp / "approved.yaml"
        path.write_text(yaml.safe_dump(base))
        path.chmod(0o600)
        p_alpha, _, _ = wpl.resolve_policy(path, state_dir=self.state_dir, agent="mca", project="alpha")
        self.assertEqual(p_alpha["monitor"]["blocking_wait_seconds"], 120)
        path.unlink()
        p_beta, src, _ = wpl.resolve_policy(self.tmp / "absent.yaml", state_dir=self.state_dir, agent="mca", project="beta")
        self.assertEqual(src, "last_known_good")
        self.assertEqual(p_beta["monitor"]["blocking_wait_seconds"], 2700)

    def test_pid_reuse_not_attached_and_exit_status_missing(self) -> None:
        run_dir, run_id = self.make_run("pid-reuse")
        (run_dir / "agent.log").write_text("alive\n")
        unrelated = subprocess.Popen(["sleep", "5"])
        meta = json.loads((run_dir / "TASK.json").read_text())
        meta.update({"pid": unrelated.pid, "proc_start_ticks": 1})
        (run_dir / "TASK.json").write_text(json.dumps(meta))
        rc, data, _, _ = self.run_wait("pid-reuse", run_dir, "4")
        self.assertEqual((rc, data["reason_code"]), (7, "EXIT_STATUS_MISSING"))
        self.assertIsNone(unrelated.poll())
        unrelated.terminate()
        unrelated.wait(timeout=5)

        run_dir2, _ = self.make_run("no-exit-file")
        child = subprocess.Popen(["sleep", "0.2"])
        meta2 = json.loads((run_dir2 / "TASK.json").read_text())
        meta2["pid"] = child.pid
        (run_dir2 / "TASK.json").write_text(json.dumps(meta2))
        rc2, data2, _, _ = self.run_wait("no-exit-file", run_dir2, "4")
        self.assertEqual((rc2, data2["reason_code"]), (7, "EXIT_STATUS_MISSING"))
        child.wait(timeout=5)

    def test_memory_report_happy_path_mocked(self) -> None:
        mod = SourceFileLoader("wait_mem_report", str(BIN_DIR / "wait-memory-report")).load_module()
        run_dir, run_id = self.make_run("mem-happy")
        meta = json.loads((run_dir / "TASK.json").read_text())
        rf = run_dir / "result.json"
        rf.write_text(json.dumps({
            "state": "EXITED", "agent_exit_code": 0, "run_id": run_id,
            "policy_hash": meta["policy_hash"], "policy_version": "1.0.0-interim",
            "elapsed_seconds": 1.2, "observations": {},
        }))
        with mock.patch.object(mod.adapter, "emit_event") as emit_mock, \
             mock.patch.object(mod.adapter, "tool_record_context_usage") as usage_mock, \
             mock.patch.object(mod.memory, "load_token", return_value="aim_test"), \
             mock.patch.object(mod.memory, "is_approved_url", return_value=True):
            rc = mod.main(["--run-dir", str(run_dir), "--result-file", str(rf),
                           "--workspace", "ws", "--project", "proj"])
        self.assertEqual(rc, 0)
        usage_mock.assert_not_called()
        args, kwargs = emit_mock.call_args
        self.assertEqual(args[3], "agent.wait.completed")
        self.assertEqual(kwargs["outcome"], "unknown")
        self.assertEqual(kwargs["payload"]["process_exit_zero"], True)
        self.assertEqual(len(kwargs["event_id"]), 36)


class TargetedAcceptanceTests(WaitPolicyTestCase):
    def test_background_mode_budget_and_overrides_recorded(self) -> None:
        policy = copy.deepcopy(wpl.REPO_DEFAULTS)
        run_dir, run_id = self.make_run("bg-budget", policy=policy, log_text="working\n")
        child = subprocess.Popen(["bash", "-c", f'sleep 2.5; echo 0 > "{run_id}.exit"'], cwd=run_dir)
        meta = json.loads((run_dir / "TASK.json").read_text())
        meta["pid"] = child.pid
        (run_dir / "TASK.json").write_text(json.dumps(meta))
        rc_fg, d_fg, _, _ = self.run_wait("bg-budget", run_dir, "1", "--runtime", "kimi-code-cli")
        self.assertEqual(rc_fg, 5)
        self.assertEqual(d_fg["process_state"], "RUNNING")
        self.assertEqual(d_fg["task_outcome"], "NONE")
        self.assertEqual(d_fg["effective_policy"]["wait_budget_seconds"], 1)
        child.wait(timeout=5)

        r2, id2 = self.make_run("fg-cap", policy=policy)
        c2 = subprocess.Popen(["bash", "-c", f'sleep 1.5; echo 0 > "{id2}.exit"'], cwd=r2)
        m2 = json.loads((r2 / "TASK.json").read_text())
        m2["pid"] = c2.pid
        (r2 / "TASK.json").write_text(json.dumps(m2))
        rc_c, d_c, _, _ = self.run_wait("fg-cap", r2, "--runtime", "kimi-code-cli")
        self.assertEqual(rc_c, 0)
        self.assertEqual(d_c["effective_policy"]["wait_budget_seconds"], 295)
        self.assertEqual(d_c["cli_overrides"][0]["source"], "runtime_cap:kimi-code-cli")

        rc_bg, d_bg, _, _ = self.run_wait("fg-cap", r2, "--runtime", "kimi-code-cli", "--background")
        self.assertEqual(rc_bg, 0)
        self.assertEqual(d_bg["effective_policy"]["wait_budget_seconds"], 2700)
        self.assertEqual(d_bg["effective_policy"]["wait_mode"], "background")
        self.assertEqual(d_bg["cli_overrides"], [])
        self.assertNotEqual(d_bg["activity_assessment"], "ACTIVE")
        c2.wait(timeout=5)

    def test_activity_unknown_without_evidence_and_active_with_writes(self) -> None:
        policy = copy.deepcopy(wpl.REPO_DEFAULTS)
        policy["monitor"].update({"completion_poll_seconds": 1, "diagnostic_interval_seconds": 1})
        r1, id1 = self.make_run("act-static", policy=policy, log_text="unchanged\n")
        (r1 / f"{id1}.exit").write_text("0\n")
        _, d1, _, _ = self.run_wait("act-static", r1)
        self.assertEqual(d1["activity_assessment"], "UNKNOWN")

        r2, id2 = self.make_run("act-live", policy=policy, log_text="start\n")
        script = f'sleep 0.3; echo progress >> "{r2}/agent.log"; sleep 1.2; echo 0 > "{id2}.exit"'
        child = subprocess.Popen(["bash", "-c", script], cwd=r2)
        meta = json.loads((r2 / "TASK.json").read_text())
        meta["pid"] = child.pid
        (r2 / "TASK.json").write_text(json.dumps(meta))
        rc2, d2, _, _ = self.run_wait("act-live", r2)
        self.assertEqual(rc2, 0)
        self.assertEqual(d2["activity_assessment"], "ACTIVE")
        child.wait(timeout=5)

    def test_interim_still_running_never_blocks_terminal_summary(self) -> None:
        mod = SourceFileLoader("wait_mem_lifecycle", str(BIN_DIR / "wait-memory-report")).load_module()
        run_dir, run_id = self.make_run("lifecycle")
        meta = json.loads((run_dir / "TASK.json").read_text())
        meta.update({"workspace": "mailerblend", "project": "platform-infra",
                     "executor_agent": "mca", "supervisor_agent": "kimi"})
        (run_dir / "TASK.json").write_text(json.dumps(meta))
        rf = run_dir / "result.json"
        with mock.patch.object(mod.adapter, "emit_event") as emit_mock, \
             mock.patch.object(mod.memory, "load_token", return_value="aim_test"), \
             mock.patch.object(mod.memory, "is_approved_url", return_value=True):
            rf.write_text(json.dumps({
                "state": "STILL_RUNNING", "agent_exit_code": None, "run_id": run_id,
                "policy_hash": meta["policy_hash"], "elapsed_seconds": 295.0, "observations": {},
            }))
            rc1 = mod.main(["--run-dir", str(run_dir), "--result-file", str(rf),
                            "--project", "wrong-project"])
            self.assertEqual(rc1, 2)
            rc1 = mod.main(["--run-dir", str(run_dir), "--result-file", str(rf),
                            "--workspace", "mailerblend", "--project", "platform-infra"])
            self.assertEqual(rc1, 0)
            interim_id = emit_mock.call_args.kwargs["event_id"]
            rf.write_text(json.dumps({
                "state": "EXITED", "agent_exit_code": 0, "run_id": run_id,
                "policy_hash": meta["policy_hash"], "elapsed_seconds": 310.0, "observations": {},
            }))
            rc2 = mod.main(["--run-dir", str(run_dir), "--result-file", str(rf),
                            "--workspace", "mailerblend", "--project", "platform-infra"])
            terminal_id = emit_mock.call_args.kwargs["event_id"]
            mod.main(["--run-dir", str(run_dir), "--result-file", str(rf),
                      "--workspace", "mailerblend", "--project", "platform-infra"])
            retry_id = emit_mock.call_args.kwargs["event_id"]
        self.assertEqual((rc1, rc2), (0, 0))
        self.assertNotEqual(interim_id, terminal_id)
        self.assertEqual(terminal_id, retry_id)
        payload = emit_mock.call_args.kwargs["payload"]
        self.assertEqual(payload["lifecycle_phase"], "terminal")
        self.assertEqual(payload["executor_agent"], "mca")
        self.assertEqual(payload["supervisor_agent"], "kimi")
        self.assertEqual(payload["reporting_agent"], "mca")
        self.assertEqual((payload["workspace_id"], payload["project_id"]), ("mailerblend", "platform-infra"))

    def test_nonnegative_counters_and_bounded_result_schema(self) -> None:
        run_dir, run_id = self.make_run("counters")
        meta = json.loads((run_dir / "TASK.json").read_text())
        rf = run_dir / "result.json"
        rf.write_text(json.dumps({
            "state": "EXITED", "agent_exit_code": 0, "run_id": run_id,
            "policy_hash": meta["policy_hash"], "elapsed_seconds": 1.0, "observations": {},
        }))
        base = [sys.executable, str(BIN_DIR / "wait-memory-report"),
                "--run-dir", str(run_dir), "--result-file", str(rf),
                "--workspace", "ws", "--project", "proj"]
        neg = subprocess.run(base + ["--supervisor-calls", "-1"], capture_output=True, text=True)
        self.assertEqual(neg.returncode, 2)
        rf.write_text("[1]")
        arr = subprocess.run(base, capture_output=True, text=True)
        self.assertEqual(arr.returncode, 2)
        self.assertNotIn("Traceback", arr.stderr)
        rf.write_text(json.dumps({"state": "EXITED", "run_id": run_id,
                                  "policy_hash": meta["policy_hash"],
                                  "elapsed_seconds": 1.0, "pad": "x" * 70000}))
        big = subprocess.run(base, capture_output=True, text=True)
        self.assertEqual(big.returncode, 2)
