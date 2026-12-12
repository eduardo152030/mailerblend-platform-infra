from __future__ import annotations

import os
import sqlite3
import stat
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, TypeVar

T = TypeVar("T")


class ReservationError(Exception):
    """Base class for reservation errors."""


class ReservationConflict(ReservationError):
    """Raised when a resource is already reserved by another owner/workstream."""

    def __init__(self, resource_key: str, owner_agent: str, generation: int) -> None:
        self.resource_key = resource_key
        self.owner_agent = owner_agent
        self.generation = generation
        super().__init__(
            f"resource {resource_key!r} is actively reserved by "
            f"{owner_agent!r} at generation {generation}"
        )


class StaleGenerationError(ReservationError):
    """Raised when the provided generation does not match the active reservation."""

    def __init__(self, resource_key: str, expected_generation: int) -> None:
        self.resource_key = resource_key
        self.expected_generation = expected_generation
        super().__init__(
            f"stale generation for {resource_key!r}; current generation is "
            f"{expected_generation}"
        )


@dataclass(frozen=True)
class Reservation:
    """A durable reservation with a monotonic fencing token."""

    resource_key: str
    owner_agent: str
    workstream_id: str
    generation: int
    expires_at: float


class ReservationStore:
    """SQLite-backed store for durable resource reservations and fencing tokens.

    The database is created with parent directory mode 0700 and file mode 0600.
    Symlinks are rejected via lstat. All mutations use BEGIN IMMEDIATE transactions
    to guarantee atomicity across concurrent processes/threads.
    """

    def __init__(self, db_path: Optional[Path] = None) -> None:
        if db_path is None:
            xdg_state = os.environ.get("XDG_STATE_HOME")
            base = Path(xdg_state) if xdg_state else Path.home() / ".local" / "state"
            db_path = base / "infra-agent-memory" / "coordination" / "reservations.db"

        self.db_path = Path(db_path)
        self._ensure_db()

    def _ensure_db(self) -> None:
        parent = self.db_path.parent
        parent_existed = parent.exists()
        parent.mkdir(parents=True, exist_ok=True)
        parent_mode = stat.S_IMODE(os.lstat(parent).st_mode)
        if parent_existed and (parent_mode & 0o077 != 0):
            raise PermissionError(
                f"refusing to use database directory with insecure permissions: "
                f"{parent} (mode {parent_mode:o})"
            )
        if not parent_existed and (parent_mode & 0o077 != 0):
            os.chmod(parent, 0o700)

        # Validate existing state BEFORE opening SQLite: reject symlinks and
        # pre-existing files with group/other permission bits without touching them.
        try:
            st = os.lstat(self.db_path)
        except FileNotFoundError:
            st = None

        if st is not None:
            if stat.S_ISLNK(st.st_mode):
                raise ValueError(f"refusing to use symlink as database: {self.db_path}")
            db_mode = stat.S_IMODE(st.st_mode)
            if db_mode & 0o077 != 0:
                raise PermissionError(
                    f"refusing to use database file with insecure permissions: "
                    f"{self.db_path} (mode {db_mode:o})"
                )
        else:
            # Create the DB file atomically with mode 0600 from the start.
            try:
                fd = os.open(
                    self.db_path,
                    os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW,
                    0o600,
                )
                os.close(fd)
            except FileExistsError:
                # Another process won the race; re-validate its file.
                st = os.lstat(self.db_path)
                if stat.S_ISLNK(st.st_mode):
                    raise ValueError(
                        f"refusing to use symlink as database: {self.db_path}"
                    )
                db_mode = stat.S_IMODE(st.st_mode)
                if db_mode & 0o077 != 0:
                    raise PermissionError(
                        f"refusing to use database file with insecure permissions: "
                        f"{self.db_path} (mode {db_mode:o})"
                    )

        conn = self._connect()
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS reservations (
                    resource_key TEXT PRIMARY KEY,
                    owner_agent TEXT,
                    workstream_id TEXT,
                    project TEXT,
                    generation INTEGER NOT NULL,
                    acquired_at REAL,
                    expires_at REAL,
                    released INTEGER DEFAULT 0
                )
                """
            )
            conn.commit()
        finally:
            conn.close()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), isolation_level=None)
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA busy_timeout=5000")
        return conn

    def acquire(
        self,
        resource_key: str,
        owner_agent: str,
        workstream_id: str,
        project: str,
        ttl_seconds: float,
        now: Optional[float] = None,
    ) -> Reservation:
        """Atomically acquire a reservation for a single resource key."""
        return self.acquire_many(
            [resource_key], owner_agent, workstream_id, project, ttl_seconds, now=now
        )[0]

    def acquire_many(
        self,
        resource_keys: list[str],
        owner_agent: str,
        workstream_id: str,
        project: str,
        ttl_seconds: float,
        now: Optional[float] = None,
    ) -> list[Reservation]:
        """Atomically acquire reservations for multiple keys in sorted order.

        All-or-nothing: if any key is actively reserved by a different owner/workstream,
        no reservation is made and ReservationConflict is raised. Keys are acquired in
        sorted order to avoid deadlocks when overlapping file scopes are reserved.
        """
        if not resource_keys:
            return []

        now = now if now is not None else time.time()
        expires_at = now + ttl_seconds
        sorted_keys = sorted(set(resource_keys))

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            reservations: list[Reservation] = []

            for key in sorted_keys:
                row = conn.execute(
                    """
                    SELECT owner_agent, workstream_id, generation, expires_at, released
                    FROM reservations WHERE resource_key = ?
                    """,
                    (key,),
                ).fetchone()

                if row is not None:
                    cur_owner, cur_ws, cur_gen, cur_expires, released = row
                    # Active means not released and not expired.
                    is_active = (not released) and (cur_expires > now)
                    if is_active and (cur_owner != owner_agent or cur_ws != workstream_id):
                        raise ReservationConflict(key, cur_owner, cur_gen)

                # Determine next generation: monotonic, never reset.
                if row is None:
                    next_gen = 1
                else:
                    next_gen = row[2] + 1

                conn.execute(
                    """
                    INSERT INTO reservations (
                        resource_key, owner_agent, workstream_id, project,
                        generation, acquired_at, expires_at, released
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, 0)
                    ON CONFLICT(resource_key) DO UPDATE SET
                        owner_agent = excluded.owner_agent,
                        workstream_id = excluded.workstream_id,
                        project = excluded.project,
                        generation = excluded.generation,
                        acquired_at = excluded.acquired_at,
                        expires_at = excluded.expires_at,
                        released = 0
                    """,
                    (key, owner_agent, workstream_id, project, next_gen, now, expires_at),
                )

                reservations.append(
                    Reservation(
                        resource_key=key,
                        owner_agent=owner_agent,
                        workstream_id=workstream_id,
                        generation=next_gen,
                        expires_at=expires_at,
                    )
                )

            conn.execute("COMMIT")
            return reservations
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def renew(
        self,
        resource_key: str,
        owner_agent: str,
        generation: int,
        ttl_seconds: float,
        now: Optional[float] = None,
    ) -> Reservation:
        """Renew an active reservation. Verifies exact owner and generation."""
        now = now if now is not None else time.time()
        expires_at = now + ttl_seconds

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """
                SELECT owner_agent, workstream_id, generation, expires_at, released
                FROM reservations WHERE resource_key = ?
                """,
                (resource_key,),
            ).fetchone()

            if row is None:
                raise StaleGenerationError(resource_key, -1)

            cur_owner, cur_ws, cur_gen, cur_expires, released = row
            is_active = (not released) and (cur_expires > now)

            if not is_active:
                raise ReservationConflict(resource_key, cur_owner, cur_gen)

            if cur_owner != owner_agent or cur_gen != generation:
                raise StaleGenerationError(resource_key, cur_gen)

            conn.execute(
                """
                UPDATE reservations
                SET expires_at = ?, acquired_at = ?
                WHERE resource_key = ?
                """,
                (expires_at, now, resource_key),
            )
            conn.execute("COMMIT")
            return Reservation(
                resource_key=resource_key,
                owner_agent=owner_agent,
                workstream_id=cur_ws,
                generation=cur_gen,
                expires_at=expires_at,
            )
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def release(
        self,
        resource_key: str,
        owner_agent: str,
        generation: int,
        now: Optional[float] = None,
    ) -> None:
        """Release a reservation. Marks released=1 without deleting the row."""
        now = now if now is not None else time.time()

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute(
                """
                SELECT owner_agent, generation, expires_at, released
                FROM reservations WHERE resource_key = ?
                """,
                (resource_key,),
            ).fetchone()

            if row is None:
                raise StaleGenerationError(resource_key, -1)

            cur_owner, cur_gen, cur_expires, released = row
            is_active = (not released) and (cur_expires > now)

            if not is_active:
                raise ReservationConflict(resource_key, cur_owner, cur_gen)

            if cur_owner != owner_agent or cur_gen != generation:
                raise StaleGenerationError(resource_key, cur_gen)

            conn.execute(
                "UPDATE reservations SET released = 1 WHERE resource_key = ?",
                (resource_key,),
            )
            conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()

    def verify_active(
        self,
        resource_key: str,
        owner_agent: str,
        generation: int,
        now: Optional[float] = None,
    ) -> bool:
        """Check if a reservation is actively held by the given owner and generation."""
        now = now if now is not None else time.time()

        conn = self._connect()
        try:
            row = conn.execute(
                """
                SELECT owner_agent, generation, expires_at, released
                FROM reservations WHERE resource_key = ?
                """,
                (resource_key,),
            ).fetchone()

            if row is None:
                return False

            cur_owner, cur_gen, cur_expires, released = row
            return (
                not released
                and cur_expires > now
                and cur_owner == owner_agent
                and cur_gen == generation
            )
        finally:
            conn.close()

    def run_guarded(
        self,
        resource_key: str,
        owner_agent: str,
        generation: int,
        mutation: Callable[[], T],
        now: Optional[float] = None,
    ) -> T:
        """Execute a mutation while holding the reservation's write lock.

        Opens a connection, executes BEGIN IMMEDIATE, verifies the active owner +
        exact generation + unexpired lease, executes mutation() while still holding
        the SQLite write lock (serializing against any concurrent takeover/renew/release
        on the shared WSL authority), commits on success, and rolls back on exception.

        This closes the TOCTOU race where a reservation could be taken over between
        verification and the protected operation.

        Args:
            resource_key: The resource to verify ownership of.
            owner_agent: The agent that must own the reservation.
            generation: The exact generation that must match.
            mutation: The callable to execute while holding the lock.
            now: Optional timestamp for lease expiry check (defaults to time.time()).

        Returns:
            The result of mutation().

        Raises:
            StaleGenerationError: If the generation does not match or reservation is expired.
            ReservationConflict: If the owner does not match.
        """
        now = now if now is not None else time.time()

        conn = self._connect()
        try:
            conn.execute("BEGIN IMMEDIATE")

            row = conn.execute(
                """
                SELECT owner_agent, generation, expires_at, released
                FROM reservations WHERE resource_key = ?
                """,
                (resource_key,),
            ).fetchone()

            if row is None:
                raise StaleGenerationError(resource_key, -1)

            cur_owner, cur_gen, cur_expires, released = row
            is_active = (not released) and (cur_expires > now)

            if not is_active:
                raise ReservationConflict(resource_key, cur_owner, cur_gen)

            if cur_owner != owner_agent or cur_gen != generation:
                raise StaleGenerationError(resource_key, cur_gen)

            # Execute the mutation while still holding the write lock.
            result = mutation()

            conn.execute("COMMIT")
            return result
        except Exception:
            conn.execute("ROLLBACK")
            raise
        finally:
            conn.close()
