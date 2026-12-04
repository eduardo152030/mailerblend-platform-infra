import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKUP = ROOT / "services/infra-sistenovo-qa/gate-b-backup.sh"
RESTORE = ROOT / "services/infra-sistenovo-qa/gate-b-restore.sh"
PROBE = ROOT / "services/infra-sistenovo-qa/gate-b-userns-probe.sh"


class CT637GateBTests(unittest.TestCase):
    def test_shell_syntax(self):
        for path in (BACKUP, RESTORE, PROBE):
            self.assertEqual(subprocess.run(["sh", "-n", str(path)]).returncode, 0)

    def test_backup_is_guarded_and_non_destructive(self):
        text = BACKUP.read_text()
        for required in ("--execute", "pvenode task list --source active", "BEGIN READ ONLY",
                         "pg_dump", "--mode snapshot", "--bwlimit 51200", "--remove 0",
                         "keep-all=1", "checksums.txt", 'install -d -m 2770 -o root -g 100000 "$out/vzdump-tmp"',
                         "umask 0007", "--finalize-existing", "creating vzdump archive"):
            self.assertIn(required, text)
        for forbidden in (".env", "docker system prune", "pct stop", "pct destroy",
                          "DROP DATABASE", "rm -rf /", "StrictHostKeyChecking=no"):
            self.assertNotIn(forbidden, text)

    def test_restore_is_disposable_and_fails_closed(self):
        text = RESTORE.read_text()
        for required in ("--execute", "listen_addresses=''", "phase3", "--no-owner",
                         "--no-privileges", "trap cleanup EXIT", "rto_seconds",
                         "stable_sistenovo_qa_untouched", '[ "$(stat -c %a "$key_file")" = 600 ]'):
            self.assertIn(required, text)
        self.assertNotIn("-d sistenovo_qa", text)
        self.assertNotIn("StrictHostKeyChecking=no", text)
        self.assertNotIn("docker restart", text)


if __name__ == "__main__":
    unittest.main()
