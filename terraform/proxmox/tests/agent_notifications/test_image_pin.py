import pathlib
import sys
import unittest
from unittest.mock import patch

API = pathlib.Path(__file__).resolve().parents[2] / "services/infra-eva-assistant-bot/compose/api"
sys.path.insert(0, str(API))
from agent_notifications.security import require_pinned_image_if_configured


class ImagePinTests(unittest.TestCase):
    def test_latest_rejected_when_pin_required(self):
        with patch.dict("os.environ", {"AGENT_NOTIFICATIONS_REQUIRE_PINNED_IMAGE": "true", "EVA_BACKEND_IMAGE": "eva-backend:latest"}, clear=True):
            with self.assertRaises(RuntimeError):
                require_pinned_image_if_configured()

    def test_full_sha_and_disabled_qa_mode(self):
        reference = "eva-backend:sha-" + "a" * 40
        with patch.dict("os.environ", {"AGENT_NOTIFICATIONS_REQUIRE_PINNED_IMAGE": "true", "EVA_BACKEND_IMAGE": reference}, clear=True):
            require_pinned_image_if_configured()
        with patch.dict("os.environ", {"AGENT_NOTIFICATIONS_REQUIRE_PINNED_IMAGE": "false", "EVA_BACKEND_IMAGE": "eva-backend:latest"}, clear=True):
            require_pinned_image_if_configured()


if __name__ == "__main__":
    unittest.main()
