import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
STARTER = ROOT / "data" / "processed" / "starter.csv"


@unittest.skipUnless(STARTER.exists(), "krever rådatasettet (ikke i git)")
class TestOddsKonvensjon(unittest.TestCase):
    """Låser odds-konvensjonen: tote-odds er totalavkastning, så 1/odds gjelder.

    Testen finnes fordi 1/(1+odds) ser fristende ut, men gir en umulig bok
    (sum < 1 i flertallet av løpene). Se docs/marked-konvensjon.md.
    """

    @classmethod
    def setUpClass(cls):
        df = pd.read_csv(STARTER, usecols=["race_key", "odds_tote", "vant"])
        cls.d = df[df["odds_tote"] > 0].copy()

    def test_totalavkastning_gir_lovlig_bok(self):
        s = self.d.assign(v=1 / self.d["odds_tote"]).groupby("race_key")["v"].sum()
        self.assertGreaterEqual(len(s), 1000)
        # Lovlig bok: summen skal være over 1 i praktisk talt alle løp.
        self.assertGreater((s >= 1.0).mean(), 0.99)
        # Og raken skal ligge i et troverdig intervall (ikke 0 %, ikke 40 %).
        self.assertGreater(s.median(), 1.15)
        self.assertLess(s.median(), 1.40)

    def test_netto_odds_gir_umulig_bok(self):
        s = self.d.assign(v=1 / (1 + self.d["odds_tote"])).groupby("race_key")["v"].sum()
        # Hadde oddsen vært netto gevinst, ville flertallet av løp hatt sum < 1.
        self.assertGreater((s < 1.0).mean(), 0.30)


if __name__ == "__main__":
    unittest.main()
