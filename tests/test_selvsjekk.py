import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from hestelop import papir
from hestelop.papir import write_lookup_tables

ROOT = Path(__file__).resolve().parents[1]
MODELL = ROOT / "models" / "modell.pkl"


def canned_starters():
    out = []
    for leg in (1, 2):
        for nr in (1, 2, 3):
            out.append(
                {
                    "leg": leg,
                    "startnummer": nr,
                    "navn": f"TESTHEST {leg}{nr}",
                    "kusk": "Ola Nordmann",
                    "odds": 2.0 * nr,
                    "pool_pct": 50.0 / nr,
                    "dist_m": 2140,
                    "auto_start": 1,
                    "siste5_forste_plass": 3,
                }
            )
    return out


class TestSelvsjekk(unittest.TestCase):
    def _mini_history(self, folder: Path) -> Path:
        df = pd.DataFrame(
            [
                {
                    "hest_reg": "R1", "hest_navn": f"TESTHEST {leg}{nr}",
                    "kusk_id": "K1", "kusk_navn": "Ola Nordmann (T)", "kaldblods": 0,
                    "hest_prev_starts": 5, "hest_win_rate": 0.2,
                    "hest_siste5_plass": 3.0, "dager_siden_siste": 20.0,
                    "kusk_prev_starts": 50, "kusk_win_rate": 0.15,
                }
                for leg in (1, 2)
                for nr in (1, 2, 3)
            ]
        )
        starter = folder / "starter.csv"
        df.to_csv(starter, index=False)
        write_lookup_tables(starter, folder)
        return starter

    def test_lokal_kan_laste_modellen(self):
        with tempfile.TemporaryDirectory() as td:
            r = papir.selvsjekk_lokal(MODELL)
        self.assertTrue(r["ok"])
        self.assertGreaterEqual(r["prove_sannsynlighet"], 0.0)
        self.assertLessEqual(r["prove_sannsynlighet"], 1.0)

    def test_ror_ikke_papirloggen(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            starter = self._mini_history(folder)
            log = folder / "papirhandel.jsonl"
            log.write_text("", encoding="utf-8")
            ut = folder / "selvsjekk.json"
            with patch.object(papir, "PAPIR_LOG", log), \
                 patch.object(papir, "fetch_lines", return_value=[]), \
                 patch.object(papir, "parse_startlist", return_value=canned_starters()):
                r = papir.selvsjekk("https://x/y/2026-12-20/v65", starter, MODELL, ut)
            self.assertTrue(r["ok"])
            self.assertEqual(r["antall_loep"], 2)
            self.assertGreaterEqual(r["antall_rader"], 1)
            self.assertEqual(log.read_text(encoding="utf-8"), "")
            self.assertTrue(ut.exists())

    def test_tom_startliste_feiler(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            starter = self._mini_history(folder)
            with patch.object(papir, "fetch_lines", return_value=[]), \
                 patch.object(papir, "parse_startlist", return_value=[]):
                with self.assertRaises(SystemExit):
                    papir.selvsjekk("https://x/y/2026-12-20/v65", starter, MODELL, folder / "u.json")


if __name__ == "__main__":
    unittest.main()
