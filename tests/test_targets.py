
import unittest
import pandas as pd

from engine.targets import identify_structural_target


def sample_data():
    return pd.DataFrame({
        "high": [10, 12, 15, 13, 11, 10, 9],
        "low": [8, 7, 6, 5, 6, 7, 8]
    })


class TestStructuralTargets(unittest.TestCase):

    def test_bullish_target_is_last_confirmed_swing_high(self):
        result = identify_structural_target(
            sample_data(),
            "BULLISH"
        )

        self.assertEqual(result["target"], 15)
        self.assertEqual(result["target_type"], "HIGH")
        self.assertEqual(
            result["status"],
            "STRUCTURAL_TARGET_CONFIRMED"
        )

    def test_bearish_target_is_last_confirmed_swing_low(self):
        result = identify_structural_target(
            sample_data(),
            "BEARISH"
        )

        self.assertEqual(result["target"], 5)
        self.assertEqual(result["target_type"], "LOW")
        self.assertEqual(
            result["status"],
            "STRUCTURAL_TARGET_CONFIRMED"
        )

    def test_waits_when_no_confirmed_swing_exists(self):
        data = pd.DataFrame({
            "high": [10, 11, 12],
            "low": [8, 7, 6]
        })

        result = identify_structural_target(data, "BULLISH")

        self.assertIsNone(result["target"])
        self.assertEqual(
            result["status"],
            "WAIT_FOR_STRUCTURAL_TARGET"
        )

    def test_empty_data_returns_wait_status(self):
        data = pd.DataFrame(columns=["high", "low"])

        result = identify_structural_target(data, "BULLISH")

        self.assertIsNone(result["target"])
        self.assertEqual(
            result["status"],
            "WAIT_FOR_STRUCTURAL_TARGET"
        )

    def test_invalid_direction_is_rejected(self):
        with self.assertRaises(ValueError):
            identify_structural_target(
                sample_data(),
                "SIDEWAYS"
            )

    def test_missing_columns_are_rejected(self):
        data = pd.DataFrame({"close": [10, 11, 12]})

        with self.assertRaises(ValueError):
            identify_structural_target(data, "BULLISH")

    def test_invalid_lookback_is_rejected(self):
        with self.assertRaises(ValueError):
            identify_structural_target(
                sample_data(),
                "BULLISH",
                swing_lookback=0
            )


if __name__ == "__main__":
    unittest.main()
