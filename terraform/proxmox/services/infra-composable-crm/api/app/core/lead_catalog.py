"""Validate the canonical catalog before a keyed intake writes to the database."""
import json
from pathlib import Path

CATALOG = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))


def invalid_catalog_field(req):
    form = req.form
    service = form.servicio_relacionado.strip() or "No lo tengo claro"
    variant = CATALOG["details"].get(service)
    if service != "No lo tengo claro" and variant is None:
        return "servicio"
    form.servicio_relacionado = service
    for target, attribute, catalog, field in (
        (req, "company_size", "sizes", "numeroEmpleados"),
        (form, "urgencia", "urgency", "urgencia"),
        (form, "como_nos_conociste", "sources", "comoNosConociste"),
        (req.utm, "ads_platform", "platforms", "ads_platform"),
    ):
        if target is None:
            continue
        raw = getattr(target, attribute)
        if raw is not None:
            value = raw.strip() or None
            if value is not None and value not in CATALOG[catalog]:
                return field
            setattr(target, attribute, value)

    for candidate in CATALOG["details"].values():
        key = candidate["field"]
        detail = getattr(form, key)
        if detail is None:
            continue
        value = detail.strip() or None
        if value is not None and (candidate != variant or candidate["options"] is not None and value not in candidate["options"]):
            return "preguntaExtra"
        setattr(form, key, value)
    return None
