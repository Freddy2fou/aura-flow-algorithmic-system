import unittest
from unittest.mock import patch

import pandas as pd

from engine.h4_m15_reaction import detect_h4_m15_reaction


class TestH4M15Reaction(unittest.TestCase):

    def setUp(self):
        self.h4 = pd.DataFrame({
            "time": pd.date_range("2025-01-01 00:00", periods=3, freq="4h"),
            "high": [10, 12, 11],
            "low": [8, 9, 8],
            "close": [9, 10, 9]
        })
        self.m15 = pd.DataFrame({
            "time": pd.date_range("2025-01-01 08:00", periods=3, freq="15min"),
            "high": [11, 13, 12],
            "low": [9, 10, 9],
            "close": [10, 11, 10]
        })

    @patch("engine.h4_m15_reaction.detect_liquidity_sweeps")
    @patch("engine.h4_m15_reaction.detect_h4_zones")
    def test_h4_high_sweep_then_m15_buy_side_sweep_confirms_bearish_reaction(
        self, mock_h4_zones, mock_m15_sweeps
    ):
        mock_h4_zones.return_value = [{
            "type": "H4_HIGH_SWEEP",
            "direction": "BEARISH",
            "bottom": 12,
            "top": 13,
            "candle_index": 1
        }]
        mock_m15_sweeps.return_value = pd.DataFrame({
            "liquidity_sweep": ["BUY_SIDE", None, None],
            "swept_level": [11.5, None, None]
        })

        result = detect_h4_m15_reaction(self.h4, self.m15)

        self.assertEqual(result["status"], "M15_REACTION_CONFIRMED")
        self.assertEqual(result["direction"], "BEARISH")
        self.assertEqual(result["m15_sweep"], "BUY_SIDE")
        self.assertEqual(result["m15_sweep_price"], 11.5)
        self.assertGreater(
            result["m15_sweep_close_time"],
            result["h4_sweep_time"] + pd.Timedelta(hours=4)
        )

    @patch("engine.h4_m15_reaction.detect_h4_zones")
    def test_waits_when_no_h4_liquidity_sweep(self, mock_h4_zones):
        mock_h4_zones.return_value = [{
            "type": "H4_FVG",
            "direction": "BULLISH",
            "bottom": 9,
            "top": 10,
            "candle_index": 1
        }]
        result = detect_h4_m15_reaction(self.h4, self.m15)
        self.assertEqual(result["status"], "WAIT_FOR_H4_LIQUIDITY_SWEEP")

    @patch("engine.h4_m15_reaction.detect_liquidity_sweeps")
    @patch("engine.h4_m15_reaction.detect_h4_zones")
    def test_wrong_m15_sweep_does_not_confirm(
        self, mock_h4_zones, mock_m15_sweeps
    ):
        mock_h4_zones.return_value = [{
            "type": "H4_HIGH_SWEEP",
            "direction": "BEARISH",
            "bottom": 12,
            "top": 13,
            "candle_index": 1
        }]
        mock_m15_sweeps.return_value = pd.DataFrame({
            "liquidity_sweep": ["SELL_SIDE", None, None],
            "swept_level": [8.5, None, None]
        })
        result = detect_h4_m15_reaction(self.h4, self.m15)
        self.assertEqual(result["status"], "WAIT_FOR_M15_REINTEGRATION")


if __name__ == "__main__":
    unittest.main()
