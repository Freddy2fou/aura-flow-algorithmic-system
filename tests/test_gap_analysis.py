
# AURA FLOW — Gap Analysis Tests
# Version 1.0.0

import unittest
import pandas as pd

from engine.gap_analysis import (
    classify_gap,
    analyze_gaps
)


class TestGapAnalysis(unittest.TestCase):

    def test_no_gap(self):
        result = classify_gap(
            "2026-01-06 12:00:00",
            "2026-01-06 12:01:00"
        )
        self.assertEqual(result, "no_gap")

    def test_daily_closure_winter(self):
        result = classify_gap(
            "2026-01-06 16:59:00",
            "2026-01-06 18:00:00"
        )
        self.assertEqual(
            result,
            "daily_closure_candidate"
        )

    def test_daily_closure_summer(self):
        result = classify_gap(
            "2026-07-07 15:59:00",
            "2026-07-07 17:00:00"
        )
        self.assertEqual(
            result,
            "daily_closure_candidate"
        )

    def test_weekend_closure_summer(self):
        result = classify_gap(
            "2026-07-10 15:59:00",
            "2026-07-12 17:00:00"
        )
        self.assertEqual(
            result,
            "weekend_closure_candidate"
        )

    def test_unexpected_gap(self):
        result = classify_gap(
            "2026-01-06 10:00:00",
            "2026-01-06 10:10:00"
        )
        self.assertEqual(result, "data_gap")

    def test_analyze_gaps(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2026-01-06 10:00:00",
                "2026-01-06 10:01:00",
                "2026-01-06 10:10:00"
            ])
        })

        results = analyze_gaps(data)

        self.assertEqual(len(results), 1)
        self.assertEqual(
            results[0]["classification"],
            "data_gap"
        )
        self.assertEqual(
            results[0]["duration_minutes"],
            9
        )

    def test_missing_time_column(self):
        data = pd.DataFrame({"open": [100]})

        with self.assertRaises(ValueError):
            analyze_gaps(data)

    def test_invalid_timestamp(self):
        data = pd.DataFrame({
            "time": ["not-a-date"]
        })

        with self.assertRaises(ValueError):
            analyze_gaps(data)


if __name__ == "__main__":
    unittest.main()
