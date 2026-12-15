import unittest
from unittest.mock import patch
from pathlib import Path
import json
import enrichment_workflow as ew

REPLICA = Path(__file__).resolve().parents[1] / "workflows" / "replica-3packs.json"


class EnrichmentWorkflowTest(unittest.TestCase):
    def test_schedule_and_acceptance_gate(self):
        replica = json.loads(REPLICA.read_text())
        with patch.object(ew, "ROOT", REPLICA.parent), patch.object(ew.qa, "QA", {"PLACES_URL": "x"}):
            w = ew.build()
        self.assertFalse(w["active"])
        self.assertEqual(w["settings"]["timezone"], "Europe/Madrid")
        sched = w["nodes"][0]["parameters"]["rule"]["interval"][0]["expression"]
        self.assertEqual(sched, "*/15 9-10,15-17 * * 1-5")
        urls = [n["parameters"]["url"] for n in w["nodes"] if n["type"].endswith("httpRequest")]
        self.assertIn("enrichment-queue", urls[0])
        self.assertTrue(any("conversation-check" in u for u in urls))
        self.assertTrue(any("conversation-queue" in u for u in urls))
        self.assertTrue(any("owner-notification" in u for u in urls))
        for n in w["nodes"]:
            if n["type"].endswith("httpRequest"):
                self.assertEqual(n["parameters"]["genericAuthType"], "httpHeaderAuth")
        self.assertTrue(any(n["type"].endswith("splitOut") for n in w["nodes"]))


if __name__ == "__main__":
    unittest.main()


class GraphReachabilityTest(unittest.TestCase):
    def test_all_nodes_reachable_from_schedule(self):
        from collections import deque
        replica = json.loads(REPLICA.read_text())
        with patch.object(ew, "ROOT", REPLICA.parent), patch.object(ew.qa, "QA", {"PLACES_URL": "x"}):
            w = ew.build()
        seen = set()
        q = deque([w["nodes"][0]["name"]])
        while q:
            cur = q.popleft()
            if cur in seen:
                continue
            seen.add(cur)
            for out in w["connections"].get(cur, {}).get("main", []):
                for edge in out:
                    q.append(edge["node"])
        self.assertEqual(seen, {n["name"] for n in w["nodes"]})
