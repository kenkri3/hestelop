import re
import unittest
from unittest.mock import patch

from hestelop import lag_side
from hestelop.lag_side import (
    _dato_range,
    _gevinst_html,
    _kr_no,
    _no,
    _pct_no,
    _tid_nb,
    render,
)


class TestBeginnerPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = render()

    def test_innhold_finnes(self):
        h = self.html
        self.assertIn("Viktig og ærlig først", h)
        self.assertIn("Neste omgang", h)
        self.assertIn("Slik spiller du — steg for steg", h)
        self.assertIn("Ord du kan møte", h)
        self.assertIn("hjelpelinjen.no", h)
        self.assertIn("Mest sannsynlig vinner", h)
        self.assertIn("hvem datamaskinen mener du bør satse på", h)
        self.assertIn("Hva kan du vinne", h)
        self.assertIn('id="belop"', h)
        self.assertIn("Samme som favoritt", h)
        self.assertIn("Viktig nyanse", h)
        self.assertIn("Gate 3b (v2)", h)
        self.assertIn("under test", h)
        self.assertIn("Ikke passert", h)
        self.assertIn("Slik har forslagene gått", h)
        self.assertIn("Huk av tallene i kolonnene", h)

    def test_ingen_gevinstlofter(self):
        low = self.html.lower()
        self.assertNotIn("garantert gevinst", low)
        self.assertNotIn("sikre penger", low)

    def test_meta_og_deling(self):
        h = self.html
        self.assertRegex(h, r'<meta name="description" content="[^"]+"')
        self.assertIn('property="og:title"', h)
        self.assertIn('property="og:description"', h)
        self.assertIn('property="og:url"', h)
        self.assertIn('name="theme-color"', h)
        self.assertIn('rel="icon"', h)
        self.assertRegex(h, r"<title>[^<]+</title>")

    def test_struktur_og_tilgjengelighet(self):
        h = self.html
        self.assertGreaterEqual(h.count("<details>"), 4)
        self.assertIn('scope="col"', h)
        self.assertIn('aria-live="polite"', h)
        self.assertIn('aria-label="Innhold"', h)
        self.assertIn(":focus-visible", h)
        self.assertIn("prefers-color-scheme", h)
        self.assertIn("prefers-reduced-motion", h)
        self.assertIn("<thead>", h)
        self.assertEqual(h.count("<main>"), 1)

    def test_mobil_krav(self):
        h = self.html
        self.assertIn("@media (max-width: 640px)", h)
        self.assertIn("table-layout: fixed", h)
        self.assertIn("text-size-adjust: none", h)
        self.assertIn("table.stack", h)
        self.assertNotIn("display: block; overflow-x: auto", h)

    def test_ingen_rem_enheter(self):
        self.assertNotRegex(self.html, r"\drem\b")

    def test_ingen_raa_python_eller_iso_i_synlig_tekst(self):
        h = self.html
        self.assertNotIn("['", h)
        self.assertNotRegex(h, r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}")
        self.assertNotRegex(h, r"\d+\.\d+ %")
        self.assertNotIn("omgang(er)", h)
        self.assertNotIn("logistikk_form_marked", h)

    def test_forming_av_tall_og_dato(self):
        self.assertEqual(_no(1.23456, 2), "1,23")
        self.assertEqual(_no(-67.7, 1), "−67,7")
        self.assertEqual(_pct_no(0.012, 1), "1,2 %")
        self.assertIn("−", _pct_no(-0.677, 1, sign=True))
        self.assertEqual(_tid_nb("2026-12-14T07:05+01:00"), "14.12.2026 kl. 07:05")
        self.assertEqual(_dato_range(["2026-09-22", "2026-12-10"]), "22. september–10. desember 2026")
        self.assertEqual(_kr_no(-48.0), "−48 kr")

    def test_pris_folger_produkt(self):
        rec_v75 = {"produkt": "V75", "innsats_simulert_kr": 48.0, "p_fulltreff_modell": 0.1,
                   "startere": [], "antall_rader": 80}
        nxt = ("2026-12-20", "bjerke", "V75", rec_v75)
        stats = {"V75": {"n": 45, "median_kr": 16404.0, "p25_kr": 1736.0, "p75_kr": 72198.0}}
        out = _gevinst_html(nxt, stats)
        self.assertIn("0,60 kr", out)
        self.assertIn("V75", out)


class TestV6(unittest.TestCase):
    def test_v65_omgang_omtales_som_v6_med_dobbel_utbetaling(self):
        rec_v65 = {"produkt": "V65", "innsats_simulert_kr": 48.0,
                   "p_fulltreff_modell": 0.1, "startere": [], "antall_rader": 48}
        nxt = ("2026-12-20", "jarlsberg", "V65", rec_v65)
        stats = {"V6": {"n": 200, "median_kr": 5258.0,
                        "p25_kr": 1209.5, "p75_kr": 27602.5}}
        out = _gevinst_html(nxt, stats)
        self.assertIn("V6", out)
        self.assertIn("5 258 kr", out)
        self.assertNotIn("Neste V65", lag_side._neste_omgang_html())


class TestTommeTilstander(unittest.TestCase):
    def test_ingen_neste_omgang(self):
        with patch.object(lag_side, "_next_record", return_value=None):
            html = lag_side._neste_omgang_html()
        self.assertIn("Ingen ny omgang er frosset", html)

    def test_gevinst_uten_data(self):
        self.assertEqual(_gevinst_html(None, {}), "")


if __name__ == "__main__":
    unittest.main()
