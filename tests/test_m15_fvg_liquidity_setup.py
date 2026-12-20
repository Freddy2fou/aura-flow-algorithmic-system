import unittest
from unittest.mock import patch

import pandas as pd

from engine.m15_fvg_liquidity_setup import detect_m15_fvg_liquidity_setup


class TestM15FvgLiquiditySetup(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=8, freq="15min"),
            "high":  [12, 15, 11, 10, 9, 10, 16, 12],
            "low":   [10, 11, 10, 8, 7, 8, 9, 8],
            "close": [11, 14, 10, 9, 8, 8, 14, 10],
        })
        self.structure = pd.DataFrame({
            "mss": [None, None, None, None, None, "BEARISH", None, None],
            "bos": [None] * 8,
        })
        self.swings = pd.DataFrame({
            "swing_high": [False, True, False, False, False, False, False, False],
            "swing_low": [False] * 8,
        })

    def test_requires_h4_reaction_first(self):
        result = detect_m15_fvg_liquidity_setup(
            self.data, "BEARISH", h4_reaction_confirmed=False
        )
        self.assertEqual(result["status"], "WAIT_FOR_H4_REACTION")

    def test_waits_for_m15_data(self):
        result = detect_m15_fvg_liquidity_setup(
            pd.DataFrame(), "BEARISH", h4_reaction_confirmed=True
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_DATA")

    def test_rejects_invalid_direction(self):
        result = detect_m15_fvg_liquidity_setup(
            self.data, "SIDEWAYS", h4_reaction_confirmed=True
        )
        self.assertEqual(result["status"], "INVALID_DIRECTION")

    @patch("engine.m15_fvg_liquidity_setup.detect_swings")
    @patch("engine.m15_fvg_liquidity_setup.detect_market_structure")
    def test_bearish_mss_fvg_then_last_high_sweep_confirms(
        self, mock_structure, mock_swings
    ):
        mock_structure.return_value = self.structure
        mock_swings.return_value = self.swings
        result = detect_m15_fvg_liquidity_setup(
            self.data, "BEARISH", h4_reaction_confirmed=True,
            swing_lookback=1
        )
        self.assertEqual(result["status"], "M15_SETUP_CONFIRMED")
        self.assertEqual(result["direction"], "BEARISH")
        self.assertEqual(result["fvg"], {"bottom": 9.0, "top": 10.0})
        self.assertEqual(result["liquidity_price"], 15.0)
        self.assertEqual(result["sweep_position"], 6)

    @patch("engine.m15_fvg_liquidity_setup.detect_swings")
    @patch("engine.m15_fvg_liquidity_setup.detect_market_structure")
    def test_later_opposite_mss_invalidates_previous_direction(
        self, mock_structure, mock_swings
    ):
        structure = self.structure.copy()
        structure.loc[7, "mss"] = "BULLISH"
        mock_structure.return_value = structure
        mock_swings.return_value = self.swings
        result = detect_m15_fvg_liquidity_setup(
            self.data, "BEARISH", h4_reaction_confirmed=True,
            swing_lookback=1
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS")
        self.assertEqual(result["last_mss"], "BULLISH")


    @patch("engine.m15_fvg_liquidity_setup.detect_swings")
    @patch("engine.m15_fvg_liquidity_setup.detect_market_structure")
    @patch("engine.m15_fvg_liquidity_setup.detect_swings")
    @patch("engine.m15_fvg_liquidity_setup.detect_market_structure")
    def test_mss_closing_at_reaction_time_is_not_after_reaction(
        self, mock_structure, mock_swings
    ):
        mock_structure.return_value = self.structure
        mock_swings.return_value = self.swings
        reaction_close = self.data.iloc[5]["time"] + pd.Timedelta(minutes=15)
        result = detect_m15_fvg_liquidity_setup(
            self.data,
            "BEARISH",
            h4_reaction_confirmed=True,
            swing_lookback=1,
            after_time=reaction_close,
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS")

    def test_mss_before_h4_reaction_is_ignored(
        self, mock_structure, mock_swings
    ):
        mock_structure.return_value = self.structure
        mock_swings.return_value = self.swings
        result = detect_m15_fvg_liquidity_setup(
            self.data,
            "BEARISH",
            h4_reaction_confirmed=True,
            swing_lookback=1,
            after_time=self.data.iloc[6]["time"],
        )
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS")


if __name__ == "__main__":
    unittest.main()
