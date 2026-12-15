import json
import tempfile
from pathlib import Path
import unittest
from unittest import mock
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
            "title": "Lucía Fernández - Socia Directora en Martínez Asociados | LinkedIn",
            "description": "Socia directora de despacho de abogados en Barcelona.",
        }]
        found = hybrid_discovery.extract_candidates("GUARDIAN", "q", rows, {"despachoejemplo.es"})
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["linkedin_url"], "https://www.linkedin.com/in/lucia-fernandez-abogada")


if __name__ == "__main__":
    unittest.main()

class StrictValidationTest(unittest.TestCase):
    def test_rejects_embedded_or_http_linkedin_urls(self):
        self.assertIsNone(hybrid_discovery._parse_linkedin("http://linkedin.com/in/test-user"))
        self.assertIsNone(hybrid_discovery._parse_linkedin("https://evil.example/?next=https://linkedin.com/in/test-user"))
        self.assertIsNone(hybrid_discovery._parse_linkedin("https://linkedin.com/company/test-co"))
        self.assertEqual(hybrid_discovery._parse_linkedin("https://es.linkedin.com/in/test-user/"), "test-user")

    def test_rejects_candidate_without_valid_company(self):
        with unittest.mock.patch.object(hybrid_discovery, "_query_rotation", return_value=["q1"]), \
             unittest.mock.patch.object(hybrid_discovery, "_record_queries"), \
             unittest.mock.patch.object(hybrid_discovery, "brave_search", return_value=([
                 {"url": "https://www.linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO | LinkedIn", "description": "CEO en Barcelona"},
             ], False)), unittest.mock.patch.object(hybrid_discovery, "places_search", return_value=([], False, "")):
            found, _ = hybrid_discovery.discover_pack("MOTOR", "q", "k", None)
        self.assertEqual(found, [])


class KbParsingTest(unittest.TestCase):
    def test_parses_uppercase_and_from_kb_query(self):
        c = hybrid_discovery.parse_kb_criteria(
            "GUARDIAN", "(gerente OR fundador OR fundadora OR socio OR socia OR directora) AND (clínica OR despacho OR abogados OR pyme) AND Barcelona")
        self.assertEqual(c["roles"][:2], ["gerente", "fundador"])
        self.assertEqual(c["sectors"][:2], ["clínica", "despacho"])
        self.assertEqual(c["location"], "Barcelona")

    def test_rejects_sector_names_as_company(self):
        for bad in ("Clínica", "Despacho", "Abogados", "Logística", "Agencia", "CEO"):
            self.assertIsNone(hybrid_discovery._valid_company(bad), bad)


class RegressionCodexTest(unittest.TestCase):
    def test_assistant_to_ceo_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - Asistente del CEO - Agencia de Marketing | LinkedIn",
                 "description": "Agencia de marketing en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (agencia) AND Barcelona", rows), [])

    def test_girona_expansion_accepted_by_matches(self):
        from discovery import matches
        row = {"title": "Gerente", "industry": "logística", "size": None}
        self.assertTrue(matches("FORTALEZA", "(CEO OR gerente) AND (logística) AND Girona", row))


class RegressionRound4Test(unittest.TestCase):
    def test_assistant_to_ceo_with_real_company_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - Asistente del CEO - Acme | LinkedIn",
                 "description": "Asistente del CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows), [])

    def test_generic_domain_word_does_not_match(self):
        self.assertFalse(hybrid_discovery._company_matches("Acme Digital", "Otra Digital", "https://digital.es"))
        self.assertTrue(hybrid_discovery._company_matches("Rumbo180", "Rumbo180", "https://rumbo180.es"))


class MultiwordRoleTest(unittest.TestCase):
    def test_director_de_operaciones_preferred_over_director(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - Director de Operaciones - Acme | LinkedIn",
                 "description": "Agencia de servicios en Barcelona"}]
        found = hybrid_discovery.extract_candidates("MOTOR", '(CEO OR "director de operaciones") AND (agencia OR servicios) AND Barcelona', rows)
        self.assertEqual(found[0]["title"], "Director de operaciones")


class RegressionRound6Test(unittest.TestCase):
    def test_company_with_ceo_in_name_and_ex_ceo_rejected(self):
        q = '(CEO) AND (agencia OR servicios OR marketing) AND Barcelona'
        for title in ("Ana Pérez - Comercial - CEO Consulting | LinkedIn", "Ana Pérez - Ex CEO - Acme | LinkedIn"):
            rows = [{"url": "https://linkedin.com/in/ana-perez", "title": title, "description": "Agencia en Barcelona"}]
            self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", q, rows), [], title)

    def test_compound_sector_company_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Agencia de publicidad | LinkedIn",
                 "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (agencia) AND Barcelona", rows), [])


class GenericPrefixCompanyTest(unittest.TestCase):
    def test_agencia_de_viajes_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Agencia de viajes | LinkedIn",
                 "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (agencia OR servicios) AND Barcelona", rows), [])


class GenericLocationCompanyTest(unittest.TestCase):
    def test_servicios_financieros_and_barcelona_rejected(self):
        for company in ("Servicios financieros", "Barcelona"):
            rows = [{"url": "https://linkedin.com/in/ana-perez", "title": f"Ana Pérez - CEO - {company} | LinkedIn", "description": "CEO en Barcelona"}]
            self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows), [], company)


class RegressionRound8Test(unittest.TestCase):
    def test_servicios_informaticos_and_short_slug_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Servicios informáticos | LinkedIn", "description": "Agencia en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows), [])
        short = [{"url": "https://linkedin.com/in/otro-perfil", "title": "Li Wu Ho - CEO - Acme | LinkedIn", "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", short), [])

    def test_matches_rejects_unapproved_city(self):
        from discovery import matches
        self.assertFalse(matches("MOTOR", "(CEO) AND (servicios) AND Madrid", {"title": "CEO", "industry": "servicios", "size": 12}))


class RegressionRound10Test(unittest.TestCase):
    def test_adjunta_ceo_and_servicios_limpieza_rejected(self):
        q = "(CEO) AND (agencia OR servicios) AND Barcelona"
        for title in ("Ana Pérez - Adjunta al CEO - Acme | LinkedIn", "Ana Pérez - CEO - Servicios de limpieza | LinkedIn"):
            rows = [{"url": "https://linkedin.com/in/ana-perez", "title": title, "description": "Agencia en Barcelona"}]
            self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", q, rows), [], title)


class RegressionRound13Test(unittest.TestCase):
    def test_surname_only_slug_and_direccion_de_operaciones(self):
        rows = [{"url": "https://linkedin.com/in/juan-perez", "title": "Li Pérez - CEO - Acme | LinkedIn", "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows), [])
        ok = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - Dirección de operaciones - Acme | LinkedIn", "description": "Agencia en Barcelona"}]
        found = hybrid_discovery.extract_candidates("MOTOR", '(CEO OR "director de operaciones") AND (agencia OR servicios) AND Barcelona', ok)
        self.assertEqual(len(found), 1)
        from discovery import matches
        self.assertTrue(matches("MOTOR", '(CEO OR "director de operaciones") AND (agencia OR servicios) AND Barcelona', found[0]))

    def test_servicios_de_ingenieria_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Servicios de ingeniería | LinkedIn", "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows), [])


class RegressionRound15Test(unittest.TestCase):
    def test_arquitectura_and_cross_company_merge_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Servicios de arquitectura | LinkedIn", "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows), [])
        self.assertFalse(hybrid_discovery._company_matches("Acme", "Beta", "https://beta.example"))

    def test_plural_kb_sector_accepted(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Solaria | LinkedIn", "description": "CEO de energía renovable en Barcelona"}]
        found = hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (energías renovables) AND Barcelona", rows)
        self.assertEqual(len(found), 1)


class RefreshHostTest(unittest.TestCase):
    def test_refresh_host_end_to_end_with_mocks(self):
        import io
        with unittest.mock.patch.object(hybrid_discovery.socket, "gethostname", return_value="infra-sistenovo-qa"), \
             unittest.mock.patch.object(hybrid_discovery, "_read_env", return_value={"BRAVE_SEARCH_API_KEY": "k"}), \
             unittest.mock.patch.object(hybrid_discovery.subprocess, "check_output", side_effect=[
                 json.dumps({"pack": "MOTOR", "query": "(CEO) AND (agencia) AND Barcelona", "icp_roles": "Gerencia"}) + "\n",
                 "1\n"]), \
             unittest.mock.patch.object(hybrid_discovery, "discover_pack", return_value=([], {})), \
             unittest.mock.patch.object(hybrid_discovery, "dispatch_owner_notifications", return_value=0), \
             unittest.mock.patch.object(hybrid_discovery.Path, "exists", return_value=False), \
             unittest.mock.patch.object(hybrid_discovery.Path, "mkdir"), \
             unittest.mock.patch.object(hybrid_discovery.Path, "write_text"), \
             unittest.mock.patch.object(hybrid_discovery.os, "replace"):
            with unittest.mock.patch("sys.stdout", new=io.StringIO()):
                hybrid_discovery.refresh_host()

    def test_traduccion_and_asesora_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - Asesora del CEO - Servicios de traducción | LinkedIn", "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows), [])


class SingularSectorCompanyTest(unittest.TestCase):
    def test_restaurante_rejected_for_restaurantes_kb_sector(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Restaurante", "description": "Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) and (restaurantes or servicios) and Barcelona", rows), [])


class RegressionRound17Test(unittest.TestCase):
    def test_office_manager_of_ceo_and_shared_domain_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - Responsable de oficina del CEO - Acme | LinkedIn", "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows), [])
        self.assertFalse(hybrid_discovery._company_matches("Wordpress", "Beta", "https://wordpress.com/beta"))


class RegressionRound18Test(unittest.TestCase):
    def test_comercio_electronico_rejected(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Comercio electrónico", "description": "CEO en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO OR COO) AND (agencia OR servicios OR marketing) AND Barcelona", rows), [])


class RegressionRound19Test(unittest.TestCase):
    def test_desc_assistant_sector_servicios_and_subdomain_shared(self):
        rows = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - Acme | LinkedIn", "description": "Asistente del CEO de Acme | Agencia en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (agencia OR servicios) AND Barcelona", rows), [])
        rows2 = [{"url": "https://linkedin.com/in/ana-perez", "title": "Ana Pérez - CEO - Sector servicios", "description": "Agencia en Barcelona"}]
        self.assertEqual(hybrid_discovery.extract_candidates("MOTOR", "(CEO) AND (servicios) AND Barcelona", rows2), [])
        self.assertFalse(hybrid_discovery._company_matches("Acme", "Beta", "https://acme.wordpress.com"))


class EvaDispatchTest(unittest.TestCase):
    def test_dispatch_marks_delivered_without_exposing_key(self):
        calls = []
        class Resp:
            def __enter__(self): return self
            def __exit__(self, *a): pass
            def read(self): return json.dumps({"notification": {"notification_id": "n-1"}}).encode()
        with unittest.mock.patch.object(hybrid_discovery.subprocess, "check_output", side_effect=[
                'AGENT_NOTIFICATIONS_AGENT_KEYS={"mac-ai": "secret-qa"}\n',
                json.dumps({"id": "11111111-1111-1111-1111-111111111111", "lead_id": "l-1", "intent": "BUYING_INTENT"}) + "\n"]), \
             unittest.mock.patch.object(hybrid_discovery._OPENER, "open", return_value=Resp()), \
             unittest.mock.patch.object(hybrid_discovery.subprocess, "run", side_effect=lambda *a, **k: calls.append((a, k))):
            n = hybrid_discovery.dispatch_owner_notifications()
        self.assertEqual(n, 1)
        self.assertEqual(len(calls), 1)
