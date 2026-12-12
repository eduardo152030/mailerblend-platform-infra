from __future__ import annotations

import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

# Ensure the lib directory is on the path for imports.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "lib"))

from workstream_coord.reservations import (
    ReservationConflict,
    ReservationStore,
    StaleGenerationError,
)


class TestReservationStore(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "reservations.db"
        self.store = ReservationStore(db_path=self.db_path)

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    # ------------------------------------------------------------------
    # Basic acquisition and fencing
    # ------------------------------------------------------------------

    def test_acquire_and_verify_active(self) -> None:
        now = 1000.0
        res = self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        self.assertEqual(res.generation, 1)
        self.assertTrue(
            self.store.verify_active("file:A", "agent-1", res.generation, now=now + 10)
        )

    def test_acquire_conflict_different_owner(self) -> None:
        now = 1000.0
        self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        with self.assertRaises(ReservationConflict):
            self.store.acquire("file:A", "agent-2", "ws-2", "proj-1", 60.0, now=now + 1)

    def test_same_owner_reacquire_increments_generation(self) -> None:
        now = 1000.0
        r1 = self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        r2 = self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now + 10)
        self.assertEqual(r1.generation, 1)
        self.assertEqual(r2.generation, 2)

    # ------------------------------------------------------------------
    # Renewal and expiration
    # ------------------------------------------------------------------

    def test_renew_extends_expiry(self) -> None:
        now = 1000.0
        res = self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        renewed = self.store.renew("file:A", "agent-1", res.generation, 60.0, now=now + 30)
        self.assertEqual(renewed.expires_at, now + 90)

    def test_renew_stale_generation_raises(self) -> None:
        now = 1000.0
        self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        with self.assertRaises(StaleGenerationError):
            self.store.renew("file:A", "agent-1", 999, 60.0, now=now + 10)

    def test_expired_reservation_allows_takeover(self) -> None:
        now = 1000.0
        r1 = self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        # After expiry, a different owner can take over and generation increments.
        r2 = self.store.acquire(
            "file:A", "agent-2", "ws-2", "proj-1", 60.0, now=now + 70
        )
        self.assertEqual(r2.generation, r1.generation + 1)

    # ------------------------------------------------------------------
    # Release preserves generation across reopen
    # ------------------------------------------------------------------

    def test_release_preserves_generation_across_reopen(self) -> None:
        now = 1000.0
        r1 = self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        self.store.release("file:A", "agent-1", r1.generation, now=now + 10)

        # Reopen the store from the same path.
        store2 = ReservationStore(db_path=self.db_path)
        r2 = store2.acquire("file:A", "agent-2", "ws-2", "proj-1", 60.0, now=now + 20)
        # Generation must continue from the previous value, not reset to 1.
        self.assertEqual(r2.generation, r1.generation + 1)

    def test_release_stale_generation_raises(self) -> None:
        now = 1000.0
        self.store.acquire("file:A", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        with self.assertRaises(StaleGenerationError):
            self.store.release("file:A", "agent-1", 999, now=now + 10)

    # ------------------------------------------------------------------
    # Paused old owner resumes after takeover
    # ------------------------------------------------------------------

    def test_paused_old_owner_rejected_after_takeover(self) -> None:
        now = 1000.0
        r_a = self.store.acquire("file:A", "agent-A", "ws-A", "proj-1", 60.0, now=now)
        # Time advances past TTL; agent-B takes over.
        later = now + 70
        r_b = self.store.acquire("file:A", "agent-B", "ws-B", "proj-1", 60.0, now=later)
        self.assertEqual(r_b.generation, r_a.generation + 1)

        # Agent-A tries to renew, release, and verify with its old generation.
        with self.assertRaises(StaleGenerationError):
            self.store.renew("file:A", "agent-A", r_a.generation, 60.0, now=later + 1)
        with self.assertRaises(StaleGenerationError):
            self.store.release("file:A", "agent-A", r_a.generation, now=later + 1)
        self.assertFalse(
            self.store.verify_active("file:A", "agent-A", r_a.generation, now=later + 1)
        )

    # ------------------------------------------------------------------
    # acquire_many: all-or-nothing and concurrency
    # ------------------------------------------------------------------

    def test_acquire_many_all_or_nothing_on_conflict(self) -> None:
        now = 1000.0
        self.store.acquire("file:B", "agent-1", "ws-1", "proj-1", 60.0, now=now)
        # file:A is free, but file:B conflicts; the whole batch must fail.
        with self.assertRaises(ReservationConflict):
            self.store.acquire_many(
                ["file:A", "file:B"], "agent-2", "ws-2", "proj-1", 60.0, now=now + 1
            )
        # file:A must not have been reserved.
        self.assertFalse(self.store.verify_active("file:A", "agent-2", 1, now=now + 1))

    def test_acquire_many_disjoint_keys_proceed(self) -> None:
        now = 1000.0
        results = self.store.acquire_many(
            ["file:X", "file:Y"], "agent-1", "ws-1", "proj-1", 60.0, now=now
        )
        self.assertEqual(len(results), 2)
        self.assertTrue(
            self.store.verify_active("file:X", "agent-1", results[0].generation, now=now)
        )
        self.assertTrue(
            self.store.verify_active("file:Y", "agent-1", results[1].generation, now=now)
        )

    # ------------------------------------------------------------------
    # Fail-closed permissions before opening SQLite
    # ------------------------------------------------------------------

    def test_new_db_created_with_restricted_mode(self) -> None:
        mode = os.lstat(self.db_path).st_mode & 0o777
        self.assertEqual(mode, 0o600)

    def test_preexisting_loose_db_raises_without_being_opened_or_modified(self) -> None:
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        db_path = Path(tmpdir.name) / "loose.db"
        db_path.write_text("sentinel")
        os.chmod(db_path, 0o644)

        with self.assertRaises(PermissionError):
            ReservationStore(db_path=db_path)

        # The file must not have been opened, chmod'ed, or touched.
        self.assertEqual(os.lstat(db_path).st_mode & 0o777, 0o644)
        self.assertEqual(db_path.read_text(), "sentinel")

    def test_preexisting_insecure_parent_dir_raises(self) -> None:
        tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(tmpdir.cleanup)
        parent = Path(tmpdir.name) / "insecure"
        parent.mkdir()
        os.chmod(parent, 0o755)

        with self.assertRaises(PermissionError):
            ReservationStore(db_path=parent / "reservations.db")

    # ------------------------------------------------------------------
    # Atomic concurrent claims (threads racing acquire on same key)
    # ------------------------------------------------------------------

    def test_concurrent_acquire_exactly_one_succeeds(self) -> None:
        barrier = threading.Barrier(2)
        results: list[object] = []
        errors: list[Exception] = []

        def worker(owner: str) -> None:
            try:
                barrier.wait()
                res = self.store.acquire(
                    "file:RACE", owner, f"ws-{owner}", "proj-1", 60.0, now=2000.0
                )
                results.append(res)
            except Exception as exc:
                errors.append(exc)

        t1 = threading.Thread(target=worker, args=("agent-1",))
        t2 = threading.Thread(target=worker, args=("agent-2",))
        t1.start()
        t2.start()
        t1.join(timeout=5)
        t2.join(timeout=5)

        # Exactly one must succeed and one must fail with ReservationConflict.
        self.assertEqual(len(results), 1)
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], ReservationConflict)


if __name__ == "__main__":
    unittest.main()
