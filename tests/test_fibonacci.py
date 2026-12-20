import unittest

import pandas as pd

from engine.fibonacci import (
    calculate_directional_fibonacci,
    calculate_mss_fibonacci,
)


class TestDirectionalFibonacci(unittest.TestCase):

    def test_sell_fibonacci_starts_at_high(self):
        levels = calculate_directional_fibonacci("BEARISH", 90, 110)
        self.assertEqual(levels["0.0"], 110)
        self.assertEqual(levels["0.5"], 100)
        self.assertEqual(levels["1.0"], 90)
        self.assertGreater(levels["0.618"], levels["0.5"])

    def test_buy_fibonacci_starts_at_low(self):
        levels = calculate_directional_fibonacci("BULLISH", 90, 110)
        self.assertEqual(levels["0.0"], 90)
        self.assertEqual(levels["0.5"], 100)
        self.assertEqual(levels["1.0"], 110)

    def test_sell_anchor_uses_last_confirmed_swing_high(self):
        data = pd.DataFrame({
            "high":  [10, 12, 11, 13, 12, 11, 10, 9],
            "low":   [8, 9, 8, 10, 9, 8, 7, 6],
            "close": [9, 11, 10, 12, 11, 9, 8, 7],
        })
        result = calculate_mss_fibonacci(
            data, "BEARISH", mss_position=7, left=1, right=1
        )
        self.assertEqual(result["status"], "FIBONACCI_CONFIRMED")
        self.assertEqual(result["anchor_position"], 3)
        self.assertEqual(result["anchor_price"], 13)
        self.assertEqual(result["extreme_price"], 6)
        self.assertEqual(result["levels"]["0.0"], 13)
        self.assertEqual(result["levels"]["1.0"], 6)

    def test_future_unconfirmed_swing_is_not_used(self):
        data = pd.DataFrame({
            "high":  [10, 12, 11, 13, 12, 11],
            "low":   [8, 9, 8, 10, 9, 8],
            "close": [9, 11, 10, 12, 11, 9],
        })
        result = calculate_mss_fibonacci(
            data, "BEARISH", mss_position=4, left=1, right=1
        )
        self.assertNotEqual(result.get("anchor_position"), 3)

    def test_invalid_direction_is_rejected(self):
        result = calculate_mss_fibonacci(
            pd.DataFrame({"high": [2, 3, 2], "low": [1, 2, 1]}),
            "SIDEWAYS",
            2
        )
        self.assertEqual(result["status"], "INVALID_DIRECTION")


if __name__ == "__main__":
    unittest.main()
