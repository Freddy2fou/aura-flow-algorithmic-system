
# AURA FLOW — Market Structure Tests
# Version 1.0.0

import unittest
import pandas as pd

from engine.market_structure import detect_market_structure


class TestMarketStructure(unittest.TestCase):

    def test_detect_bullish_bos(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 14, 17, 14, 13],
            "low": [8, 9, 10, 9, 8, 10, 12, 11, 10],
            "close": [9, 11, 13, 10, 10, 13, 16, 13, 12]
        })

        result = detect_market_structure(data)

        self.assertEqual(result.loc[6, "bos"], "BULLISH")
        self.assertEqual(result.loc[6, "structure"], "BULLISH")

    def test_detect_bearish_bos(self):
        data = pd.DataFrame({
            "high": [12, 11, 10, 11, 12, 10, 9, 11, 10],
            "low": [10, 8, 5, 8, 9, 6, 3, 7, 6],
            "close": [11, 9, 7, 10, 11, 7, 4, 9, 8]
        })

        result = detect_market_structure(data)

        self.assertEqual(result.loc[6, "bos"], "BEARISH")
        self.assertEqual(result.loc[6, "structure"], "BEARISH")

    def test_no_break_without_candle_close(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 16, 14],
            "low": [8, 9, 10, 9, 8, 10, 9],
            "close": [9, 11, 13, 10, 10, 14, 13]
        })

        result = detect_market_structure(data)

        self.assertIsNone(result.loc[5, "bos"])
        self.assertIsNone(result.loc[6, "bos"])


if __name__ == "__main__":
    unittest.main()
