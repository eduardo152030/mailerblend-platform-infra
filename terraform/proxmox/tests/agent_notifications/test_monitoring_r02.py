import pathlib
import sys
import unittest

API = pathlib.Path(__file__).resolve().parents[2] / "services/infra-eva-assistant-bot/compose/api"
sys.path.insert(0, str(API))
from agent_notifications.security import AuthError, Settings, authenticate_monitoring


class MonitoringAuthTests(unittest.TestCase):
    def settings(self):
        return Settings(True, "full-gateway", "metrics-only", {"codex": "agent"}, "owner")

    def test_metrics_only_credential_required(self):
        authenticate_monitoring(self.settings(), "Bearer metrics-only")
        for authorization in ("Bearer full-gateway", "X-EVA-Agent-Gateway: metrics-only", "Bearer invalid"):
            with self.assertRaises(AuthError):
                authenticate_monitoring(self.settings(), authorization)

    def test_scrape_and_alert_semantics(self):
        root = pathlib.Path(__file__).resolve().parents[2]
        scrape = (root / "services/infra-prom/config/scrapes/agent-notifications.yml").read_text()
        rules = (root / "services/infra-prom/config/rules/agent-notifications.yml").read_text()
        self.assertIn("type: Bearer", scrape)
        self.assertIn("eva-agent-notifications-monitoring", scrape)
        self.assertNotIn("eva-agent-notifications-gateway", scrape)
        self.assertIn("EvaAgentNotificationsScrapeDown", rules)
        self.assertNotIn("increase(eva_agent_notifications_failed", rules)
        self.assertNotIn("increase(eva_agent_notifications_delivery_unknown", rules)


if __name__ == "__main__":
    unittest.main()
