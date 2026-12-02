"""Reconcile a restored, isolated CRM database before considering traffic."""
import hashlib
import hmac
import json
from datetime import datetime
from uuid import UUID

from . import authority


class RestoreNotReady(RuntimeError):
    pass


async def reconcile_restore(conn, ledger_path, expected_sha256, now):
    """The operator supplies the independently verified digest of a complete ledger."""
    try:
        raw = ledger_path.read_bytes()
        if not hmac.compare_digest(hashlib.sha256(raw).hexdigest(), expected_sha256):
            raise ValueError
        ledger = json.loads(raw)
        if set(ledger) != {"schema_version", "entries"} or ledger["schema_version"] != 1:
            raise ValueError
        if not isinstance(ledger["entries"], list):
            raise ValueError
        entries = {}
        for record in ledger["entries"]:
            if set(record) != {"submission_id", "suppressed_at"}:
                raise ValueError
            key = UUID(record["submission_id"])
            suppressed_at = datetime.fromisoformat(record["suppressed_at"])
            if key in entries or suppressed_at.tzinfo is None or suppressed_at > now:
                raise ValueError
            entries[key] = suppressed_at
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise RestoreNotReady("Verified suppression ledger required") from error

    async with conn.transaction():
        for key, suppressed_at in sorted(entries.items()):
            await authority.suppress(conn, key, suppressed_at)
        while await authority.purge(conn, now):
            pass
        while await authority.close_expired_capabilities(conn, now):
            pass
