"""Canonical LinkedIn identity normalization shared by runtime and migration preflight."""
import re
from typing import Any
from urllib.parse import urlsplit


def canonical_linkedin_url(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError("linkedin_url must be a non-empty string of at most 500 characters")
    if any(character.isspace() for character in value):
        raise ValueError("linkedin_url must not contain whitespace")
    if any(ord(character) < 32 or ord(character) == 127 for character in value):
        raise ValueError("linkedin_url must not contain control characters")
    raw = value
    if not re.match(r"^https?://", raw, re.IGNORECASE):
        raw = "https://" + raw
    parsed = urlsplit(raw)
    host = (parsed.hostname or "").lower().rstrip(".")
    if not re.fullmatch(r"[a-z0-9.-]+", host):
        raise ValueError("linkedin_url must use an ASCII DNS hostname")
    if (parsed.scheme.lower() not in {"http", "https"} or parsed.username or parsed.password
            or not (host == "linkedin.com" or host.endswith(".linkedin.com"))):
        raise ValueError("linkedin_url must use HTTP(S) and a LinkedIn host")
    path = re.sub(r"/{2,}", "/", parsed.path).rstrip("/").lower()
    if not re.fullmatch(r"/in/[a-z0-9._~-]+", path):
        raise ValueError("linkedin_url must identify a public /in/ profile")
    return f"https://www.linkedin.com{path}"
