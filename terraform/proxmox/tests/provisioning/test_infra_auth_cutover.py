"""Regression checks for the phase #188 proxy renderer."""
import hashlib
from pathlib import Path
import runpy
import unittest


CUTOVER = runpy.run_path(str(Path(__file__).resolve().parents[2] / "scripts/infra-auth/cutover-188.py"))
ROUTES = CUTOVER["ROUTES"]
SOURCE = CUTOVER["SOURCE"]
DESTINATION = "192.168.1.75:18090"


def vhost():
    return "server {\n" + "".join(
        f"  location = /auth/v1/{name} {{\n"
        f"    proxy_pass http://{SOURCE}/{name};\n"
        "  }\n"
        for name in ROUTES
    ) + "  location / { return 418; }\n}\n"


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


class ProxyCandidateTest(unittest.TestCase):
    def test_exact_five_upstreams_change(self):
        original = vhost()
        rendered = CUTOVER["render"](original, digest(original), DESTINATION, False)
        self.assertEqual(rendered.replace(DESTINATION, SOURCE), original)

    def test_freeze_changes_only_five_proxy_directives(self):
        original = vhost()
        frozen = CUTOVER["render"](original, digest(original), DESTINATION, True)
        self.assertEqual(frozen.count("return 503;"), 5)
        self.assertIn("location / { return 418; }", frozen)
        self.assertNotIn(SOURCE, frozen)

    def test_refuses_stale_hash_and_misplaced_proxy(self):
        original = vhost()
        with self.assertRaises(ValueError):
            CUTOVER["render"](original, "wrong", DESTINATION, False)
        misplaced = original.replace(
            f"    proxy_pass http://{SOURCE}/token;\n  }}",
            f"  }}\n  proxy_pass http://{SOURCE}/token;",
        )
        with self.assertRaises(ValueError):
            CUTOVER["render"](misplaced, digest(misplaced), DESTINATION, False)


if __name__ == "__main__":
    unittest.main()
