
# AURA FLOW — Data Validation Tests
# Version 2.0.0

import unittest
import pandas as pd

from engine.data_validation import validate_market_data


class TestDataValidation(unittest.TestCase):

    def valid_data(self):
        return pd.DataFrame({
            "time": pd.date_range(
                "2026-01-01",
                periods=3,
                freq="min"
            ),
            "open": [100, 101, 102],
            "high": [102, 103, 104],
            "low": [99, 100, 101],
            "close": [101, 102, 103]
        })

    def test_valid_data(self):
        result = validate_market_data(self.valid_data())
        self.assertTrue(result["valid"])

    def test_missing_column(self):
        data = self.valid_data().drop(columns=["close"])
        result = validate_market_data(data)
        self.assertFalse(result["valid"])

    def test_empty_data(self):
        data = self.valid_data().iloc[0:0]
        result = validate_market_data(data)
        self.assertFalse(result["valid"])

    def test_duplicate_time(self):
        data = self.valid_data()
        data.loc[1, "time"] = data.loc[0, "time"]
        result = validate_market_data(data)
        self.assertFalse(result["valid"])

    def test_invalid_high(self):
        data = self.valid_data()
        data.loc[0, "high"] = 98
        result = validate_market_data(data)
        self.assertFalse(result["valid"])

    def test_invalid_low(self):
        data = self.valid_data()
        data.loc[0, "low"] = 103
        result = validate_market_data(data)
        self.assertFalse(result["valid"])

    def test_missing_value(self):
        data = self.valid_data()
        data.loc[0, "close"] = None
        result = validate_market_data(data)
        self.assertFalse(result["valid"])

    def test_zero_price_is_rejected(self):
        data = self.valid_data()
        data.loc[0, "open"] = 0
        result = validate_market_data(data)
        self.assertFalse(result["valid"])

    def test_negative_price_is_rejected(self):
        data = self.valid_data()
        data.loc[0, "close"] = -10
        result = validate_market_data(data)
        self.assertFalse(result["valid"])

    def test_positive_infinity_is_rejected(self):
        data = self.valid_data()
        data.loc[0, "high"] = float("inf")
        result = validate_market_data(data)
        self.assertFalse(result["valid"])
        self.assertTrue(any("infinies" in error for error in result["errors"]))

    def test_negative_infinity_is_rejected(self):
        data = self.valid_data()
        data.loc[1, "low"] = float("-inf")
        result = validate_market_data(data)
        self.assertFalse(result["valid"])
        self.assertTrue(any("infinies" in error for error in result["errors"]))

    def test_missing_minute_warning(self):
        data = self.valid_data()
        data = data.drop(index=1).reset_index(drop=True)
        result = validate_market_data(data)
        self.assertTrue(result["valid"])
        self.assertTrue(result["warnings"])

    def test_continuous_data_no_warning(self):
        result = validate_market_data(self.valid_data())
        self.assertEqual(result["warnings"], [])

    def test_gap_report_single_missing_minute(self):
        data = self.valid_data().drop(index=1).reset_index(drop=True)
        result = validate_market_data(data)

        report = result["gap_report"]

        self.assertEqual(report["gap_count"], 1)
        self.assertEqual(report["missing_minutes"], 1)
        self.assertEqual(report["longest_gap_minutes"], 2)

    def test_gap_report_multiple_interruptions(self):
        data = self.valid_data().copy()

        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2026-01-01 00:00:00",
                "2026-01-01 00:01:00",
                "2026-01-01 00:04:00",
                "2026-01-01 00:08:00"
            ]),
            "open": [100, 101, 102, 103],
            "high": [102, 103, 104, 105],
            "low": [99, 100, 101, 102],
            "close": [101, 102, 103, 104]
        })

        result = validate_market_data(data)
        report = result["gap_report"]

        self.assertEqual(report["gap_count"], 2)
        self.assertEqual(report["missing_minutes"], 5)
        self.assertEqual(report["longest_gap_minutes"], 4)
        self.assertEqual(
            report["longest_gap_start"],
            "2026-01-01 00:04:00"
        )
        self.assertEqual(
            report["longest_gap_end"],
            "2026-01-01 00:08:00"
        )

    def test_continuous_data_has_empty_gap_report(self):
        result = validate_market_data(self.valid_data())
        report = result["gap_report"]

        self.assertEqual(report["gap_count"], 0)
        self.assertEqual(report["missing_minutes"], 0)
        self.assertEqual(report["longest_gap_minutes"], 0)
        self.assertIsNone(report["longest_gap_start"])
        self.assertIsNone(report["longest_gap_end"])


if __name__ == "__main__":
    unittest.main()
