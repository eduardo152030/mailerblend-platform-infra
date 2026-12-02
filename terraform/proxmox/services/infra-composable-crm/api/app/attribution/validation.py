"""Canonical V1 projection; browser consent is a declaration, not authority."""

from calendar import monthrange
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from jsonschema import Draft7Validator, FormatChecker

TOUCHES = ("first_touch", "last_touch", "last_paid_touch")
IDS = dict(gclid="google", gbraid="google", wbraid="google", msclkid="microsoft",
           fbclid="meta", li_fat_id="linkedin", ttclid="tiktok")
UTMS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "utm_id")
PROVIDERS = frozenset(IDS.values())
TTL = timedelta(days=90)
PATHS = frozenset(("/", "/contacto", "/servicios-tecnologicos-para-empresas",
    "/desarrollo-software-a-medida", "/servicios-cloud-devops-empresas",
    "/servicios-sre-observabilidad", "/infraestructura-gestionada-empresas",
    "/automatizacion-procesos-empresas", "/soporte-informatico-empresas",
    "/politica-privacidad", "/aviso-legal", "/sitemap-viewer", "/404"))
ORIGINS = frozenset(("https://sistenovo.es", "https://www.sistenovo.es"))
SCHEMA = json.loads((Path(__file__).parent / "contracts/SISTENOVO-ATTRIBUTION-SCHEMA-V1.json").read_text())
FORMATS = FormatChecker()


def instant(value: str) -> datetime:
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])", value):
        raise ValueError("Invalid timestamp")
    at = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)
    return at.replace(microsecond=at.microsecond // 1000 * 1000)


@FORMATS.checks("date-time", raises=ValueError)
def date_format(value):
    return not isinstance(value, str) or instant(value) is not None


STRUCTURAL = Draft7Validator(SCHEMA, format_checker=FORMATS)


def encoded(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def public_url(value, origins, landing):
    if not isinstance(value, str) or not re.match(r"^https?://", value, re.I) or re.search(r"[\s\\]", value):
        return None
    try:
        url = urlsplit(value)
        hostname = url.hostname.encode("idna").decode("ascii") if url.hostname else ""
        port = url.port
    except (ValueError, UnicodeError):
        return None
    if not hostname or url.scheme not in ("http", "https"):
        return None
    host = f"[{hostname}]" if ":" in hostname else hostname
    origin = f"{url.scheme}://{host}"
    if port is not None and port != (443 if url.scheme == "https" else 80):
        origin += f":{port}"
    if not landing:
        return origin
    path = url.path.removesuffix("/") or "/"
    return origin + path if origin in origins and path in PATHS else None


def declared(consent, provider):
    if consent["provider_permissions"][provider] != "granted":
        return False
    signal = {"google": "ad_storage", "microsoft": "microsoft_ad_storage"}.get(provider)
    return signal is None or consent[signal] == "granted"


def scoreable_click(snapshot):
    paid = snapshot["last_paid_touch"] if snapshot else None
    return bool(paid and (
        (paid["provider"] == "google" and any(paid.get(k) for k in ("gclid", "gbraid", "wbraid"))) or
        (paid["provider"] == "microsoft" and paid.get("msclkid"))))

def consent_expiry(value):
    at = instant(value)
    year, month = divmod(at.month - 1 + 6, 12)
    return at.replace(year=at.year + year, month=month + 1,
                      day=min(at.day, monthrange(at.year + year, month + 1)[1]))


def trim_expired(value, now, provider_days=None):
    """Apply each deadline independently and avoid resurrection via an expired marker."""
    provider_days = provider_days or {}
    result = dict(value)
    marker = instant(value["paid_ambiguity_at"]) if value["paid_ambiguity_at"] else None
    for key in TOUCHES:
        touch = result[key]
        if touch:
            days = min(90, provider_days.get(touch["provider"], 90))
            captured = instant(touch["captured_at"])
            ambiguous = marker and touch["acquisition"] == "paid" and captured <= marker
            if ambiguous or now >= captured + timedelta(days=days):
                result[key] = None
    for key in ("first_visit_at", "paid_ambiguity_at"):
        if result[key] and now >= instant(result[key]) + TTL:
            result[key] = None
    return result


def sanitize(raw, now, origins=ORIGINS, campaigns=(), provider_days=None, consent_version="sistenovo-consent-v1"):
    try:
        # Match JSON.stringify's escaping of lone surrogates, then reject them in
        # retained identifiers/UTMs. Unknown properties are discarded below.
        wire = json.dumps(raw, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8", "backslashreplace")
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(raw, dict) or len(wire) > 32768:
        return None
    value = {k: v for k, v in raw.items() if k in SCHEMA["properties"]}
    for key in TOUCHES:
        if not isinstance(value.get(key), dict):
            continue
        touch = {k: v for k, v in value[key].items() if k in SCHEMA["definitions"]["touch"]["properties"]}
        for field in ("landing_url", "referrer_url"):
            if field in touch:
                clean = public_url(touch.pop(field), origins, field == "landing_url")
                if clean:
                    touch[field] = clean
        value[key] = touch
    if isinstance(value.get("consent"), dict):
        consent_props = SCHEMA["definitions"]["consent"]["properties"]
        value["consent"] = {k: v for k, v in value["consent"].items() if k in consent_props}
        permissions = value["consent"].get("provider_permissions")
        if isinstance(permissions, dict):
            value["consent"]["provider_permissions"] = {k: v for k, v in permissions.items() if k in PROVIDERS}
    if not STRUCTURAL.is_valid(value):
        return None

    times = {key: instant(value[key]["captured_at"]) if value[key] else None for key in TOUCHES}
    times.update({key: instant(value[key]) if value[key] else None for key in ("first_visit_at", "paid_ambiguity_at")})
    consent = value["consent"]
    if (consent["policy_version"] != consent_version or not consent["updated_at"] or
        instant(consent["updated_at"]) > now or now >= consent_expiry(consent["updated_at"]) or
        not any(declared(consent, p) for p in PROVIDERS)):
        return None
    if any(at and at > now for at in times.values()):
        return None
    pairs = [("first_visit_at", k) for k in TOUCHES] + [
        ("first_touch", "last_touch"), ("last_paid_touch", "last_touch"),
        ("last_paid_touch", "paid_ambiguity_at"), ("paid_ambiguity_at", "last_touch")]
    if any(times[left] and times[right] and times[left] > times[right] for left, right in pairs):
        return None
    marker = times["paid_ambiguity_at"]
    first, last = value["first_touch"], value["last_touch"]
    if ((first and first["acquisition"] == "ambiguous_paid") or
        (last and last["acquisition"] == "ambiguous_paid" and marker != times["last_touch"])):
        return None

    for key in TOUCHES:
        touch = value[key]
        if not touch:
            continue
        ids = [field for field in IDS if field in touch]
        if any(IDS[field] != touch["provider"] for field in ids) or any(
            ord(ch) < 32 or ord(ch) == 127 or 0xD800 <= ord(ch) <= 0xDFFF
            for field in (*IDS, *UTMS) for ch in touch.get(field, "")
        ):
            return None
        if touch["acquisition"] != "paid":
            for field in UTMS:
                touch.pop(field, None)
        matching = {provider for source, medium, campaign, provider in campaigns
                    if (source, medium, campaign) == tuple(touch.get(f) for f in UTMS[:3])}
        if touch["acquisition"] == "paid":
            if matching - {touch["provider"]}:
                return None
            if marker or not declared(consent, touch["provider"]) or not (ids or matching):
                value[key] = None
        elif touch["acquisition"] != "ambiguous_paid" and consent["analytics_storage"] != "granted":
            value[key] = None
    value = trim_expired(value, now, provider_days)
    try:
        return value if len(encoded(value)) <= 32768 else None
    except (ValueError, UnicodeError):
        return None
