import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import workflow


class TestCommercial(unittest.TestCase):
    def test_graph(self):
        old = json.loads((workflow.ROOT / "replica-3packs.json").read_text())
        for profile in (workflow.qa.QA, workflow.qa.QA_E4B):
            w = workflow.build(profile)
            self.assertFalse(w["active"])
            self.assertEqual(w["name"], old["name"])
            self.assertEqual([(n["name"], n["position"], n["id"]) for n in old["nodes"]],
                             [(n["name"], n["position"], n["id"]) for n in w["nodes"][:42]])
            by_name = {n["name"]: n for n in w["nodes"]}
            self.assertEqual(len(by_name), len(w["nodes"]))
            self.assertEqual(sum(n["type"].endswith("stickyNote") for n in w["nodes"]), 14)
            for source, edges in w["connections"].items():
                self.assertFalse(by_name[source].get("disabled"))
                for branch in edges["main"]:
                    for edge in branch:
                        self.assertFalse(by_name[edge["node"]].get("disabled"))
            for n in old["nodes"]:
                if n.get("disabled"):
                    self.assertTrue(by_name[n["name"]]["disabled"])
                    self.assertFalse(by_name[n["name"]]["parameters"]["url"])
            self.assertEqual(by_name["Analyze Evidence with CT630"]["parameters"]["url"], profile["INFERENCE_URL"])
            self.assertNotIn("infra-svc01", json.dumps(w))
            self.assertNotIn("Current Query", json.dumps(w["connections"]))

    def test_person_precedes_enrichment(self):
        w = workflow.build()
        names = [n["name"] for n in w["nodes"]]
        step = "Loop Packs"
        visited = []
        while step not in visited:
            visited.append(step)
            step = w["connections"][step]["main"][1 if step=="Loop Packs" else 0][0]["node"]
        self.assertEqual(step, "Loop Packs")
        self.assertEqual([s for s in visited if s in names and s in {
            "Commercial Discovery", "Import Leads", "Split Leads", "Enrich with Places",
            "Analyze Evidence with CT630", "Render Message"}],
            ["Commercial Discovery", "Import Leads", "Split Leads", "Enrich with Places",
             "Analyze Evidence with CT630", "Render Message"])
        self.assertIn("item.lead_id!==lead.crm_id", w["nodes"][20]["parameters"]["jsCode"])
        self.assertIn("/service/people/", w["nodes"][42]["parameters"]["url"])

    def test_shared_daily_invite_cap(self):
        w = workflow.build()
        by_name = {n["name"]: n for n in w["nodes"]}
        self.assertEqual(w["nodes"][38]["name"], "Init Invite Budget")
        self.assertIn("x.invites.cap !== 10", w["nodes"][38]["parameters"]["jsCode"])
        self.assertIn("10 solicitudes/día en total", by_name["🛡️ Rate Limits"]["parameters"]["content"])
        self.assertIn("More → Connect → Add a note → Send", json.dumps(w, ensure_ascii=False))

    def test_cost_gate(self):
        w = workflow.build()
        edges = w["connections"]
        yes, no = edges["Connection accepted?"]["main"]
        self.assertEqual(yes[0]["node"], "Enrich with Places")
        self.assertEqual(no[0]["node"], "Get Template")
        self.assertEqual([src for src, node in edges.items() for branch in node["main"]
                          for link in branch if link["node"] == "Enrich with Places"], ["Connection accepted?"])
        self.assertEqual(edges["Get Lead Details"]["main"][0][0]["node"], "Connection accepted?")

    def test_packs(self):
        with self.assertRaises(SystemExit):
            workflow.build(packs="BAD")

    def test_pilot_never_enters_research_or_synthetic_import(self):
        w = workflow.build()
        by_name = {n["name"]: n for n in w["nodes"]}
        edges = w["connections"]
        synthetic, pilot = edges["Synthetic QA?"]["main"]
        self.assertEqual(synthetic[0]["node"], "Commercial Discovery")
        self.assertEqual(pilot[0]["node"], "CRM pilot status")
        self.assertEqual(edges["CRM pilot status"]["main"][0][0]["node"], "Pilot Slot Occupied?")
        self.assertEqual(edges["Pilot Slot Occupied?"]["main"][0][0]["node"], "Hybrid Discovery")
        self.assertEqual(edges["Pilot Slot Occupied?"]["main"][1][0]["node"], "Hybrid Discovery")
        self.assertEqual(by_name["Hybrid Discovery"]["onError"], "continueRegularOutput")
        self.assertEqual(edges["Hybrid Discovery"]["main"][0][0]["node"], "Delay")
        self.assertEqual(edges["Delay"]["main"][0][0]["node"], "Loop Packs")
        self.assertIn("hybrid-discover/", by_name["Hybrid Discovery"]["parameters"]["url"])
        self.assertEqual(by_name["Hybrid Discovery"]["parameters"]["method"], "POST")

    def test_auto_contract(self):
        import discovery
        node = workflow.build()["nodes"][53]["parameters"]
        self.assertIn("/people/", node["url"])
        self.assertEqual(node["method"], "POST")
        q = '(CEO OR COO) AND (servicios OR agencia) AND Barcelona'
        row = dict(title="CEO", industry="Servicios", size=12)
        self.assertTrue(discovery.matches("MOTOR", q, row))
        self.assertFalse(discovery.matches("MOTOR", q, dict(row, size=30)))
        self.assertTrue(discovery.matches("MOTOR", q.replace('Barcelona','Girona'), row))
        self.assertFalse(discovery.matches("MOTOR", q, dict(row, title="Sales")))
