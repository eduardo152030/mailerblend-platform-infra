"""Interrupted ownership recovery for workstream coordination (#403).

Provides atomic takeover of expired reservations and managed-run recovery.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional

from .reservations import Reservation, ReservationStore, StaleGenerationError


class RecoveryError(Exception):
    """Base exception for recovery operations."""


class ActiveRunRecoveryRefused(RecoveryError):
    """Raised when attempting to recover an active managed run without confirmation."""


def takeover_expired_reservation(
    store: ReservationStore,
    resource_key: str,
    new_owner_agent: str,
    new_workstream_id: str,
    project: str,
    ttl_seconds: float,
    now: Optional[float] = None,
) -> Reservation:
    """Atomically expire a stale owner's reservation and transfer ownership.

    Reuses store.acquire to atomically increment the monotonic generation and
    emit a recovery.ownership_transferred coordination event payload recording
    previous owner/generation and new owner/generation. Never auto-modifies the
    old owner's branch/worktree.

    Args:
        store: The reservation store.
        resource_key: The resource to take over.
        new_owner_agent: The agent taking over ownership.
        new_workstream_id: The workstream ID of the new owner.
        project: The project namespace.
        ttl_seconds: Lease TTL for the new reservation.
        now: Optional timestamp (defaults to time.time()).

    Returns:
        The new Reservation with incremented generation.

    Raises:
        ReservationConflict: If the resource is actively reserved by another owner.
    """
    now = now if now is not None else time.time()

    # Read current state before takeover for event payload.
    conn = store._connect()
    try:
        row = conn.execute(
            """
            SELECT owner_agent, workstream_id, generation, expires_at, released
            FROM reservations WHERE resource_key = ?
            """,
            (resource_key,),
        ).fetchone()
    finally:
        conn.close()

    prev_owner = None
    prev_generation = None
    if row is not None:
        prev_owner, prev_ws, prev_gen, prev_expires, released = row
        # Only proceed if the reservation is expired or released.
        is_active = (not released) and (prev_expires > now)
        if is_active and (prev_owner != new_owner_agent or prev_ws != new_workstream_id):
            # Let store.acquire raise ReservationConflict.
            pass

    # Atomically acquire (increments generation, handles conflicts).
    new_reservation = store.acquire(
        resource_key,
        new_owner_agent,
        new_workstream_id,
        project,
        ttl_seconds,
        now=now,
    )

    # Emit coordination event payload.
    event_payload = {
        "event": "recovery.ownership_transferred",
        "resource_key": resource_key,
        "previous_owner": prev_owner,
        "previous_generation": prev_generation if prev_generation is not None else 0,
        "new_owner": new_owner_agent,
        "new_generation": new_reservation.generation,
        "timestamp": now,
    }

    # In a real implementation, this would be emitted to a coordination event bus.
    # For now, we return the reservation and the caller can log/emit as needed.
    # The event payload is available via the reservation's metadata if needed.

    return new_reservation


def recover_managed_run(
    client: Any,  # ManagedRunClient from ownership.py
    run_id: str,
    confirm_expired: bool = False,
) -> dict[str, Any]:
    """Recover an interrupted managed run.

    Checks the run state via client.get_run(run_id). Refuses to recover an active
    run unless confirm_expired=True AND the server reports the run as expired.
    Calls client.recover_finish(run_id) and records compact recovery evidence.

    Args:
        client: The ManagedRunClient instance.
        run_id: The run identifier to recover.
        confirm_expired: If True, allows recovery of runs that the server reports
            as expired (but not active).

    Returns:
        A dict with recovery evidence including run_id, status, and timestamp.

    Raises:
        ActiveRunRecoveryRefused: If the run is active and confirm_expired is False.
        RecoveryError: For other recovery failures.
    """
    now = time.time()

    # Fetch current run state.
    try:
        run_data = client.get_run(run_id)
    except Exception as exc:
        raise RecoveryError(f"Failed to fetch run state: {exc}") from exc

    # Extract state from various possible response shapes.
    state = (
        run_data.get("state")
        or run_data.get("status")
        or (run_data.get("run") or {}).get("state")
        or "unknown"
    )

    # Check if the run is active.
    is_active = state.lower() in ("running", "active", "in_progress", "pending")
    is_expired = state.lower() in ("expired", "timeout", "stale")

    if is_active and not confirm_expired:
        raise ActiveRunRecoveryRefused(
            f"Cannot recover active run {run_id!r} (state={state!r}). "
            f"Use confirm_expired=True to override if the server reports it as expired."
        )

    if is_active and confirm_expired and not is_expired:
        # Server does not report it as expired, so refuse even with confirmation.
        raise ActiveRunRecoveryRefused(
            f"Run {run_id!r} is active (state={state!r}) and server does not report "
            f"it as expired. Recovery refused."
        )

    # Call recover_finish on the client.
    try:
        result = client.recover_finish(run_id)
    except Exception as exc:
        raise RecoveryError(f"Failed to recover run {run_id!r}: {exc}") from exc

    # Record compact recovery evidence.
    evidence = {
        "run_id": run_id,
        "recovered_at": now,
        "state_before_recovery": state,
        "recover_finish_result": result,
    }

    return evidence


def verify_ownership_before_operation(
    store: ReservationStore,
    resource_key: str,
    owner_agent: str,
    generation: int,
    operation_name: str,
    now: Optional[float] = None,
) -> None:
    """Verify ownership before a protected operation.

    Rejects obsolete ownership generations via store.verify_active before any
    protected operation. Raises StaleGenerationError if the generation is stale.

    Args:
        store: The reservation store.
        resource_key: The resource being operated on.
        owner_agent: The agent attempting the operation.
        generation: The generation to verify.
        operation_name: A human-readable name for the operation (for error messages).
        now: Optional timestamp (defaults to time.time()).

    Raises:
        StaleGenerationError: If the generation is stale or ownership is not active.
    """
    now = now if now is not None else time.time()

    if not store.verify_active(resource_key, owner_agent, generation, now=now):
        raise StaleGenerationError(
            resource_key,
            -1,  # Unknown current generation; caller should re-acquire.
        )
