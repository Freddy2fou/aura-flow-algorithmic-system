
# AURA FLOW — System Check Tests

import unittest
import pandas as pd

from engine.system_check import run_system_check


class TestSystemCheck(unittest.TestCase):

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

    def test_system_ready_with_valid_data(self):
        result = run_system_check(self.valid_data())

        self.assertTrue(result["configuration"])
        self.assertTrue(result["market_data"]["valid"])
        self.assertTrue(result["scenario_engine"])
        self.assertTrue(result["trade_filter"])
        self.assertTrue(result["ready"])

    def test_system_not_ready_with_invalid_data(self):
        data = self.valid_data()
        data = data.drop(columns=["close"])

        result = run_system_check(data)

        self.assertFalse(result["market_data"]["valid"])
        self.assertFalse(result["ready"])


if __name__ == "__main__":
    unittest.main()
