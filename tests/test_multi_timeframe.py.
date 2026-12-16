
# AURA FLOW — Multi-Timeframe Tests

import unittest
import pandas as pd

from engine.multi_timeframe import (
    prepare_timeframe,
    prepare_all_timeframes
)


class TestMultiTimeframe(unittest.TestCase):

    def setUp(self):
        self.data = pd.DataFrame({
            "time": pd.date_range(
                "2026-01-01 00:00",
                periods=16,
                freq="min"
            ),
            "open": range(100, 116),
            "high": range(102, 118),
            "low": range(99, 115),
            "close": range(101, 117)
        })

    def test_m1_keeps_original_candles(self):
        result = prepare_timeframe(self.data, "M1")
        self.assertEqual(len(result), 16)

    def test_m15_aggregation(self):
        result = prepare_timeframe(self.data, "M15")

        self.assertEqual(len(result), 2)
        self.assertEqual(result.iloc[0]["open"], 100)
        self.assertEqual(result.iloc[0]["high"], 116)
        self.assertEqual(result.iloc[0]["low"], 99)
        self.assertEqual(result.iloc[0]["close"], 114)

    def test_h4_aggregation(self):
        result = prepare_timeframe(self.data, "H4")

        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["open"], 100)
        self.assertEqual(result.iloc[0]["high"], 117)
        self.assertEqual(result.iloc[0]["low"], 99)
        self.assertEqual(result.iloc[0]["close"], 116)

    def test_prepare_all_timeframes(self):
        result = prepare_all_timeframes(self.data)

        self.assertEqual(len(result["M1"]), 16)
        self.assertEqual(len(result["M15"]), 2)
        self.assertEqual(len(result["H4"]), 1)


if __name__ == "__main__":
    unittest.main()
