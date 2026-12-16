
# AURA FLOW — Liquidity Sweep Tests
# Version 1.0.0

import unittest
import pandas as pd

from engine.liquidity_sweep import detect_liquidity_sweeps


class TestLiquiditySweeps(unittest.TestCase):

    def test_detect_buy_side_sweep_after_confirmed_swing_high(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 16, 14, 13],
            "low": [8, 9, 10, 9, 8, 9, 8, 7],
            "close": [9, 11, 12, 10, 9, 14, 12, 11]
        })

        result = detect_liquidity_sweeps(data)

        self.assertEqual(result.loc[5, "liquidity_sweep"], "BUY_SIDE")
        self.assertEqual(result.loc[5, "swept_level"], 15)

    def test_detect_sell_side_sweep_after_confirmed_swing_low(self):
        data = pd.DataFrame({
            "high": [12, 11, 10, 11, 12, 11, 12, 13],
            "low": [10, 8, 5, 8, 9, 4, 7, 8],
            "close": [11, 9, 7, 10, 11, 6, 9, 10]
        })

        result = detect_liquidity_sweeps(data)

        self.assertEqual(result.loc[5, "liquidity_sweep"], "SELL_SIDE")
        self.assertEqual(result.loc[5, "swept_level"], 5)

    def test_sweep_is_not_detected_before_swing_confirmation(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 16],
            "low": [8, 9, 10, 9, 8, 9],
            "close": [9, 11, 12, 10, 9, 14]
        })

        result = detect_liquidity_sweeps(data)

        self.assertIsNone(result.loc[4, "liquidity_sweep"])
        self.assertEqual(result.loc[5, "liquidity_sweep"], "BUY_SIDE")

    def test_missing_required_column_raises_error(self):
        data = pd.DataFrame({
            "high": [10, 12, 15],
            "low": [8, 9, 10]
        })

        with self.assertRaisesRegex(ValueError, "High/Low/Close"):
            detect_liquidity_sweeps(data)

    def test_invalid_swing_lookback_raises_error(self):
        data = pd.DataFrame({
            "high": [10, 12, 15],
            "low": [8, 9, 10],
            "close": [9, 11, 12]
        })

        with self.assertRaisesRegex(ValueError, "positif"):
            detect_liquidity_sweeps(data, swing_lookback=0)


if __name__ == "__main__":
    unittest.main()
