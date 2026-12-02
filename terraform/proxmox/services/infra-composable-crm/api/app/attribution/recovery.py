"""Reconcile a restored, isolated CRM database before considering traffic."""
import hashlib
import hmac
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from . import authority


class RestoreNotReady(RuntimeError):
    pass


@dataclass(frozen=True)
class RestoreCheckpoint:
    source: str
    scope: str
    backup_at: datetime
    backup_sequence: int
    required_through: datetime
    required_sequence: int


async def reconcile_restore(conn, ledger_path, signature, signing_key, checkpoint, now):
    """The checkpoint comes from recovery control, independently of the signed ledger."""
    try:
        raw = ledger_path.read_bytes()
        if len(signing_key) < 32 or not hmac.compare_digest(
            hmac.new(signing_key, raw, hashlib.sha256).hexdigest(), signature
        ):
            raise ValueError
        ledger = json.loads(raw)
        covered = datetime.fromisoformat(ledger["covered_through"])
        generated = datetime.fromisoformat(ledger["generated_at"])
        first = checkpoint.backup_sequence + 1
        if (
            ledger["schema_version"] != 2 or ledger["source"] != checkpoint.source
            or ledger["scope"] != checkpoint.scope
            or datetime.fromisoformat(ledger["backup_at"]) != checkpoint.backup_at
            or not checkpoint.backup_at <= checkpoint.required_through <= covered <= generated <= now
            or ledger["first_sequence"] != first
            or ledger["last_sequence"] != checkpoint.required_sequence
            or checkpoint.required_sequence < checkpoint.backup_sequence
            or not isinstance(ledger["entries"], list)
            or len(ledger["entries"]) != checkpoint.required_sequence - checkpoint.backup_sequence
        ):
            raise ValueError
        entries = {}
        for sequence, record in enumerate(ledger["entries"], first):
            if set(record) != {"sequence", "submission_id", "suppressed_at"} or record["sequence"] != sequence:
                raise ValueError
            key = UUID(record["submission_id"])
            suppressed_at = datetime.fromisoformat(record["suppressed_at"])
            if key in entries or not checkpoint.backup_at <= suppressed_at <= covered:
                raise ValueError
            entries[key] = suppressed_at
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise RestoreNotReady("Authenticated and complete suppression ledger required") from error

    async with conn.transaction():
        for key, suppressed_at in sorted(entries.items()):
            await authority.suppress(conn, key, suppressed_at)
        while await authority.purge(conn, now):
            pass
        while await authority.close_expired_capabilities(conn, now):
            pass
