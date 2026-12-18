import unittest

import pandas as pd

from analyze_historical_gaps import gap_review_priority
from engine.gap_analysis import analyze_gaps


class TestGapReviewPriority(unittest.TestCase):

    def test_high_priority_for_full_day_or_longer(self):
        self.assertEqual(gap_review_priority(1440), "HIGH")
        self.assertEqual(gap_review_priority(4382), "HIGH")

    def test_medium_priority_for_one_hour_to_one_day(self):
        self.assertEqual(gap_review_priority(60), "MEDIUM")
        self.assertEqual(gap_review_priority(1439), "MEDIUM")

    def test_low_priority_for_short_gaps(self):
        self.assertEqual(gap_review_priority(59), "LOW")
        self.assertEqual(gap_review_priority(1), "LOW")

    def test_recognized_market_closures_are_classified_separately(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-06 16:59",
                "2025-01-06 18:00"
            ])
        })
        gaps = analyze_gaps(data)
        self.assertEqual(len(gaps), 1)
        self.assertEqual(gaps[0]["classification"], "daily_closure_candidate")


if __name__ == "__main__":
    unittest.main()
