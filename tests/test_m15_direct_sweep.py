import unittest
from unittest.mock import patch

import pandas as pd

from engine.m15_direct_sweep import detect_m15_direct_sweep


class TestM15DirectSweep(unittest.TestCase):
    def setUp(self):
        self.data = pd.DataFrame({
            "time": pd.date_range("2025-01-01", periods=4, freq="15min"),
            "high": [10, 12, 11, 13],
            "low": [8, 9, 8, 9],
            "close": [9, 11, 9, 10],
        })

    def test_requires_h4_reaction(self):
        result = detect_m15_direct_sweep(
            self.data, "BEARISH", h4_reaction_confirmed=False
        )
        self.assertEqual(result["status"], "WAIT_FOR_H4_REACTION")

    def test_bearish_direct_sweep_does_not_require_m15_mss(self):
        with patch(
            "engine.m15_direct_sweep.detect_liquidity_sweeps"
        ) as mocked:
            mocked.return_value = pd.DataFrame({
                "liquidity_sweep": [None, "BUY_SIDE", None, None],
                "swept_level": [None, 11.5, None, None],
            })
            result = detect_m15_direct_sweep(
                self.data, "BEARISH", h4_reaction_confirmed=True
            )
        self.assertEqual(result["status"], "M15_DIRECT_SWEEP_CONFIRMED")
        self.assertEqual(result["setup"], "DIRECT_M15_SWEEP")
        self.assertEqual(result["swept_level"], 11.5)

    def test_bullish_requires_sell_side_sweep(self):
        with patch(
            "engine.m15_direct_sweep.detect_liquidity_sweeps"
        ) as mocked:
            mocked.return_value = pd.DataFrame({
                "liquidity_sweep": ["BUY_SIDE", None, "SELL_SIDE", None],
                "swept_level": [12.0, None, 8.0, None],
            })
            result = detect_m15_direct_sweep(
                self.data, "BULLISH", h4_reaction_confirmed=True
            )
        self.assertEqual(result["liquidity_side"], "SELL_SIDE")
        self.assertEqual(result["sweep_position"], 2)

    def test_ignores_sweep_before_h4_reaction_close(self):
        with patch(
            "engine.m15_direct_sweep.detect_liquidity_sweeps"
        ) as mocked:
            mocked.return_value = pd.DataFrame({
                "liquidity_sweep": ["BUY_SIDE", None, None, None],
                "swept_level": [11.0, None, None, None],
            })
            result = detect_m15_direct_sweep(
                self.data,
                "BEARISH",
                h4_reaction_confirmed=True,
                after_time=self.data.iloc[0]["time"] + pd.Timedelta(minutes=15),
            )
        self.assertEqual(result["status"], "WAIT_FOR_M15_LIQUIDITY_SWEEP")


    def test_ignores_sweep_on_unclosed_future_candle(self):
        with patch(
            "engine.m15_direct_sweep.detect_liquidity_sweeps"
        ) as mocked:
            mocked.return_value = pd.DataFrame({
                "liquidity_sweep": [None, None],
                "swept_level": [None, None],
            })
            result = detect_m15_direct_sweep(
                self.data, "BEARISH", h4_reaction_confirmed=True,
                current_time=self.data.iloc[1]["time"] + pd.Timedelta(minutes=15),
            )
            self.assertEqual(len(mocked.call_args.args[0]), 2)
        self.assertEqual(result["status"], "WAIT_FOR_M15_LIQUIDITY_SWEEP")


if __name__ == "__main__":
    unittest.main()
