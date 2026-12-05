"""Canonical LinkedIn identity normalization shared by runtime and migration preflight."""
import re
from typing import Any


def canonical_linkedin_url(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 500:
        raise ValueError("linkedin_url must be a non-empty string of at most 500 characters")
    if any(not 0x21 <= ord(character) <= 0x7E for character in value):
        raise ValueError("linkedin_url must contain only visible ASCII characters")
    raw = re.split(r"[?#]", value, maxsplit=1)[0].lower()
    if not re.match(r"^https?://", raw):
        raw = "https://" + raw
    remainder = re.sub(r"^https?://", "", raw, count=1)
    remainder = re.sub(r"/{2,}", "/", remainder)
    authority, separator, path = remainder.partition("/")
    if not separator or not re.fullmatch(r"[a-z0-9.-]+(?::[0-9]{1,5})?", authority):
        raise ValueError("linkedin_url must have a valid LinkedIn authority")
    host = authority.split(":", 1)[0].rstrip(".")
    if not (host == "linkedin.com" or host.endswith(".linkedin.com")):
        raise ValueError("linkedin_url must use HTTP(S) and a LinkedIn host")
    port_text = authority.rsplit(":", 1)[1] if ":" in authority else None
    if port_text is not None and not 1 <= int(port_text) <= 65535:
        raise ValueError("linkedin_url port must be between 1 and 65535")
    path = ("/" + path).rstrip("/")
    if not re.fullmatch(r"/in/[a-z0-9._~-]+", path):
        raise ValueError("linkedin_url must identify a public /in/ profile")
    if len(path) > 476:
        raise ValueError("canonical LinkedIn identity exceeds the 500-character storage limit")
    return f"https://www.linkedin.com{path}"
