import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
LIFECYCLE = "services/infra-sistenovo-qa/agent-notifications/lifecycle.sh"


class LifecycleLockTests(unittest.TestCase):
    def test_monitoring_all_finishes_while_holding_the_outer_release_lock(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            script = root / "releases" / ("a" * 40) / "terraform" / "proxmox" / LIFECYCLE
            script.parent.mkdir(parents=True)
            original = (ROOT / LIFECYCLE).read_text()
            script.write_text(original.replace("QA_ROOT=/opt/agent-notifications-qa", f'QA_ROOT="{root}"'))
            docker = root / "docker"
            docker.write_text(
                '#!/bin/bash\n'
                'if flock -n "$TEST_LOCK" true; then echo "lock was released" >&2; exit 97; fi\n'
                'printf "%s\\n" "${*: -1}" >> "$TEST_TRACE"\n'
            )
            docker.chmod(0o755)
            trace = root / "trace"
            lock = root / ".lifecycle.lock"
            env = {**os.environ, "PATH": f"{root}:{os.environ['PATH']}",
                   "AGENT_QA_ENV": str(root / "synthetic.env"), "TEST_LOCK": str(lock), "TEST_TRACE": str(trace)}
            result = subprocess.run(
                ["timeout", "--kill-after=1s", "4s", "bash", str(script), "monitoring-all"],
                env=env, capture_output=True, text=True, timeout=7,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            steps = trace.read_text().splitlines()
            for step in ("baseline", "worker-recovered", "api-recovered", "db-recovered",
                         "backlog-recovered", "failed-recovered", "unknown-recovered", "slow-document"):
                self.assertIn(step, steps)
            self.assertEqual(steps[-1], "postgres")
            subprocess.run(["flock", "-n", str(lock), "true"], check=True)
