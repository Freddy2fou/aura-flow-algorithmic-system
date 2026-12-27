
# AURA FLOW — M15 Analyzer Tests V2

import unittest
from unittest.mock import patch

import pandas as pd

from engine.m15_analyzer import analyze_m15, detect_m15_bias


class TestM15Analyzer(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "high": [10, 12, 11, 13, 14],
            "low": [8, 9, 8, 10, 11],
            "close": [9, 11, 10, 12, 13]
        })

    @patch("engine.m15_analyzer.detect_market_structure")
    @patch("engine.m15_analyzer.detect_liquidity_sweeps")
    def test_sell_side_sweep_then_bullish_mss(
        self, mock_sweep, mock_structure
    ):
        mock_sweep.return_value = pd.DataFrame({
            "liquidity_sweep": [
                None, None, "SELL_SIDE", None, None
            ]
        })

        mock_structure.return_value = pd.DataFrame({
            "mss": [None, None, None, None, "BULLISH"]
        })

        result = analyze_m15(self.data)

        self.assertEqual(result["direction"], "BULLISH")
        self.assertEqual(result["status"], "M15_CONFIRMED")

    @patch("engine.m15_analyzer.detect_market_structure")
    @patch("engine.m15_analyzer.detect_liquidity_sweeps")
    def test_buy_side_sweep_then_bearish_mss(
        self, mock_sweep, mock_structure
    ):
        mock_sweep.return_value = pd.DataFrame({
            "liquidity_sweep": [
                None, "BUY_SIDE", None, None, None
            ]
        })

        mock_structure.return_value = pd.DataFrame({
            "mss": [None, None, "BEARISH", None, None]
        })

        result = analyze_m15(self.data)

        self.assertEqual(result["direction"], "BEARISH")
        self.assertEqual(result["status"], "M15_CONFIRMED")

    @patch("engine.m15_analyzer.detect_market_structure")
    @patch("engine.m15_analyzer.detect_liquidity_sweeps")
    def test_mss_before_sweep_is_rejected(
        self, mock_sweep, mock_structure
    ):
        mock_sweep.return_value = pd.DataFrame({
            "liquidity_sweep": [
                None, None, "SELL_SIDE", None, None
            ]
        })

        mock_structure.return_value = pd.DataFrame({
            "mss": ["BULLISH", None, None, None, None]
        })

        result = analyze_m15(self.data)

        self.assertIsNone(result["direction"])
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS")

    @patch("engine.m15_analyzer.detect_market_structure")
    @patch("engine.m15_analyzer.detect_liquidity_sweeps")
    def test_latest_sweep_is_used(
        self, mock_sweep, mock_structure
    ):
        mock_sweep.return_value = pd.DataFrame({
            "liquidity_sweep": [
                None, "SELL_SIDE", None, "BUY_SIDE", None
            ]
        })

        mock_structure.return_value = pd.DataFrame({
            "mss": [None, None, "BULLISH", None, "BEARISH"]
        })

        result = analyze_m15(self.data)

        self.assertEqual(result["sweep"], "BUY_SIDE")
        self.assertEqual(result["direction"], "BEARISH")

    @patch("engine.m15_analyzer.detect_market_structure")
    @patch("engine.m15_analyzer.detect_liquidity_sweeps")
    def test_new_opposite_mss_invalidates_old_direction(
        self, mock_sweep, mock_structure
    ):
        mock_sweep.return_value = pd.DataFrame({
            "liquidity_sweep": [
                None, None, "SELL_SIDE", None, None
            ]
        })

        mock_structure.return_value = pd.DataFrame({
            "mss": [None, None, None, "BULLISH", "BEARISH"]
        })

        result = analyze_m15(self.data)

        self.assertIsNone(result["direction"])
        self.assertEqual(result["status"], "WAIT_FOR_M15_MSS")
        self.assertEqual(result["last_mss"], "BEARISH")

    def test_empty_data_waits(self):
        result = analyze_m15(self.data.iloc[0:0])

        self.assertEqual(result["status"], "WAIT_FOR_M15_DATA")

    @patch("engine.m15_analyzer.detect_market_structure")
    def test_structural_bias_uses_latest_confirmed_structure_without_mss(
        self, mock_structure
    ):
        mock_structure.return_value = pd.DataFrame({
            "bos": [None, "BULLISH", None, None, None],
            "mss": [None, None, None, None, None],
            "structure": [None, "BULLISH", "BULLISH", "BULLISH", "BULLISH"],
        })
        result = detect_m15_bias(self.data)

        self.assertEqual(result["status"], "M15_DIRECTION_CONFIRMED")
        self.assertEqual(result["direction"], "BULLISH")
        self.assertIsNone(result["last_mss"])
        self.assertEqual(result["last_bos"], "BULLISH")

    @patch("engine.m15_analyzer.detect_market_structure")
    def test_structural_bias_uses_latest_opposite_structure(self, mock_structure):
        mock_structure.return_value = pd.DataFrame({
            "bos": [None, "BULLISH", None, None, None],
            "mss": [None, None, None, "BEARISH", None],
            "structure": ["BULLISH", "BULLISH", "BULLISH", "BEARISH", "BEARISH"],
        })
        result = detect_m15_bias(self.data)

        self.assertEqual(result["direction"], "BEARISH")
        self.assertEqual(result["last_mss"], "BEARISH")

    def test_structural_bias_empty_data_waits(self):
        result = detect_m15_bias(self.data.iloc[0:0])
        self.assertEqual(result["status"], "WAIT_FOR_M15_DATA")


if __name__ == "__main__":
    unittest.main()
