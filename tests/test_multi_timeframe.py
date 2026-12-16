
# AURA FLOW — Multi-Timeframe Tests

import unittest
import pandas as pd

from engine.multi_timeframe import (
    prepare_timeframe,
    prepare_all_timeframes
)


def make_data(periods):
    return pd.DataFrame({
        "time": pd.date_range(
            "2026-01-01 00:00",
            periods=periods,
            freq="min"
        ),
        "open": range(100, 100 + periods),
        "high": range(102, 102 + periods),
        "low": range(99, 99 + periods),
        "close": range(101, 101 + periods)
    })


class TestMultiTimeframe(unittest.TestCase):

    def test_m1_keeps_original_candles(self):
        data = make_data(240)
        result = prepare_timeframe(data, "M1")
        self.assertEqual(len(result), 240)

    def test_m15_only_complete_candles(self):
        data = make_data(31)
        result = prepare_timeframe(data, "M15")

        self.assertEqual(len(result), 2)
        self.assertEqual(result.iloc[0]["open"], 100)
        self.assertEqual(result.iloc[0]["high"], 116)
        self.assertEqual(result.iloc[0]["low"], 99)
        self.assertEqual(result.iloc[0]["close"], 115)

    def test_h4_only_complete_candles(self):
        data = make_data(241)
        result = prepare_timeframe(data, "H4")

        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["open"], 100)
        self.assertEqual(result.iloc[0]["high"], 341)
        self.assertEqual(result.iloc[0]["low"], 99)
        self.assertEqual(result.iloc[0]["close"], 340)

    def test_prepare_all_timeframes(self):
        data = make_data(240)
        result = prepare_all_timeframes(data)

        self.assertEqual(len(result["M1"]), 240)
        self.assertEqual(len(result["M15"]), 16)
        self.assertEqual(len(result["H4"]), 1)


if __name__ == "__main__":
    unittest.main()
