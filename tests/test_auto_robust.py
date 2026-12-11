import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from hestelop import papir


class TestAutoRobust(unittest.TestCase):
    def test_korrupt_papirlinje_krasjer_ikke(self):
        with tempfile.TemporaryDirectory() as td:
            folder = Path(td)
            log = folder / "papirhandel.jsonl"
            good = {"runde": "jarlsberg:2026-12-14:V65", "produkt": "V65",
                    "status": "frosset", "system": {"1": [1]}}
            log.write_text(json.dumps(good) + "\n{IKKE JSON\n", encoding="utf-8")
            with patch.object(papir, "PAPIR_LOG", log), \
                 patch.object(papir, "discover_upcoming", return_value=[]):
                summary = papir.auto_paper(folder / "starter.csv", folder / "modell.pkl")
            self.assertTrue(
                any("ugyldig" in x for x in summary["hoppet_over"]),
                summary,
            )
            self.assertEqual(summary["avregnet"], [])
            self.assertEqual(summary["frosset"], [])


if __name__ == "__main__":
    unittest.main()
