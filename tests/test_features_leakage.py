import unittest

import pandas as pd

from hestelop.features import add_features


def tiny(vant_day2: int) -> pd.DataFrame:
    return pd.DataFrame(
        [
            # dag 1: hest A vinner, hest B nummer 2
            {"start_tid": "2026-01-01 18:00", "race_key": "D1#1", "startnummer": 1,
             "plassering": 1, "vant": 1, "hest_reg": "A", "kusk_id": "K1", "odds_tote": 2.0},
            {"start_tid": "2026-01-01 18:00", "race_key": "D1#1", "startnummer": 2,
             "plassering": 2, "vant": 0, "hest_reg": "B", "kusk_id": "K2", "odds_tote": 4.0},
            # dag 2: A starter igjen; utfall styres av parameteren
            {"start_tid": "2026-01-08 18:00", "race_key": "D2#1", "startnummer": 3,
             "plassering": 1 if vant_day2 else 5, "vant": vant_day2,
             "hest_reg": "A", "kusk_id": "K1", "odds_tote": 3.0},
            {"start_tid": "2026-01-08 18:00", "race_key": "D2#1", "startnummer": 4,
             "plassering": 5 if vant_day2 else 1, "vant": 0 if vant_day2 else 1,
             "hest_reg": "B", "kusk_id": "K2", "odds_tote": 5.0},
        ]
    )


class TestLeakage(unittest.TestCase):
    def test_fremtid_endrer_ikke_fortid(self):
        a = add_features(tiny(1))
        b = add_features(tiny(0))
        feat_cols = ["hest_prev_starts", "hest_win_rate", "hest_siste5_plass",
                     "kusk_prev_starts", "kusk_win_rate", "dager_siden_siste"]
        # Dag-2-features skal være identiske uansett hvem som vant dag 2,
        # og dag-1-features identiske i begge.
        pd.testing.assert_frame_equal(a[feat_cols], b[feat_cols])

    def test_historikk_inneholder_forrige_seier(self):
        df = add_features(tiny(0 if False else 1))
        day2_a = df[(df["hest_reg"] == "A") & (df["dato"] if "dato" in df else df["start_tid"].astype(str).str[:10] == "2026-01-08")]
        self.assertEqual(day2_a.iloc[0]["hest_prev_starts"], 1)
        self.assertGreater(day2_a.iloc[0]["hest_win_rate"], 0.05)


if __name__ == "__main__":
    unittest.main()
