import unittest
from unittest.mock import patch

import pandas as pd

from engine.m15_continuation import detect_m15_mss_retracement_bos


class TestM15Continuation(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=9, freq="15min"),
            "high": [12, 15, 13, 12, 14, 11, 10, 9, 8],
            "low": [10, 11, 9, 8, 9, 7, 6, 5, 4],
            "close": [11, 14, 10, 9, 10, 8, 7, 6, 5],
        })
        self.structure = pd.DataFrame({
            "mss": [None, None, None, "BEARISH", None, None, None, None, None],
            "bos": [None, None, None, None, None, None, None, "BEARISH", None],
        })
        self.swings = pd.DataFrame({
            "swing_high": [False, False, False, False, True, False, False, False, False],
            "swing_low": [False] * 9,
        })

    def test_requires_h4_reaction(self):
        result = detect_m15_mss_retracement_bos(
            self.data, "BEARISH", h4_reaction_confirmed=False
        )
        self.assertEqual(result["status"], "WAIT_FOR_H4_REACTION")

    @patch("engine.m15_continuation.detect_swings")
    @patch("engine.m15_continuation.detect_market_structure")
    def test_recognizes_already_formed_mss_retracement_bos(
        self, structure, swings
    ):
        structure.return_value = self.structure
        swings.return_value = self.swings
        result = detect_m15_mss_retracement_bos(
            self.data, "BEARISH", h4_reaction_confirmed=True,
            swing_lookback=1,
            current_time=self.data.iloc[-1]["time"] + pd.Timedelta(minutes=15),
        )
        self.assertEqual(
            result["status"], "M15_MSS_RETRACEMENT_BOS_CONFIRMED"
        )
        self.assertEqual(result["mss_position"], 3)
        self.assertEqual(result["retracement_position"], 4)
        self.assertEqual(result["bos_position"], 7)
        self.assertIn("0.5", result["fibonacci"])
        self.assertEqual(result["fibonacci_zone"]["side"], "PREMIUM")
        self.assertEqual(result["fibonacci_zone"]["bottom"], min(
            result["fibonacci"]["0.5"], result["fibonacci"]["0.618"]
        ))
        self.assertEqual(result["fibonacci_zone"]["top"], max(
            result["fibonacci"]["0.5"], result["fibonacci"]["0.618"]
        ))
        self.assertEqual(result["fibonacci_zone"]["lower_fib"], 0.5)
        self.assertEqual(result["fibonacci_zone"]["upper_fib"], 0.618)

    @patch("engine.m15_continuation.detect_swings")
    @patch("engine.m15_continuation.detect_market_structure")
    def test_bullish_zone_is_discount_below_equilibrium(self, structure, swings):
        bullish = self.structure.copy()
        bullish.loc[3, "mss"] = "BULLISH"
        bullish.loc[7, "bos"] = "BULLISH"
        structure.return_value = bullish
        bullish_swings = self.swings.copy()
        bullish_swings["swing_low"] = False
        bullish_swings.loc[4, "swing_low"] = True
        swings.return_value = bullish_swings
        result = detect_m15_mss_retracement_bos(
            self.data, "BULLISH", h4_reaction_confirmed=True,
            swing_lookback=1,
            current_time=self.data.iloc[-1]["time"] + pd.Timedelta(minutes=15),
        )
        self.assertEqual(result["status"], "M15_MSS_RETRACEMENT_BOS_CONFIRMED")
        zone = result["fibonacci_zone"]
        self.assertEqual(zone["side"], "DISCOUNT")
        self.assertLess(zone["top"], result["equilibrium"] + 1e-12)
        self.assertGreaterEqual(zone["bottom"], result["fibonacci"]["0.618"] - 1e-12)
        self.assertLessEqual(zone["top"], result["fibonacci"]["0.5"] + 1e-12)

    @patch("engine.m15_continuation.detect_swings")
    @patch("engine.m15_continuation.detect_market_structure")
    def test_requires_distinct_bos_after_mss(self, structure, swings):
        structure.return_value = self.structure.iloc[:, :].copy()
        structure.return_value.loc[7, "bos"] = None
        swings.return_value = self.swings
        result = detect_m15_mss_retracement_bos(
            self.data, "BEARISH", h4_reaction_confirmed=True,
            swing_lookback=1,
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_BOS")

    @patch("engine.m15_continuation.detect_swings")
    @patch("engine.m15_continuation.detect_market_structure")
    def test_retracement_must_be_confirmed_between_mss_and_bos(
        self, structure, swings
    ):
        structure.return_value = self.structure
        no_retracement = self.swings.copy()
        no_retracement["swing_high"] = False
        swings.return_value = no_retracement
        result = detect_m15_mss_retracement_bos(
            self.data, "BEARISH", h4_reaction_confirmed=True,
            swing_lookback=1,
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_RETRACEMENT")


if __name__ == "__main__":
    unittest.main()
