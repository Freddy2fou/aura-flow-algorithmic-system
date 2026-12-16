
# AURA FLOW — Liquidity Sweep Tests
# Version 2.0.0

import unittest
import pandas as pd

from engine.liquidity_sweep import detect_liquidity_sweeps


class TestLiquiditySweeps(unittest.TestCase):

    def test_detect_buy_side_sweep(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 16, 14, 13],
            "low": [8, 9, 10, 9, 8, 9, 8, 7],
            "close": [9, 11, 12, 10, 9, 14, 12, 11]
        })

        result = detect_liquidity_sweeps(data)

        self.assertEqual(result.loc[5, "liquidity_sweep"], "BUY_SIDE")
        self.assertEqual(result.loc[5, "swept_level"], 15)

    def test_detect_sell_side_sweep(self):
        data = pd.DataFrame({
            "high": [12, 11, 10, 11, 12, 11, 12, 13],
            "low": [10, 8, 5, 8, 9, 4, 7, 8],
            "close": [11, 9, 7, 10, 11, 6, 9, 10]
        })

        result = detect_liquidity_sweeps(data)

        self.assertEqual(result.loc[5, "liquidity_sweep"], "SELL_SIDE")
        self.assertEqual(result.loc[5, "swept_level"], 5)

    def test_no_sweep_before_confirmation(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 16],
            "low": [8, 9, 10, 9, 8, 9],
            "close": [9, 11, 12, 10, 9, 14]
        })

        result = detect_liquidity_sweeps(data)

        self.assertIsNone(result.loc[4, "liquidity_sweep"])
        self.assertEqual(result.loc[5, "liquidity_sweep"], "BUY_SIDE")

    def test_detect_both_sides_sweep(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 16],
            "low": [8, 6, 5, 6, 7, 4],
            "close": [9, 10, 10, 9, 9, 10]
        })

        result = detect_liquidity_sweeps(data)

        self.assertEqual(result.loc[5, "liquidity_sweep"], "BOTH_SIDES")

    def test_missing_column_raises_error(self):
        data = pd.DataFrame({
            "high": [10, 12, 15],
            "low": [8, 9, 10]
        })

        with self.assertRaises(ValueError):
            detect_liquidity_sweeps(data)

    def test_invalid_lookback_raises_error(self):
        data = pd.DataFrame({
            "high": [10, 12, 15],
            "low": [8, 9, 10],
            "close": [9, 11, 12]
        })

        with self.assertRaises(ValueError):
            detect_liquidity_sweeps(data, swing_lookback=0)


if __name__ == "__main__":
    unittest.main()
