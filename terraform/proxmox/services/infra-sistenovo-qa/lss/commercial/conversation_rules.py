"""Deterministic conversation guards for Lead Enrichment & Conversation (QA)."""
import datetime
import math
import re
import unicodedata
from zoneinfo import ZoneInfo

MADRID = ZoneInfo("Europe/Madrid")
MIN_REPLY_GAP = datetime.timedelta(minutes=5)

DISINTEREST_PATTERNS = (
    r"no me interesa", r"no estoy interesad", r"no nos interesa", r"darse de baja",
    r"darme de baja", r"\bstop\b", r"unsubscribe", r"no contactar", r"no gracias",
    r"dejad de escribir", r"eliminar mis datos",
)
BUYING_INTENT_PATTERNS = (
    r"\breuni[oó]n\b", r"\bllamad[oa]\b", r"\bvideollamada\b", r"\bagendar\b",
    r"\bpresupuesto\b", r"\bpropuesta\b", r"cu[aá]nto cuesta", r"\bprecio\b",
    r"\btarifa\b", r"\bdemo\b", r"\bcontratar\b", r"\binteresad[oa]\b", r"\bcontrato\b",
)


def _norm(text: str) -> str:
    norm = "".join(c for c in unicodedata.normalize("NFD", (text or "").casefold()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", norm))


def in_commercial_window(now: datetime.datetime | None = None) -> bool:
    current = (now or datetime.datetime.now(MADRID)).astimezone(MADRID)
    if current.weekday() >= 5:
        return False
    minutes = current.hour * 60 + current.minute
    return (9 * 60 <= minutes < 11 * 60) or (15 * 60 <= minutes < 18 * 60)


def cooldown_remaining(last_message_at: datetime.datetime | None, now: datetime.datetime | None = None) -> int:
    if last_message_at is None:
        return 0
    current = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(datetime.timezone.utc)
    elapsed = current - last_message_at.astimezone(datetime.timezone.utc)
    remaining = MIN_REPLY_GAP - elapsed
    return max(0, math.ceil(remaining.total_seconds()))


def is_disinterest(text: str) -> bool:
    norm = _norm(text)
    return any(re.search(p, norm) for p in DISINTEREST_PATTERNS)


def has_buying_intent(text: str) -> bool:
    norm = _norm(text)
    if is_disinterest(text) or re.search(r"\b(no quiero|no necesitamos|no nos hace falta|pasamos de|sin reunion)\b", norm):
        return False
    return any(re.search(p, norm) for p in BUYING_INTENT_PATTERNS)
