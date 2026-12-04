"""Manual import formats. Destination fields are mapped by the operator."""
import csv
from datetime import timezone
from decimal import Decimal
import hashlib
import io
import re


VERSION = "manual-v1"
HEADERS = {
    "google": ("Conversion Name", "Conversion Time", "Conversion Value", "Conversion Currency",
               "Order ID", "GCLID", "Email"),
    "microsoft": ("Microsoft Click ID", "Conversion Name", "Conversion Time",
                  "Conversion Value", "Conversion Currency"),
}


def google_email(email: str) -> str:
    """Manual Data Manager file rules retain plus tags, including for Gmail."""
    local, separator, domain = email.strip().lower().partition("@")
    if not separator or not local or not domain or "@" in domain or any(c.isspace() for c in local + domain):
        raise ValueError("Invalid address")
    if domain in {"gmail.com", "googlemail.com"}:
        local = local.replace(".", "")
    if not local:
        raise ValueError("Invalid address")
    return hashlib.sha256(f"{local}@{domain}".encode("utf-8")).hexdigest()


def serialize(provider, items, *, synthetic=True) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(HEADERS[provider])
    for row in items:
        name = row["destination_name"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,99}", name):
            raise ValueError("Unsafe conversion name")
        amount = row["conversion_value"]
        currency = row["currency"] if amount is not None else ""
        if amount is not None and (
            not isinstance(amount, Decimal) or not amount.is_finite() or amount < 0
            or not re.fullmatch(r"[A-Z]{3}", currency or "")
        ):
            raise ValueError("Invalid conversion value")
        value = format(amount, "f") if amount is not None else ""
        at = row["conversion_time"].astimezone(timezone.utc)
        common = (name, at.strftime("%Y-%m-%d %H:%M:%S+0000"), value, currency)
        if provider == "google":
            gclid = row.get("gclid") or ""
            if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,254}", gclid)
                    or gclid.startswith("TEST_") != synthetic):
                gclid = ""
            writer.writerow((*common, str(row["id"]), gclid, google_email(row["original_email"])))
        else:
            click = row["msclkid"]
            if not re.fullmatch(r"[A-Fa-f0-9]{32}", click):
                raise ValueError("Invalid Microsoft click ID")
            writer.writerow((click, *common))
    return output.getvalue().encode("utf-8")
