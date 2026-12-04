"""Identity normalization used by the keyed web intake contract."""
import re

PROFESSIONAL_EMAIL_BLOCKLIST = set([
  'gmail.com', 'googlemail.com', 'yahoo.com', 'yahoo.es', 'hotmail.com', 'hotmail.es',
  'outlook.com', 'outlook.es', 'live.com', 'msn.com', 'icloud.com', 'me.com', 'mac.com',
  'aol.com', 'protonmail.com', 'proton.me', 'zoho.com', 'yandex.com', 'mail.com',
  'gmx.com', 'gmx.es', 'tutanota.com', 'fastmail.com', 'hey.com', 'pm.me'
])


def normalize_professional_email(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    email = value.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return None
    return None if email.split("@")[1] in PROFESSIONAL_EMAIL_BLOCKLIST else email


def normalize_spanish_phone(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    digits = re.sub(r"[\s()-]", "", value)
    digits = re.sub(r"^(?:\+34|0034)", "", digits)
    return "+34" + digits if re.fullmatch(r"[6789][0-9]{8}", digits) else None
