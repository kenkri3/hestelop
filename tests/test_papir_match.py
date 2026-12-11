import unittest

from hestelop.papir import _match_record


class TestMatch(unittest.TestCase):
    def setUp(self):
        self.records = [
            {"runde": "forus:2026-12-12:V65", "produkt": "V65", "status": "frosset"},
            {"runde": "jarlsberg:2026-12-14:V65", "produkt": "V65", "status": "frosset"},
        ]

    def test_matcher_riktig_dato(self):
        rec = _match_record(self.records, "JA_NR_2026-12-14", "V65")
        self.assertEqual(rec["runde"], "jarlsberg:2026-12-14:V65")

    def test_ukjent_dato_gir_none(self):
        self.assertIsNone(_match_record(self.records, "BJ_NR_2026-12-20", "V65"))

    def test_avregnet_hoppes_over(self):
        self.records[0]["status"] = "avregnet"
        self.assertIsNone(_match_record(self.records, "FO_NR_2026-12-12", "V65"))


if __name__ == "__main__":
    unittest.main()
