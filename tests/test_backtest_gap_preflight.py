import unittest
import pandas as pd

from run_backtest import ensure_no_unclassified_gaps


class TestBacktestGapPreflight(unittest.TestCase):

    def test_reports_unclassified_gap_for_conservative_runtime_handling(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-06 15:00",
                "2025-01-06 15:10"
            ])
        })

        result = ensure_no_unclassified_gaps(data)

        self.assertEqual(result["total_gaps"], 1)
        self.assertEqual(result["unclassified_gaps"], 1)

    def test_allows_continuous_data(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-06 15:00",
                "2025-01-06 15:01"
            ])
        })

        self.assertEqual(
            ensure_no_unclassified_gaps(data),
            {"total_gaps": 0, "unclassified_gaps": 0}
        )

    def test_allows_recognized_daily_closure(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-06 16:59",
                "2025-01-06 18:00"
            ])
        })

        result = ensure_no_unclassified_gaps(data)
        self.assertEqual(result["total_gaps"], 1)
        self.assertEqual(result["unclassified_gaps"], 0)


if __name__ == "__main__":
    unittest.main()
