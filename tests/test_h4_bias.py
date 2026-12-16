
# AURA FLOW — H4 Bias Tests

import unittest
import pandas as pd

from engine.h4_bias import detect_h4_bias


class TestH4Bias(unittest.TestCase):

    def test_detect_bullish_bias(self):
        data = pd.DataFrame({
            "high": [10, 12, 15, 12, 11, 14, 17, 14, 13],
            "low": [8, 9, 10, 9, 8, 10, 12, 11, 10],
            "close": [9, 11, 13, 10, 10, 13, 16, 13, 12]
        })

        result = detect_h4_bias(data)

        self.assertEqual(result["bias"], "BULLISH")

    def test_detect_bearish_bias(self):
        data = pd.DataFrame({
            "high": [12, 11, 10, 11, 12, 10, 9, 11, 10],
            "low": [10, 8, 5, 8, 9, 6, 3, 7, 6],
            "close": [11, 9, 7, 10, 11, 7, 4, 9, 8]
        })

        result = detect_h4_bias(data)

        self.assertEqual(result["bias"], "BEARISH")

    def test_neutral_without_structure(self):
        data = pd.DataFrame({
            "high": [10, 11, 12],
            "low": [8, 9, 10],
            "close": [9, 10, 11]
        })

        result = detect_h4_bias(data)

        self.assertEqual(result["bias"], "NEUTRAL")

    def test_empty_data_is_neutral(self):
        data = pd.DataFrame(columns=["high", "low", "close"])

        result = detect_h4_bias(data)

        self.assertEqual(result["bias"], "NEUTRAL")

    def test_missing_columns(self):
        data = pd.DataFrame({
            "high": [10, 11],
            "low": [8, 9]
        })

        with self.assertRaises(ValueError):
            detect_h4_bias(data)

    def test_invalid_parameters(self):
        data = pd.DataFrame({
            "high": [10, 11, 12],
            "low": [8, 9, 10],
            "close": [9, 10, 11]
        })

        with self.assertRaises(ValueError):
            detect_h4_bias(data, left=0)


if __name__ == "__main__":
    unittest.main()
