
import unittest
import pandas as pd

from engine.market_structure import detect_market_structure
from engine.structure_sequence import validate_mss_bos_sequence


class TestRealMarketStructureSequence(unittest.TestCase):

    def test_real_bearish_bos_then_bullish_mss_and_bos(self):
        data = pd.DataFrame({
            "high": [10, 12, 11, 9, 10, 11, 9, 10, 13, 11, 12, 14],
            "low": [8, 9, 7, 5, 6, 7, 4, 6, 9, 8, 9, 10],
            "close": [9, 11, 8, 6, 8, 7, 4, 8, 12, 10, 11, 14]
        })

        result = detect_market_structure(data)

        self.assertEqual(result.loc[6, "bos"], "BEARISH")
        self.assertEqual(result.loc[8, "mss"], "BULLISH")
        self.assertEqual(result.loc[11, "bos"], "BULLISH")

        self.assertTrue(
            validate_mss_bos_sequence(result, "BULLISH")
        )

    def test_first_break_without_previous_trend_is_not_mss(self):
        data = pd.DataFrame({
            "high": [10, 12, 11, 10, 13, 12, 14],
            "low": [8, 9, 9, 8, 10, 9, 11],
            "close": [9, 11, 10, 9, 12, 11, 13]
        })

        result = detect_market_structure(data)

        self.assertIsNone(result.loc[4, "mss"])
        self.assertEqual(result.loc[4, "bos"], "BULLISH")

        self.assertFalse(
            validate_mss_bos_sequence(result, "BULLISH")
        )


if __name__ == "__main__":
    unittest.main()
