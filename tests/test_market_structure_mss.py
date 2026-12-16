
# AURA FLOW — MSS Tests
# Version 1.0.0

import unittest
import pandas as pd

from engine.market_structure import detect_market_structure


class TestMarketStructureMSS(unittest.TestCase):

    def test_bearish_mss_after_bullish_bos(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 16, 14, 13, 14, 13, 12],
            "low": [8, 9, 10, 9, 8, 10, 7, 5, 8, 9, 4],
            "close": [9, 11, 13, 10, 10, 16, 12, 8, 10, 11, 4]
        })

        result = detect_market_structure(data)

        self.assertEqual(result.loc[5, "bos"], "BULLISH")
        self.assertEqual(result.loc[10, "mss"], "BEARISH")
        self.assertEqual(result.loc[10, "structure"], "BEARISH")

    def test_bullish_mss_after_bearish_bos(self):
        data = pd.DataFrame({
            "high": [12, 11, 10, 11, 12, 10, 13, 15, 12, 11, 16],
            "low": [10, 8, 5, 8, 9, 6, 7, 8, 9, 8, 10],
            "close": [11, 9, 7, 10, 11, 4, 8, 12, 10, 9, 16]
        })

        result = detect_market_structure(data)

        self.assertEqual(result.loc[5, "bos"], "BEARISH")
        self.assertEqual(result.loc[10, "mss"], "BULLISH")
        self.assertEqual(result.loc[10, "structure"], "BULLISH")


if __name__ == "__main__":
    unittest.main()
