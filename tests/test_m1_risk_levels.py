
import unittest
import pandas as pd

from engine.m1_risk_levels import calculate_m1_stop_loss


def make_data():
    return pd.DataFrame({
        "high": [12, 13, 14, 15, 13, 12, 14, 13, 12],
        "low": [10, 9, 8, 5, 8, 9, 7, 8, 9],
    })


class TestM1RiskLevels(unittest.TestCase):

    def test_buy_uses_last_confirmed_swing_low(self):
        result = calculate_m1_stop_loss(make_data(), "BUY")

        self.assertEqual(result["status"], "STOP_LOSS_CONFIRMED")
        self.assertEqual(result["stop_loss"], 7.0)
        self.assertEqual(result["swing_index"], 6)

    def test_sell_uses_last_confirmed_swing_high(self):
        result = calculate_m1_stop_loss(make_data(), "SELL")

        self.assertEqual(result["status"], "STOP_LOSS_CONFIRMED")
        self.assertEqual(result["stop_loss"], 14.0)
        self.assertEqual(result["swing_index"], 6)

    def test_buy_waits_without_confirmed_swing(self):
        data = pd.DataFrame({
            "high": [10, 11, 12, 13, 14],
            "low": [5, 6, 7, 8, 9],
        })

        result = calculate_m1_stop_loss(data, "BUY")

        self.assertEqual(
            result["status"],
            "WAIT_FOR_CONFIRMED_SWING_LOW"
        )
        self.assertIsNone(result["stop_loss"])

    def test_sell_waits_without_confirmed_swing(self):
        data = pd.DataFrame({
            "high": [10, 11, 12, 13, 14],
            "low": [5, 6, 7, 8, 9],
        })

        result = calculate_m1_stop_loss(data, "SELL")

        self.assertEqual(
            result["status"],
            "WAIT_FOR_CONFIRMED_SWING_HIGH"
        )
        self.assertIsNone(result["stop_loss"])

    def test_empty_data(self):
        data = pd.DataFrame(columns=["high", "low"])

        result = calculate_m1_stop_loss(data, "BUY")

        self.assertEqual(result["status"], "WAIT_FOR_M1_DATA")

    def test_invalid_direction(self):
        with self.assertRaises(ValueError):
            calculate_m1_stop_loss(make_data(), "HOLD")

    def test_missing_columns(self):
        data = pd.DataFrame({"close": [10, 11, 12]})

        with self.assertRaises(ValueError):
            calculate_m1_stop_loss(data, "BUY")


if __name__ == "__main__":
    unittest.main()
