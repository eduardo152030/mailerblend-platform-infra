"""Startup checks for the explicit CT637 candidate overlay."""
import os

from . import authority


def validate():
    if not authority.enabled() or authority.qa_origin() != "https://qa-web.mailerblend.com":
        raise RuntimeError("CT637 attribution profile, origin or scope invalid")
    ingest = os.getenv("CRM_INGEST_SECRET", "").strip()
    secret = os.getenv("CRM_ATTRIBUTION_AUTHORITY_SECRET", "").strip()
    if not ingest or len(secret) < 32 or ingest == secret:
        raise RuntimeError("Dedicated CT637 authority and ingest secrets required")
    if not authority.identity_write_key():
        raise RuntimeError("CT637 synthetic identity key missing or invalid")


if __name__ == "__main__":
    validate()
