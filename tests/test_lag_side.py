import unittest

from hestelop.lag_side import render


class TestBeginnerPage(unittest.TestCase):
    def test_nybegynner_seksjoner_finnes(self):
        html = render()
        self.assertIn("Viktig og ærlig først", html)
        self.assertIn("Neste omgang", html)
        self.assertIn("Slik spiller du — steg for steg", html)
        self.assertIn("Ord du kan møte", html)
        self.assertIn("hjelpelinjen.no", html)
        self.assertIn("Mest sannsynlig vinner", html)
        self.assertIn("hvem datamaskinen mener du bør satse på", html)
        self.assertIn("Hva kan du vinne", html)
        self.assertIn("belop", html)
        # Ærlighet: siden skal vise hvor ofte vi bare gjentar favoritten.
        self.assertIn("Samme som favoritt", html)
        self.assertIn("Viktig nyanse", html)
        # Gate 3b skal stå som under test, ikke passert.
        self.assertIn("Gate 3b (v2)", html)
        self.assertIn("under test", html)
        self.assertIn("Ikke passert", html)
        self.assertIn("@media (max-width: 640px)", html)
        self.assertIn("table-layout: fixed", html)
        self.assertIn("text-size-adjust: none", html)
        self.assertNotIn("display: block; overflow-x: auto", html)
        # Ingen brede tekniske tabeller igjen (maks 4 kolonner overalt):
        self.assertNotIn("<th>Simulert innsats</th>", html)
        self.assertNotIn("<th>Log-loss", html)
        self.assertIn("Slik har forslagene gått", html)
        self.assertTrue(
            "Ingen avregnede omganger ennå" in html or "Utvikling over tid" in html
        )

    def test_ingen_gevinstlofter(self):
        html = render().lower()
        self.assertNotIn("garantert gevinst", html)
        self.assertNotIn("sikre penger", html)


if __name__ == "__main__":
    unittest.main()
