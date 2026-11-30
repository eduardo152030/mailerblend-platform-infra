"""Snapshot current Sistenovo triage rules without invoking ingestion."""
import unittest

from app.routers.v1.intake import LeadIntakeRequest, compute_triage


def score(service="No lo tengo claro", length=79, **fields):
    urgency = fields.pop("urgencia", None)
    return compute_triage(LeadIntakeRequest(
        nombre="QA",
        email="scoring-qa@example.com",
        form={"servicio_relacionado": service, "mensaje": "x" * length, "urgencia": urgency},
        **fields,
    ))


class IntakeScoringTests(unittest.TestCase):
    def test_adjacent_reachable_values_around_each_threshold(self):
        basic = {"gdpr_consent": True, "company_name": "QA"}
        scenarios = [
            (score("Infraestructura gestionada"), (15, "Unqualified", "Baja", "NO_ACTION", 5)),
            (score("Cloud y DevOps"), (20, "Cold", "Media", "FOLLOW_UP", 20)),
            (score("Cloud y DevOps", **basic), (30, "Cold", "Media", "FOLLOW_UP", 20)),
            (score("Infraestructura gestionada", 80, **basic), (35, "Warm", "Media", "FOLLOW_UP", 45)),
            (score("Cloud y DevOps", 200, **basic), (50, "Warm", "Media", "FOLLOW_UP", 45)),
            (score("Cloud y DevOps", 80, cargo="CEO", **basic), (55, "Hot", "Alta", "BOOK_MEETING", 70)),
        ]
        keys = ("score", "lead_tag", "prioridad", "next_action", "probabilidad")
        for result, expected in scenarios:
            with self.subTest(score=expected[0]):
                self.assertEqual(tuple(result[key] for key in keys), expected)
                self.assertEqual(sum(result["breakdown"].values()), result["score"])

    def test_message_cutoffs_and_qualified_override(self):
        for length, points, tag in [
            (79, 0, "Cold"), (80, 10, "Cold"), (199, 10, "Cold"),
            (200, 20, "Warm"), (249, 20, "Warm"), (250, 20, "Qualified"),
        ]:
            with self.subTest(length=length):
                result = score("Cloud y DevOps", length)
                self.assertEqual(result["breakdown"].get("message_detail", 0), points)
                self.assertEqual(result["lead_tag"], tag)

    def test_each_click_identifier_can_promote_warm_but_not_cold(self):
        for field in ("gclid", "msclkid", "li_fat_id", "fbclid"):
            with self.subTest(field=field):
                utm = {field: "qa-click"}
                low = score("Desarrollo web y software a medida", utm=utm)
                self.assertEqual(low["lead_tag"], "Cold")
                result = score("Cloud y DevOps", 80, utm=utm)
                self.assertEqual(result["breakdown"]["click_id_present"], 10)
                self.assertEqual(result["lead_tag"], "Qualified")

    def test_urgency_weights_and_high_urgency_override(self):
        for value, points in [
            ("Lo antes posible", 20), ("Durante este mes", 15),
            ("En los próximos 2-3 meses", 5), ("Aún no lo sé", 0), (None, 0),
        ]:
            with self.subTest(value=value):
                result = score("Cloud y DevOps", urgencia=value)
                self.assertEqual(result["breakdown"]["urgencia"], points)
                if points >= 15:
                    self.assertEqual(result["lead_tag"], "Warm")
                    self.assertEqual(result["prioridad"], "Alta")
                    self.assertEqual(result["next_action"], "BOOK_MEETING")
                    self.assertEqual(result["probabilidad"], 75)
