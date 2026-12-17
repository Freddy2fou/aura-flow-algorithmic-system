
# AURA FLOW — Structural Targets Tests

import unittest
import pandas as pd

from engine.targets import identify_structural_target


def bullish_reversal_data():
    return pd.DataFrame({
        "high": [
            10, 12, 15, 13, 11, 10,
            11, 10, 9, 16, 14, 13
        ],
        "low": [
            8, 7, 6, 7, 8, 5,
            7, 6, 3, 8, 9, 10
        ],
        "close": [
            9, 10, 14, 12, 10, 8,
            9, 7, 4, 16, 12, 11
        ]
    })


class TestStructuralTargets(unittest.TestCase):

    def test_bullish_target_follows_retracement_and_mss(self):
        result = identify_structural_target(
            bullish_reversal_data(),
            "BULLISH"
        )

        self.assertEqual(result["target"], 15)
        self.assertEqual(result["target_type"], "HIGH")
        self.assertEqual(
            result["status"],
            "STRUCTURAL_TARGET_CONFIRMED"
        )
        self.assertEqual(result["direction"], "BULLISH")
        self.assertLess(
            result["swing_index"],
            result["retracement_index"]
        )
        self.assertLess(
            result["retracement_index"],
            result["mss_index"]
        )

    def test_waits_when_no_mss_exists(self):
        data = pd.DataFrame({
            "high": [10, 11, 12, 11, 10, 9],
            "low": [8, 7, 8, 9, 8, 7],
            "close": [9, 10, 11, 10, 9, 8]
        })

        result = identify_structural_target(data, "BULLISH")

        self.assertIsNone(result["target"])
        self.assertEqual(
            result["status"],
            "WAIT_FOR_STRUCTURAL_TARGET"
        )

    def test_empty_data_returns_wait_status(self):
        data = pd.DataFrame(
            columns=["high", "low", "close"]
        )

        result = identify_structural_target(data, "BULLISH")

        self.assertIsNone(result["target"])
        self.assertEqual(
            result["status"],
            "WAIT_FOR_STRUCTURAL_TARGET"
        )

    def test_invalid_direction_is_rejected(self):
        with self.assertRaises(ValueError):
            identify_structural_target(
                bullish_reversal_data(),
                "SIDEWAYS"
            )

    def test_missing_columns_are_rejected(self):
        data = pd.DataFrame({
            "high": [10, 11, 12],
            "low": [8, 7, 6]
        })

        with self.assertRaises(ValueError):
            identify_structural_target(data, "BULLISH")

    def test_invalid_lookback_is_rejected(self):
        with self.assertRaises(ValueError):
            identify_structural_target(
                bullish_reversal_data(),
                "BULLISH",
                swing_lookback=0
            )

    def test_non_numeric_data_is_rejected(self):
        data = bullish_reversal_data()
        data.loc[0, "close"] = "invalid"

        with self.assertRaises(ValueError):
            identify_structural_target(data, "BULLISH")

    def test_missing_market_value_is_rejected(self):
        data = bullish_reversal_data()
        data.loc[0, "close"] = None

        with self.assertRaises(ValueError):
            identify_structural_target(data, "BULLISH")

    def test_high_below_low_is_rejected(self):
        data = bullish_reversal_data()
        data.loc[0, "high"] = 2

        with self.assertRaises(ValueError):
            identify_structural_target(data, "BULLISH")


if __name__ == "__main__":
    unittest.main()
