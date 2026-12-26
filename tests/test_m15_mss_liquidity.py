import unittest
from unittest.mock import patch

import pandas as pd

from engine.m15_mss_liquidity import detect_m15_mss_liquidity_setup


class TestM15MssLiquidity(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=7, freq="15min"),
            "high": [12, 15, 11, 10, 9, 16, 12],
            "low": [10, 11, 10, 8, 7, 9, 8],
            "close": [11, 14, 10, 9, 8, 14, 10],
        })
        self.structure = pd.DataFrame({
            "mss": [None, None, None, None, "BEARISH", None, None],
            "bos": [None] * 7,
        })
        self.swings = pd.DataFrame({
            "swing_high": [False, True, False, False, False, False, False],
            "swing_low": [False] * 7,
        })

    def test_requires_h4_reaction(self):
        result = detect_m15_mss_liquidity_setup(
            self.data, "BEARISH", h4_reaction_confirmed=False
        )
        self.assertEqual(result["status"], "WAIT_FOR_H4_REACTION")

    @patch("engine.m15_mss_liquidity.detect_swings")
    @patch("engine.m15_mss_liquidity.detect_market_structure")
    def test_mss_then_associated_sweep_without_fvg_requirement(
        self, mock_structure, mock_swings
    ):
        mock_structure.return_value = self.structure
        mock_swings.return_value = self.swings
        result = detect_m15_mss_liquidity_setup(
            self.data, "BEARISH", h4_reaction_confirmed=True,
            swing_lookback=1
        )
        self.assertEqual(result["status"], "M15_MSS_LIQUIDITY_CONFIRMED")
        self.assertEqual(result["mss_position"], 4)
        self.assertEqual(result["sweep_position"], 5)
        self.assertEqual(result["liquidity_side"], "BUY_SIDE")

    @patch("engine.m15_mss_liquidity.detect_swings")
    @patch("engine.m15_mss_liquidity.detect_market_structure")
    def test_opposite_latest_mss_invalidates_direction(
        self, mock_structure, mock_swings
    ):
        structure = self.structure.copy()
        structure.loc[6, "mss"] = "BULLISH"
        mock_structure.return_value = structure
        mock_swings.return_value = self.swings
        result = detect_m15_mss_liquidity_setup(
            self.data, "BEARISH", h4_reaction_confirmed=True,
            swing_lookback=1
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS")
        self.assertEqual(result["last_mss"], "BULLISH")


if __name__ == "__main__":
    unittest.main()
