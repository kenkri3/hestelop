import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hestelop import papir


def canned_result():
    winners = {str(i): [{"place": 1, "startNumber": n}]
               for i, n in enumerate([9, 5, 5, 2, 4, 9], start=1)}
    ranks = {str(i): [{"rank": {"V65": i}}] for i in range(1, 7)}
    return {
        "raceWinners": winners,
        "vGameWinnerRanks": ranks,
        "vGameProgress": {"6": {"value": {"V65": 25887}, "numberOfSystems": {"V65": 40}}},
    }


def rec(system):
    return {"runde": "jarlsberg:2026-12-10:V65", "produkt": "V65", "status": "frosset",
            "innsats_simulert_kr": 48.0, "system": system}


class TestSettle(unittest.TestCase):
    def _setup_log(self, folder, records):
        log = Path(folder) / "papirhandel.jsonl"
        log.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
        return log

    def test_fulltreff_gir_utbetaling(self):
        with tempfile.TemporaryDirectory() as td:
            log = self._setup_log(td, [rec({"1": [9], "2": [5], "3": [5],
                                            "4": [2], "5": [4], "6": [9]})])
            with patch.object(papir, "PAPIR_LOG", log), \
                 patch.object(papir.rikstoto, "get_json",
                              return_value={"result": canned_result()}):
                out = papir.settle("JA_NR_2026-12-10", "V65")
            self.assertTrue(out["treff"])
            # Vi spiller V6: 6 rette betaler det dobbelte av V65s 6-rett-utbetaling.
            self.assertEqual(out["utbetaling_simulert_kr"], 51774.0)
            self.assertEqual(out["status"], "avregnet")
            self.assertEqual(out["produkt_vinnere"], [9, 5, 5, 2, 4, 9])

    def test_bom_gir_null(self):
        with tempfile.TemporaryDirectory() as td:
            log = self._setup_log(td, [rec({"1": [1], "2": [1], "3": [1],
                                            "4": [1], "5": [1], "6": [1]})])
            with patch.object(papir, "PAPIR_LOG", log), \
                 patch.object(papir.rikstoto, "get_json",
                              return_value={"result": canned_result()}):
                out = papir.settle("JA_NR_2026-12-10", "V65")
            self.assertFalse(out["treff"])
            self.assertEqual(out["utbetaling_simulert_kr"], 0.0)

    def test_guard_uten_vinnere(self):
        with tempfile.TemporaryDirectory() as td:
            log = self._setup_log(td, [rec({"1": [9]})])
            with patch.object(papir, "PAPIR_LOG", log), \
                 patch.object(papir.rikstoto, "get_json",
                              return_value={"result": {"raceWinners": {}}}):
                with self.assertRaises(SystemExit):
                    papir.settle("JA_NR_2026-12-10", "V65")

    def test_to_armer_avregnes_hver_for_seg(self):
        vinnende = {"1": [9], "2": [5], "3": [5], "4": [2], "5": [4], "6": [9]}
        tapende = {"1": [1], "2": [1], "3": [1], "4": [1], "5": [1], "6": [1]}
        r = rec(vinnende)
        r["armer"] = {
            "marked": {"system": vinnende, "innsats_simulert_kr": 48.0},
            "form": {"system": tapende, "innsats_simulert_kr": 48.0},
        }
        with tempfile.TemporaryDirectory() as td:
            log = self._setup_log(td, [r])
            with patch.object(papir, "PAPIR_LOG", log), \
                 patch.object(papir.rikstoto, "get_json",
                              return_value={"result": canned_result()}):
                out = papir.settle("JA_NR_2026-12-10", "V65")
            self.assertTrue(out["armer"]["marked"]["treff"])
            # V6: 6 rette betaler 2 x V65s 6-rett-utbetaling.
            self.assertEqual(out["armer"]["marked"]["utbetaling_simulert_kr"], 51774.0)
            self.assertFalse(out["armer"]["form"]["treff"])
            self.assertEqual(out["armer"]["form"]["utbetaling_simulert_kr"], 0.0)
            # Toppen av recorden følger primærmodellen (marked).
            self.assertTrue(out["treff"])


if __name__ == "__main__":
    unittest.main()
