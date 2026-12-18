import unittest
import pandas as pd

from run_backtest import ensure_no_unclassified_gaps


class TestBacktestGapPreflight(unittest.TestCase):

    def test_blocks_unclassified_gap(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-06 15:00",
                "2025-01-06 15:10"
            ])
        })

        with self.assertRaisesRegex(ValueError, "1 interruption"):
            ensure_no_unclassified_gaps(data)

    def test_allows_continuous_data(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-06 15:00",
                "2025-01-06 15:01"
            ])
        })

        self.assertTrue(ensure_no_unclassified_gaps(data))

    def test_allows_recognized_daily_closure(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-06 16:59",
                "2025-01-06 18:00"
            ])
        })

        self.assertTrue(ensure_no_unclassified_gaps(data))


if __name__ == "__main__":
    unittest.main()
