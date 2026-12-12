from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

# Ensure the lib directory is on the path for imports.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from workstream_coord.recovery import (
    ActiveRunRecoveryRefused,
    recover_managed_run,
    takeover_expired_reservation,
)
from workstream_coord.reservations import (
    ReservationConflict,
    ReservationStore,
    StaleGenerationError,
)


class TestTakeoverExpiredReservation(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "reservations.db"
        self.store = ReservationStore(db_path=self.db_path)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_takeover_increments_generation_and_rejects_old_owner(self) -> None:
        now = 1000.0
        # Agent-A acquires with short TTL.
        r_a = self.store.acquire("file:X", "agent-A", "ws-A", "proj-1", 60.0, now=now)
        self.assertEqual(r_a.generation, 1)

        # Time advances past TTL; agent-B takes over.
        later = now + 70
        r_b = takeover_expired_reservation(
            self.store,
            "file:X",
            "agent-B",
            "ws-B",
            "proj-1",
            ttl_seconds=60.0,
            now=later,
        )

        # Generation must increment.
        self.assertEqual(r_b.generation, r_a.generation + 1)
        self.assertEqual(r_b.owner_agent, "agent-B")

        # Old owner's generation is now stale.
        self.assertFalse(
            self.store.verify_active("file:X", "agent-A", r_a.generation, now=later)
        )

        # New owner is active.
        self.assertTrue(
            self.store.verify_active("file:X", "agent-B", r_b.generation, now=later)
        )

    def test_takeover_refused_when_reservation_still_active(self) -> None:
        now = 1000.0
        self.store.acquire("file:Y", "agent-A", "ws-A", "proj-1", 60.0, now=now)

        # Attempt takeover while still active (different owner).
        with self.assertRaises(ReservationConflict):
            takeover_expired_reservation(
                self.store,
                "file:Y",
                "agent-B",
                "ws-B",
                "proj-1",
                ttl_seconds=60.0,
                now=now + 10,  # Still within TTL.
            )


class TestRecoverManagedRun(unittest.TestCase):
    def test_refuses_active_run_without_confirmation(self) -> None:
        class MockClient:
            def get_run(self, run_id: str) -> dict:
                return {"state": "running"}

            def recover_finish(self, run_id: str) -> dict:
                return {"status": "finished"}

        client = MockClient()
        with self.assertRaises(ActiveRunRecoveryRefused):
            recover_managed_run(client, "run-123", confirm_expired=False)

    def test_refuses_active_run_even_with_confirmation_if_not_expired(self) -> None:
        class MockClient:
            def get_run(self, run_id: str) -> dict:
                return {"state": "running"}

            def recover_finish(self, run_id: str) -> dict:
                return {"status": "finished"}

        client = MockClient()
        with self.assertRaises(ActiveRunRecoveryRefused):
            recover_managed_run(client, "run-123", confirm_expired=True)

    def test_recovers_expired_run(self) -> None:
        class MockClient:
            def get_run(self, run_id: str) -> dict:
                return {"state": "expired"}

            def recover_finish(self, run_id: str) -> dict:
                return {"status": "recovered", "run_id": run_id}

        client = MockClient()
        evidence = recover_managed_run(client, "run-456", confirm_expired=False)

        self.assertEqual(evidence["run_id"], "run-456")
        self.assertEqual(evidence["state_before_recovery"], "expired")
        self.assertIn("recover_finish_result", evidence)

    def test_recovers_with_confirmation_when_server_reports_expired(self) -> None:
        class MockClient:
            def get_run(self, run_id: str) -> dict:
                return {"status": "timeout"}

            def recover_finish(self, run_id: str) -> dict:
                return {"status": "recovered"}

        client = MockClient()
        evidence = recover_managed_run(client, "run-789", confirm_expired=True)

        self.assertEqual(evidence["run_id"], "run-789")
        self.assertEqual(evidence["state_before_recovery"], "timeout")


class TestRunGuarded(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "reservations.db"
        self.store = ReservationStore(db_path=self.db_path)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_run_guarded_blocks_concurrent_takeover(self) -> None:
        now = 1000.0
        r_a = self.store.acquire("file:Z", "agent-A", "ws-A", "proj-1", 60.0, now=now)

        mutation_completed = threading.Event()
        takeover_attempted = threading.Event()
        takeover_result = []

        def slow_mutation() -> str:
            # Hold the lock for a bit.
            time.sleep(0.2)
            mutation_completed.set()
            return "done"

        def concurrent_takeover() -> None:
            # Wait until mutation is running.
            mutation_completed.wait(timeout=1.0)
            takeover_attempted.set()
            try:
                # This should block until run_guarded finishes.
                r_b = self.store.acquire(
                    "file:Z", "agent-B", "ws-B", "proj-1", 60.0, now=now + 70
                )
                takeover_result.append(r_b)
            except Exception as exc:
                takeover_result.append(exc)

        t1 = threading.Thread(
            target=lambda: self.store.run_guarded(
                "file:Z", "agent-A", r_a.generation, slow_mutation, now=now + 10
            )
        )
        t2 = threading.Thread(target=concurrent_takeover)

        t1.start()
        time.sleep(0.1)  # Ensure t1 is running.
        t2.start()

        t1.join(timeout=2)
        t2.join(timeout=2)

        # Both should complete without error.
        self.assertTrue(mutation_completed.is_set())
        self.assertTrue(takeover_attempted.is_set())
        self.assertEqual(len(takeover_result), 1)
        # Should be a Reservation, not an exception.
        from workstream_coord.reservations import Reservation

        self.assertIsInstance(takeover_result[0], Reservation)

    def test_run_guarded_rejects_stale_generation(self) -> None:
        now = 1000.0
        r_a = self.store.acquire("file:W", "agent-A", "ws-A", "proj-1", 60.0, now=now)

        # Agent-B takes over after expiry.
        later = now + 70
        r_b = self.store.acquire("file:W", "agent-B", "ws-B", "proj-1", 60.0, now=later)

        # Agent-A tries to run_guarded with old generation.
        mutation_called = []

        def should_not_run() -> None:
            mutation_called.append(True)

        with self.assertRaises(StaleGenerationError):
            self.store.run_guarded(
                "file:W", "agent-A", r_a.generation, should_not_run, now=later + 1
            )

        # Mutation must not have been called.
        self.assertEqual(len(mutation_called), 0)


class TestCLIExitCodes(unittest.TestCase):
    """Test CLI exit codes for various scenarios."""

    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "reservations.db"

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def test_scope_check_allow_exit_code(self) -> None:
        # Create a minimal active JSON with no overlap.
        active_data = [
            {
                "workstream_id": "ws-1",
                "paths": ["other/path"],
                "exclusive": False,
                "shared_components": [],
                "owner_agent": "agent-1",
            }
        ]
        active_json = Path(self._tmpdir.name) / "active.json"
        with open(active_json, "w") as f:
            json.dump(active_data, f)

        # Run CLI.
        import subprocess

        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).parent.parent / "bin" / "workstream-coord"),
                "scope-check",
                "--repo",
                "/tmp",
                "--scope",
                "my/path",
                "--active-json",
                str(active_json),
            ],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn("ALLOW", result.stdout)

    def test_scope_check_overlap_exit_code(self) -> None:
        # Create active JSON with overlap.
        active_data = [
            {
                "workstream_id": "ws-1",
                "paths": ["shared/path"],
                "exclusive": False,
                "shared_components": [],
                "owner_agent": "agent-1",
            }
        ]
        active_json = Path(self._tmpdir.name) / "active.json"
        with open(active_json, "w") as f:
            json.dump(active_data, f)

        import subprocess

        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).parent.parent / "bin" / "workstream-coord"),
                "scope-check",
                "--repo",
                "/tmp",
                "--scope",
                "shared/path",
                "--active-json",
                str(active_json),
            ],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 3)
        self.assertIn("COORDINATE_REQUIRED", result.stdout)

    def test_verify_stale_generation_exit_code(self) -> None:
        # Acquire a reservation.
        store = ReservationStore(db_path=self.db_path)
        now = 1000.0
        r = store.acquire("proj-1:file:V", "agent-A", "ws-A", "proj-1", 60.0, now=now)

        # Verify with wrong generation.
        import subprocess

        result = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).parent.parent / "bin" / "workstream-coord"),
                "verify",
                "--db",
                str(self.db_path),
                "--resource",
                "file:V",
                "--agent",
                "agent-A",
                "--generation",
                "999",
            ],
            capture_output=True,
            text=True,
        )

        self.assertEqual(result.returncode, 4)
        self.assertIn("STALE_GENERATION", result.stdout)


if __name__ == "__main__":
    unittest.main()
