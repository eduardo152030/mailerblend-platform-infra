import unittest
import hybrid_discovery


class HybridDiscoveryTest(unittest.TestCase):
    def test_extract_leader_name_first(self):
        text = "Romuald Fons, fundador de BIGSEO y consultor internacional en marketing en Barcelona."
        self.assertEqual(hybrid_discovery.extract_leader("MOTOR", "BIGSEO", text), ("Romuald Fons", "Fundador"))

    def test_extract_leader_role_first(self):
        text = "Nuestra fundadora y CEO, Álex Romero, lidera la estrategia de la agencia en Barcelona."
        self.assertEqual(hybrid_discovery.extract_leader("MOTOR", "The Bloom", text), ("Álex Romero", "CEO"))

    def test_extract_candidates_from_direct_linkedin(self):
        rows = [{
            "url": "https://es.linkedin.com/in/lucia-fernandez-abogada",
            "title": "Lucía Fernández - Socia Directora en Despacho Ejemplo | LinkedIn",
            "description": "Socia directora de despacho de abogados en Barcelona.",
        }]
        found = hybrid_discovery.extract_candidates("GUARDIAN", "q", rows, {"despachoejemplo.es"})
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["linkedin_url"], "https://www.linkedin.com/in/lucia-fernandez-abogada")


if __name__ == "__main__":
    unittest.main()
