# AURA FLOW — Gap Analysis Tests
# Version 1.5.0

import unittest
import pandas as pd

from engine.gap_analysis import classify_gap, analyze_gaps, holiday_calendar_overlap


class TestGapAnalysis(unittest.TestCase):

    def test_no_gap(self):
        self.assertEqual(
            classify_gap("2026-01-06 15:00", "2026-01-06 15:01"),
            "no_gap"
        )

    def test_daily_closure_winter(self):
        self.assertEqual(
            classify_gap("2026-01-06 16:59", "2026-01-06 18:00"),
            "daily_closure_candidate"
        )

    def test_daily_closure_summer(self):
        self.assertEqual(
            classify_gap("2026-07-07 16:59", "2026-07-07 18:00"),
            "daily_closure_candidate"
        )

    def test_weekend_closure_summer(self):
        self.assertEqual(
            classify_gap("2026-07-10 16:59", "2026-07-12 18:00"),
            "weekend_closure_candidate"
        )

    def test_weekend_closure_winter(self):
        self.assertEqual(
            classify_gap("2026-01-09 16:59", "2026-01-11 18:00"),
            "weekend_closure_candidate"
        )

    def test_weekend_closure_across_spring_dst_change(self):
        self.assertEqual(
            classify_gap("2025-03-07 16:59", "2025-03-09 18:00"),
            "weekend_closure_candidate"
        )

    def test_weekend_closure_across_autumn_dst_change(self):
        self.assertEqual(
            classify_gap("2025-10-31 16:59", "2025-11-02 18:00"),
            "weekend_closure_candidate"
        )

    def test_daily_closure_immediately_after_spring_dst_change(self):
        self.assertEqual(
            classify_gap("2025-03-10 16:59", "2025-03-10 18:00"),
            "daily_closure_candidate"
        )

    def test_daily_closure_immediately_after_autumn_dst_change(self):
        self.assertEqual(
            classify_gap("2025-11-03 16:59", "2025-11-03 18:00"),
            "daily_closure_candidate"
        )

    def test_late_daily_reopening_is_data_gap(self):
        self.assertEqual(
            classify_gap("2026-01-06 16:59", "2026-01-06 18:16"),
            "data_gap"
        )

    def test_gap_before_closure_threshold(self):
        self.assertEqual(
            classify_gap("2026-01-06 16:54", "2026-01-06 18:00"),
            "data_gap"
        )

    def test_unexpected_gap(self):
        self.assertEqual(
            classify_gap("2026-01-06 15:00", "2026-01-06 15:10"),
            "data_gap"
        )

    def test_timezone_aware_winter_timestamps(self):
        self.assertEqual(
            classify_gap(
                "2026-01-06T21:59:00Z",
                "2026-01-06T23:00:00Z"
            ),
            "daily_closure_candidate"
        )

    def test_timezone_aware_summer_timestamps(self):
        self.assertEqual(
            classify_gap(
                "2026-07-07T20:59:00Z",
                "2026-07-07T22:00:00Z"
            ),
            "daily_closure_candidate"
        )

    def test_daily_closure_not_on_weekend(self):
        self.assertEqual(
            classify_gap("2026-01-10 16:59", "2026-01-10 18:00"),
            "data_gap"
        )

    def test_weekend_gap_must_reopen_sunday(self):
        self.assertEqual(
            classify_gap("2026-01-09 16:59", "2026-01-12 18:00"),
            "data_gap"
        )

    def test_weekend_gap_wrong_reopening_hour(self):
        self.assertEqual(
            classify_gap("2026-01-09 16:59", "2026-01-11 19:00"),
            "data_gap"
        )

    def test_reversed_timestamps_are_data_gap(self):
        self.assertEqual(
            classify_gap("2026-01-06 16:59", "2026-01-06 15:00"),
            "data_gap"
        )

    def test_daily_gap_wrong_reopening_hour(self):
        self.assertEqual(
            classify_gap("2026-01-06 16:59", "2026-01-06 00:00"),
            "data_gap"
        )

    def test_analyze_gaps(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2026-01-06 15:00",
                "2026-01-06 15:01",
                "2026-01-06 15:10"
            ])
        })

        results = analyze_gaps(data)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["classification"], "data_gap")
        self.assertEqual(results[0]["duration_minutes"], 9)

    def test_analyze_gaps_sorts_timestamps(self):
        data = pd.DataFrame({
            "time": pd.to_datetime([
                "2026-01-06 15:10",
                "2026-01-06 15:00",
                "2026-01-06 15:01"
            ])
        })

        results = analyze_gaps(data)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["duration_minutes"], 9)

    def test_missing_time_column(self):
        with self.assertRaises(ValueError):
            analyze_gaps(pd.DataFrame({"open": [100]}))

    def test_invalid_timestamp(self):
        with self.assertRaises(ValueError):
            analyze_gaps(pd.DataFrame({"time": ["not-a-date"]}))


    def test_holiday_calendar_overlap_is_context_only(self):
        self.assertEqual(
            holiday_calendar_overlap(
                "2025-01-20 14:28", "2025-01-20 18:00"
            ),
            "MLK Day"
        )

    def test_non_holiday_gap_has_no_calendar_overlap(self):
        self.assertEqual(
            holiday_calendar_overlap(
                "2025-10-21 16:59", "2025-10-21 19:00"
            ),
            ""
        )

    def test_daily_closure_alternate_seasonal_schedule(self):
        self.assertEqual(
            classify_gap("2025-03-10 15:59", "2025-03-10 17:00"),
            "daily_closure_candidate"
        )

    def test_weekend_closure_alternate_seasonal_schedule(self):
        self.assertEqual(
            classify_gap("2025-03-14 15:59", "2025-03-16 17:00"),
            "weekend_closure_candidate"
        )

    def test_weekend_closure_transition_schedule(self):
        self.assertEqual(
            classify_gap("2025-03-07 16:59", "2025-03-09 17:00"),
            "weekend_closure_candidate"
        )


if __name__ == "__main__":
    unittest.main()
