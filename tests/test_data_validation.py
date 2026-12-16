
# AURA FLOW — Data Validation Tests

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

    def test_missing_minute_warning(self):
        data = self.valid_data()
        data = data.drop(index=1).reset_index(drop=True)

        result = validate_market_data(data)

        self.assertTrue(result["valid"])
        self.assertTrue(result["warnings"])

    def test_continuous_data_no_warning(self):
        data = self.valid_data()

        result = validate_market_data(data)

        self.assertEqual(result["warnings"], [])


if __name__ == "__main__":
    unittest.main()
