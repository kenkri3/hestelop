import tempfile
import unittest
from pathlib import Path

import pandas as pd

from hestelop.papir import _history, write_lookup_tables


class TestHistoryFallback(unittest.TestCase):
    def test_lookup_naar_starter_csv_mangler(self):
        # CI-miljoet har ingen starter.csv — kun oppslagstabellene.
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            df = pd.DataFrame(
                [
                    {"hest_reg": "R1", "hest_navn": "Test Horse", "kusk_id": "K1",
                     "kusk_navn": "Ola Nordmann (T)", "kaldblods": 0,
                     "hest_prev_starts": 4, "hest_win_rate": 0.2,
                     "hest_siste5_plass": 3.0, "dager_siden_siste": 14.0,
                     "kusk_prev_starts": 9, "kusk_win_rate": 0.15},
                ]
            )
            starter_csv = folder / "starter.csv"
            df.to_csv(starter_csv, index=False)
            write_lookup_tables(starter_csv, folder)
            starter_csv.unlink()  # simuler CI: rådata fjernet

            _, horse, driver = _history(starter_csv)
            self.assertIn("test horse", horse)
            self.assertIn("ola nordmann", driver)
            self.assertAlmostEqual(float(horse["test horse"]["hest_win_rate"]), 0.2)


if __name__ == "__main__":
    unittest.main()
