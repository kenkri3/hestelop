import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TestGuardrails(unittest.TestCase):
    def test_papir_laast(self):
        g = json.loads((ROOT / "config" / "guardrails.json").read_text(encoding="utf-8"))
        self.assertFalse(g["ekte_penger"])
        self.assertTrue(g["paper_only"])
        self.assertFalse(g["automatisk_spillplassering"])
        self.assertLessEqual(g["simulert"]["maks_per_omgang_kr"], 50)


if __name__ == "__main__":
    unittest.main()
