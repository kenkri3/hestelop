import json
import unittest
from pathlib import Path

from hestelop.backtest import RADPRIS_KR

ROOT = Path(__file__).resolve().parents[1]


class TestRadpris(unittest.TestCase):
    """Én sannhet: koden og guardrails må si det samme om radpris."""

    def setUp(self):
        self.g = json.loads((ROOT / "config" / "guardrails.json").read_text(encoding="utf-8"))

    def test_kode_og_guardrails_er_enige(self):
        sim = self.g["simulert"]
        self.assertAlmostEqual(RADPRIS_KR["V65"], sim["radpris_v65_kr"])
        self.assertAlmostEqual(RADPRIS_KR["V75"], sim["radpris_v75_kr"])

    def test_v75_er_seksti_oere(self):
        # Rikstoto priceinfo: V75 minPrice = 60 øre per rad.
        self.assertAlmostEqual(RADPRIS_KR["V75"], 0.6)


if __name__ == "__main__":
    unittest.main()
