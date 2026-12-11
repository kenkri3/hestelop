import unittest

from hestelop.backtest import build_system


class TestSystemBuilder(unittest.TestCase):
    def test_budsjett_respekteres(self):
        legs = [
            [(1, 0.5), (2, 0.3), (3, 0.2)],
            [(1, 0.4), (2, 0.35), (3, 0.25)],
            [(1, 0.6), (2, 0.4)],
        ]
        selected, rows, p = build_system(legs, budget_rows=20)
        self.assertLessEqual(rows, 20)
        # produkt av valgte = rader
        prod = 1
        for s in selected:
            prod *= len(s)
        self.assertEqual(prod, rows)
        self.assertGreater(p, 0.5 * 0.4 * 0.6 * 0.99)

    def test_en_rad_hvis_budsjett_en(self):
        legs = [[(1, 0.7), (2, 0.3)], [(5, 0.9), (6, 0.1)]]
        selected, rows, _ = build_system(legs, budget_rows=1)
        self.assertEqual(rows, 1)
        self.assertEqual(selected, [[1], [5]])


if __name__ == "__main__":
    unittest.main()
