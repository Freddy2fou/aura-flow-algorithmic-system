import unittest

import pandas as pd

from analyze_historical_gaps import (
    gap_review_priority,
    gap_boundary_price_context,
    gap_review_assessment
)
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

    def test_friday_morning_weekend_gap_requires_source_verification(self):
        gap = {
            "start": "2025-12-05 10:59:00",
            "end": "2025-12-07 18:00:00",
            "classification": "data_gap",
            "us_holiday_calendar_overlap": ""
        }
        self.assertEqual(
            gap_review_assessment(gap),
            "FRIDAY_GAP_BEFORE_OBSERVED_WEEKLY_CLOSE_VERIFY_SOURCE"
        )

    def test_holiday_overlap_is_context_not_confirmation(self):
        gap = {
            "start": "2025-04-17 16:58:00",
            "end": "2025-04-20 18:00:00",
            "classification": "data_gap",
            "us_holiday_calendar_overlap": "Good Friday"
        }
        self.assertEqual(
            gap_review_assessment(gap),
            "HOLIDAY_AND_WEEKEND_OVERLAP_VERIFY_EXACT_FEED_HOURS"
        )

    def test_gap_boundary_price_context_calculates_price_discontinuity(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2025-01-06 10:00",
                "2025-01-06 10:01",
                "2025-01-06 12:00"
            ]),
            "open": [99.0, 100.0, 102.0],
            "close": [100.0, 101.0, 103.0]
        })
        gap = {
            "start": pd.Timestamp("2025-01-06 10:01"),
            "end": pd.Timestamp("2025-01-06 12:00")
        }

        result = gap_boundary_price_context(data, gap)

        self.assertEqual(result["last_close_before_gap"], 101.0)
        self.assertEqual(result["first_open_after_gap"], 102.0)
        self.assertEqual(result["price_gap"], 1.0)
        self.assertAlmostEqual(result["price_gap_percent"], 0.9901, places=4)

    def test_gap_boundary_price_context_handles_missing_boundaries(self):
        data = pd.DataFrame({
            "time": pd.to_datetime(["2025-01-06 10:00"]),
            "open": [100.0],
            "close": [101.0]
        })
        gap = {
            "start": pd.Timestamp("2025-01-06 09:00"),
            "end": pd.Timestamp("2025-01-06 12:00")
        }

        result = gap_boundary_price_context(data, gap)

        self.assertIsNone(result["price_gap"])
        self.assertIsNone(result["price_gap_percent"])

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
