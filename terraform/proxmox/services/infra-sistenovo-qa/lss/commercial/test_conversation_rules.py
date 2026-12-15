import datetime
import unittest
from zoneinfo import ZoneInfo
import conversation_rules as cr

MADRID = ZoneInfo("Europe/Madrid")


class ConversationRulesTest(unittest.TestCase):
    def test_windows_madrid_mon_fri(self):
        self.assertTrue(cr.in_commercial_window(datetime.datetime(2026, 12, 15, 9, 30, tzinfo=MADRID)))
        self.assertFalse(cr.in_commercial_window(datetime.datetime(2026, 12, 15, 12, 0, tzinfo=MADRID)))
        self.assertTrue(cr.in_commercial_window(datetime.datetime(2026, 12, 15, 16, 15, tzinfo=MADRID)))
        self.assertFalse(cr.in_commercial_window(datetime.datetime(2026, 12, 15, 18, 0, tzinfo=MADRID)))
        self.assertFalse(cr.in_commercial_window(datetime.datetime(2026, 12, 19, 10, 0, tzinfo=MADRID)))

    def test_five_minute_cooldown(self):
        now = datetime.datetime(2026, 12, 15, 9, 0, tzinfo=datetime.timezone.utc)
        self.assertEqual(cr.cooldown_remaining(None, now), 0)
        self.assertEqual(cr.cooldown_remaining(now - datetime.timedelta(minutes=4, seconds=50), now), 10)
        self.assertEqual(cr.cooldown_remaining(now - datetime.timedelta(minutes=4, seconds=59, milliseconds=900), now), 1)
        self.assertEqual(cr.cooldown_remaining(now - datetime.timedelta(minutes=5), now), 0)

    def test_disinterest_and_intent(self):
        self.assertTrue(cr.is_disinterest("Hola, no me interesa, gracias"))
        self.assertTrue(cr.is_disinterest("Please unsubscribe me"))
        self.assertFalse(cr.is_disinterest("¿Tenemos una reunión la semana que viene?"))
        self.assertTrue(cr.has_buying_intent("¿Podemos agendar una reunión para ver un presupuesto?"))
        self.assertFalse(cr.has_buying_intent("Gracias por conectar"))


if __name__ == "__main__":
    unittest.main()


class NegationTest(unittest.TestCase):
    def test_no_gracias_no_reunion_is_disinterest_not_intent(self):
        text = "No, gracias. No quiero una reunión"
        self.assertTrue(cr.is_disinterest(text))
        self.assertFalse(cr.has_buying_intent(text))
