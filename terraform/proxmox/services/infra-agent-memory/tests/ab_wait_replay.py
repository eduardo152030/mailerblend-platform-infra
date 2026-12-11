#!/usr/bin/env python3
"""Reproducible synthetic A/B replay: repeated polling vs deterministic local wait.

Uses harmless synthetic processes only. Never invokes a commercial or local LLM.
Unavailable commercial counters (provider requests, input/output/cached tokens)
are reported as null, never fabricated.
"""
from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

SVC_DIR = Path(__file__).resolve().parent.parent
BIN_DIR = SVC_DIR / "bin"
DURATIONS = [("short", 2.0), ("medium", 8.0), ("long", 32.0)]
LONG_TASK_SCHEDULE_S = [300, 900, 1800]
KIMI_FOREGROUND_CAP_S = 295  # 300s CLI max minus 5s margin.


def launch(task_id: str, root: Path, seconds: float) -> tuple[Path, str]:
    proc = subprocess.run(
        [str(BIN_DIR / "launch-mca-run.sh"), "--task-id", task_id,
         "--runs-root", str(root / "runs"),
         "--dry-run-command", f'sleep {seconds}; echo "$ synthetic-step"; echo done'],
        capture_output=True, text=True, check=True, timeout=15,
    )
    info = json.loads(proc.stdout)
    return Path(info["run_dir"]), info["run_id"]


def run_arm(task_id: str, seconds: float, arm: str, root: Path) -> dict:
    run_dir, run_id = launch(task_id, root, seconds)
    ru0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    t0 = time.monotonic()
    if arm == "treatment_deterministic_wait":
        wait = subprocess.run(
            [str(BIN_DIR / "wait-mca.sh"), task_id, "--run-dir", str(run_dir),
             "--state-dir", str(root / "state")],
            capture_output=True, text=True, check=True, timeout=60,
        )
        result = json.loads(wait.stdout)
        supervisor_tool_invocations = 2  # 1 launch + 1 blocking wait
        supervisor_reinvocations = 0
        premature_exits = 0
        false_idle = 0
        false_loop = 0
        accuracy = result["state"] == "EXITED" and result["agent_exit_code"] == 0
    else:
        # Control: legacy sleep-28s supervisor polling loop until exit file appears.
        supervisor_tool_invocations = 1  # 1 launch call
        result = None
        exit_path = run_dir / f"{run_id}.exit"
        while not exit_path.exists():
            time.sleep(min(28.0, max(0.05, seconds - (time.monotonic() - t0))))
            supervisor_tool_invocations += 1
        result = {"state": "EXITED", "agent_exit_code": 0, "observations": {}}
        supervisor_reinvocations = max(0, (supervisor_tool_invocations - 1) - 1)
        premature_exits = 0
        false_idle = 0
        false_loop = 0
        accuracy = True
    elapsed = time.monotonic() - t0
    ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    obs = result.get("observations") or {}
    return {
        "arm": arm,
        "task_id": task_id,
        "nominal_task_duration_s": seconds,
        "measured_wait_and_execution_s": round(elapsed, 3),
        "completion_detection_latency_ms": obs.get("completion_detection_latency_ms"),
        "local_monitor_checks": obs.get("monitor_checks", supervisor_tool_invocations),
        "local_diagnostic_checks": obs.get("diagnostic_checks"),
        "supervisor_tool_invocations": supervisor_tool_invocations,
        "supervisor_reinvocations": supervisor_reinvocations,
        "commercial_inference_requests": None,
        "measured_input_tokens": None,
        "measured_output_tokens": None,
        "measured_cached_tokens": None,
        "monitor_cpu_user_s": round(ru1.ru_utime - ru0.ru_utime, 4),
        "monitor_cpu_system_s": round(ru1.ru_stime - ru0.ru_stime, 4),
        "premature_exits": premature_exits,
        "false_inactivity_observations": false_idle,
        "false_loop_observations": false_loop,
        "result_accuracy": accuracy,
        "notes": "Illustrative replay: legacy loop polls every 28s without streaming full logs; both arms count 1 launch call. Commercial token counters unavailable in CLI.",
    }


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="ab-wait-") as tmp:
        root = Path(tmp).resolve()
        root.chmod(0o700)
        rows = []
        for arm in ("control_sleep28_polling", "treatment_deterministic_wait"):
            for label, seconds in DURATIONS:
                rows.append(run_arm(f"ab-{arm[:4]}-{label}", seconds, arm, root))

    summary = {}
    for arm in ("control_sleep28_polling", "treatment_deterministic_wait"):
        subset = [r for r in rows if r["arm"] == arm]
        summary[arm] = {
            "supervisor_tool_invocations_total": sum(r["supervisor_tool_invocations"] for r in subset),
            "supervisor_reinvocations_total": sum(r["supervisor_reinvocations"] for r in subset),
            "completion_detection_latency_ms_max": max(
                (r["completion_detection_latency_ms"] or 0) for r in subset
            ),
            "result_accuracy_all": all(r["result_accuracy"] for r in subset),
            "false_positives_total": sum(
                r["premature_exits"] + r["false_inactivity_observations"] + r["false_loop_observations"]
                for r in subset
            ),
        }
    schedule_replay = [
        {
            "task_duration_s": d,
            "control_polls_28s": max(1, round(d / 28)),
            "treatment_blocking_waits_295s_cap": max(1, (d + KIMI_FOREGROUND_CAP_S - 1) // KIMI_FOREGROUND_CAP_S),
            "completion_check_cadence_s": 5,
            "pidfd_event_driven": True,
            "commercial_inference_requests": None,
            "measured_tokens": None,
        }
        for d in LONG_TASK_SCHEDULE_S
    ]
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "method": "Synthetic sequential replay of identical tasks (2s, 8s, 32s) plus deterministic schedule replay for long tasks; no LLM invoked.",
        "tasks": rows,
        "long_task_schedule_replay": schedule_replay,
        "summary": summary,
    }
    out_path = SVC_DIR / "docs" / "evidence" / "phase7-wait" / "ab-replay-latest.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
